"""Central sync orchestrator: seeds initial RBAC & hot settings, runs CRM/Tender/QCC/EIP/AI/WeCom pipeline."""
from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_password
from app.models.entities import (
    AIAnalysisLog,
    AlertLog,
    ApiUsageLog,
    CustomerEntity,
    Department,
    FollowupRecord,
    Project,
    ProjectTenderLink,
    ResellerEntity,
    ResellerRiskEvent,
    SystemSetting,
    TenderNotice,
    User,
)
from app.providers.crm_provider import get_crm_provider
from app.providers.eip_provider import get_eip_checker
from app.providers.qcc_provider import get_qcc_provider
from app.providers.tender_provider import get_tender_provider
from app.services.ai_engine import DeepSeekAnalyzer
from app.services.scoring_engine import (
    DEFAULT_SCORING_RULES,
    detect_multi_si_conflicts,
    evaluate_tender_notice,
    normalize_entity_name,
)
from app.services.wecom_notifier import WeComNotifier


DEFAULT_SETTINGS: dict[str, tuple[dict, str]] = {
    "include_s2_min_amount": (
        {"enabled": False, "min_amount": 50000},
        "热配置开关：默认仅盯全量 S3；开启后将预计金额 ≥ min_amount 的高优 S2 立项纳入监控",
    ),
    "eip_verify_enabled": (
        {"enabled": True},
        "热配置开关：允许只读核验 EIP 出货记录，标出“疑似已出货，先核单再催单”",
    ),
    "ai_analysis_config": (
        {"enabled": True, "force_outbound_anonymize": True},
        "DeepSeek AI 分析开关与强制内网出站脱敏网关（禁止关闭脱敏以满足数据不出境合规要求）",
    ),
    "scoring_rules": (
        DEFAULT_SCORING_RULES,
        "国内政教标讯正向词、竞品词、强信创红警词及伪机会排除词配置（修改即时生效）",
    ),
}


def get_setting_value(db: Session, key: str, default: dict) -> dict:
    row = db.query(SystemSetting).filter(SystemSetting.key == key).first()
    return row.value_json if row else default


def seed_initial_data(db: Session) -> None:
    """Create initial 3-tier RBAC departments, users, and default hot-configurable settings."""
    if db.query(Department).count() == 0:
        depts = [
            Department(code="HQ", name="总部管理层", region="全国"),
            Department(code="EAST", name="华东大区", region="华东"),
            Department(code="NORTH", name="华北大区", region="华北"),
            Department(code="SOUTH", name="华南西南大区", region="华南"),
        ]
        db.add_all(depts)
        db.flush()
    dept_map = {d.code: d.id for d in db.query(Department).all()}

    if db.query(User).count() == 0:
        demo_users = [
            User(
                username="admin",
                password_hash=hash_password("Weibotong@2027"),
                display_name="张总（L1 高管/管理员）",
                email="admin@weibotong.cn",
                role_level="L1",
                department_id=dept_map["HQ"],
                crm_sales_id="EXEC_HQ_01",
                wecom_userid="exec_boss",
            ),
            User(
                username="mgr_east",
                password_hash=hash_password("Weibotong@2027"),
                display_name="王总监（L2 华东经理）",
                email="wang_east@weibotong.cn",
                role_level="L2",
                department_id=dept_map["EAST"],
                crm_sales_id="MGR_EAST_01",
                wecom_userid="wang_east_wx",
            ),
            User(
                username="linming",
                password_hash=hash_password("Weibotong@2027"),
                display_name="林明（L3 华东销售）",
                email="linming@weibotong.cn",
                role_level="L3",
                department_id=dept_map["EAST"],
                crm_sales_id="SALES_EAST_01",
                wecom_userid="linming_wx",
            ),
            User(
                username="chenxue",
                password_hash=hash_password("Weibotong@2027"),
                display_name="陈雪（L3 华东销售）",
                email="chenxue@weibotong.cn",
                role_level="L3",
                department_id=dept_map["EAST"],
                crm_sales_id="SALES_EAST_02",
                wecom_userid="chenxue_wx",
            ),
            User(
                username="zhourui",
                password_hash=hash_password("Weibotong@2027"),
                display_name="周锐（L3 华北销售）",
                email="zhourui@weibotong.cn",
                role_level="L3",
                department_id=dept_map["NORTH"],
                crm_sales_id="SALES_NORTH_01",
                wecom_userid="zhourui_wx",
            ),
            User(
                username="hezhiyuan",
                password_hash=hash_password("Weibotong@2027"),
                display_name="何志远（L3 华南销售）",
                email="hezhiyuan@weibotong.cn",
                role_level="L3",
                department_id=dept_map["SOUTH"],
                crm_sales_id="SALES_SOUTH_01",
                wecom_userid="hezhiyuan_wx",
            ),
        ]
        db.add_all(demo_users)
        db.flush()

    for key, (val, desc) in DEFAULT_SETTINGS.items():
        if not db.query(SystemSetting).filter(SystemSetting.key == key).first():
            db.add(SystemSetting(key=key, value_json=val, description=desc))

    db.commit()


def _upsert_customer(db: Session, name: str, industry: str, province: str, city: str) -> CustomerEntity:
    cust = db.query(CustomerEntity).filter(CustomerEntity.canonical_name == name).first()
    if not cust:
        cust = CustomerEntity(
            canonical_name=name,
            industry=industry,
            province=province,
            city=city,
            aliases=[],
        )
        db.add(cust)
        db.flush()
    return cust


def _upsert_reseller(db: Session, name: Optional[str]) -> Optional[ResellerEntity]:
    if not name:
        return None
    reseller = db.query(ResellerEntity).filter(ResellerEntity.canonical_name == name).first()
    if not reseller:
        reseller = ResellerEntity(canonical_name=name)
        db.add(reseller)
        db.flush()
    return reseller


def run_full_monitoring_cycle(db: Session, send_alerts: bool = True) -> dict:
    """Execute end-to-end sync: CRM -> QCC (cached) -> Tenders & Scoring -> Multi-SI & EIP -> AI -> WeCom."""
    settings = get_settings()
    notifier = WeComNotifier()
    stats = {
        "projects_synced": 0,
        "tenders_matched": 0,
        "tenders_noise_filtered": 0,
        "resellers_checked": 0,
        "qcc_cache_hits": 0,
        "ai_analyzed": 0,
        "alerts_dispatched": 0,
        "errors": [],
    }

    s2_cfg = get_setting_value(db, "include_s2_min_amount", {"enabled": False, "min_amount": 50000})
    include_s2_min = float(s2_cfg["min_amount"]) if s2_cfg.get("enabled") else None
    eip_cfg = get_setting_value(db, "eip_verify_enabled", {"enabled": True})
    scoring_rules = get_setting_value(db, "scoring_rules", DEFAULT_SCORING_RULES)
    ai_cfg = get_setting_value(db, "ai_analysis_config", {"enabled": True, "force_outbound_anonymize": True})

    # 1. Sync CRM S3 (and optional high-value S2) opportunities
    try:
        crm_items = get_crm_provider().fetch_opportunities(include_s2_min_amount=include_s2_min)
        db.add(ApiUsageLog(provider="crm_intranet", endpoint="/opportunities", cache_hit=False, estimated_cost_cny=0.0))
    except Exception as exc:
        err = f"CRM 同步失败: {exc}"
        stats["errors"].append(err)
        notifier.send_maintainer_error(db, "CRM同步", str(exc))
        db.commit()
        return stats

    active_crm_ids: set[str] = set()
    now = datetime.utcnow()

    for item in crm_items:
        active_crm_ids.add(item.crm_project_id)
        customer = _upsert_customer(db, item.customer_name, item.industry, item.province, item.city)
        reseller = _upsert_reseller(db, item.reseller_name)

        proj = db.query(Project).filter(Project.crm_project_id == item.crm_project_id).first()
        if not proj:
            proj = Project(
                crm_project_id=item.crm_project_id,
                project_name=item.project_name,
                stage=item.stage,
                customer_id=customer.id,
                reseller_id=reseller.id if reseller else None,
                product_model=item.product_model,
                estimated_amount=item.estimated_amount,
                industry=item.industry,
                province=item.province,
                city=item.city,
                owner_crm_id=item.owner_crm_id,
                owner_name=item.owner_name,
                owner_email=item.owner_email,
                owner_wecom_id=item.owner_wecom_id,
                department_code=item.department_code,
                entered_stage_at=item.entered_stage_at,
                expected_close_date=item.expected_close_date,
                last_followup_at=item.last_followup_at,
            )
            db.add(proj)
            db.flush()
        else:
            proj.project_name = item.project_name
            proj.stage = item.stage
            proj.customer_id = customer.id
            proj.reseller_id = reseller.id if reseller else None
            proj.product_model = item.product_model
            proj.estimated_amount = item.estimated_amount
            proj.expected_close_date = item.expected_close_date
            proj.last_followup_at = item.last_followup_at
            proj.synced_at = now

        # Sync structured followups
        for fu in item.followups:
            existing_fu = (
                db.query(FollowupRecord)
                .filter(
                    FollowupRecord.project_id == proj.id,
                    FollowupRecord.crm_followup_id == fu.crm_followup_id,
                )
                .first()
            )
            if not existing_fu:
                db.add(
                    FollowupRecord(
                        project_id=proj.id,
                        crm_followup_id=fu.crm_followup_id,
                        author_name=fu.author_name,
                        recorded_at=fu.recorded_at,
                        content=fu.content,
                        is_system_event=fu.is_system_event,
                    )
                )

        if item.last_followup_at:
            proj.stagnant_days = max(0, (now - item.last_followup_at).days)
        elif item.entered_stage_at:
            proj.stagnant_days = max(0, (now.date() - item.entered_stage_at).days)
        stats["projects_synced"] += 1

    # Remove S2 projects if S2 toggle was turned off
    if not s2_cfg.get("enabled"):
        stale_s2 = db.query(Project).filter(Project.stage == "S2").all()
        for sp in stale_s2:
            db.delete(sp)
    db.flush()

    all_projects = db.query(Project).all()

    # 2. Sync Qichacha reseller risk profiles (with 180-day base cache & cost tracking)
    qcc_provider = get_qcc_provider()
    cache_cutoff = now - timedelta(days=settings.qcc_cache_days)
    for reseller in db.query(ResellerEntity).all():
        stats["resellers_checked"] += 1
        if reseller.qcc_base_cached_at and reseller.qcc_base_cached_at > cache_cutoff and reseller.qcc_risk_synced_at and reseller.qcc_risk_synced_at > now - timedelta(days=7):
            stats["qcc_cache_hits"] += 1
            db.add(ApiUsageLog(provider=qcc_provider.provider_name, endpoint="ECIInfoOverview", cache_hit=True, estimated_cost_cny=0.0))
            continue

        try:
            profile = qcc_provider.fetch_reseller_risk(reseller.canonical_name)
            db.add(ApiUsageLog(provider=qcc_provider.provider_name, endpoint="ECIInfoOverview", cache_hit=False, estimated_cost_cny=0.20))
            reseller.credit_code = profile.credit_code
            reseller.legal_person = profile.legal_person
            reseller.reg_status = profile.reg_status
            reseller.reg_capital = profile.reg_capital
            reseller.crm_reported_count = profile.crm_reported_count
            reseller.crm_won_count = profile.crm_won_count
            reseller.recent_bid_wins = profile.recent_bid_wins
            reseller.qcc_base_cached_at = reseller.qcc_base_cached_at or now
            reseller.qcc_risk_synced_at = now

            high_count = 0
            med_count = 0
            for ev in profile.risk_events:
                if ev.severity == "high":
                    high_count += 1
                elif ev.severity == "medium":
                    med_count += 1
                exists = (
                    db.query(ResellerRiskEvent)
                    .filter(
                        ResellerRiskEvent.reseller_id == reseller.id,
                        ResellerRiskEvent.external_event_id == ev.external_event_id,
                    )
                    .first()
                )
                if not exists:
                    db.add(
                        ResellerRiskEvent(
                            reseller_id=reseller.id,
                            external_event_id=ev.external_event_id,
                            category=ev.category,
                            severity=ev.severity,
                            event_date=ev.event_date,
                            title=ev.title,
                            detail=ev.detail,
                        )
                    )
            if high_count > 0:
                reseller.risk_level = "red"
                reseller.risk_score = min(100, 60 + high_count * 20 + med_count * 10)
                reseller.risk_summary = f"高危预警：{high_count} 项高危（失信/欠税/执行），{med_count} 项中危，严控账期"
            elif med_count > 0:
                reseller.risk_level = "yellow"
                reseller.risk_score = min(59, 25 + med_count * 15)
                reseller.risk_summary = f"关注预警：{med_count} 项涉诉/异常/变更，建议核实履约资质"
            else:
                reseller.risk_level = "green"
                reseller.risk_score = 0
                reseller.risk_summary = "工商及司法记录正常"
        except Exception as exc:
            stats["errors"].append(f"企查查同步失败({reseller.canonical_name}): {exc}")
            notifier.send_maintainer_error(db, "企查查API", f"{reseller.canonical_name}: {exc}")

    db.flush()

    # 3. Sync external tenders for deduplicated customer names + aliases
    customers = db.query(CustomerEntity).all()
    entity_query_names: list[str] = []
    for c in customers:
        entity_query_names.append(c.canonical_name)
        for alias in (c.aliases or []):
            if alias and alias not in entity_query_names:
                entity_query_names.append(alias)

    tender_provider = get_tender_provider()
    try:
        raw_tenders = tender_provider.query_by_entities(entity_query_names, since_days=30)
        db.add(ApiUsageLog(provider=tender_provider.provider_name, endpoint="/tenders/search", cache_hit=False, estimated_cost_cny=0.50))
    except Exception as exc:
        raw_tenders = []
        stats["errors"].append(f"标讯同步失败: {exc}")
        notifier.send_maintainer_error(db, "商业标讯API", str(exc))

    for raw in raw_tenders:
        # Match against deduplicated customer entities
        matched_customers = [
            c
            for c in customers
            if normalize_entity_name(c.canonical_name) in normalize_entity_name(raw.purchaser_name)
            or normalize_entity_name(raw.purchaser_name) in normalize_entity_name(c.canonical_name)
            or any(
                normalize_entity_name(a) in normalize_entity_name(raw.purchaser_name)
                for a in (c.aliases or [])
                if a
            )
        ]

        evaluation = evaluate_tender_notice(
            notice=raw,
            matched_s3_customer=bool(matched_customers),
            rules=scoring_rules,
        )

        notice = (
            db.query(TenderNotice)
            .filter(TenderNotice.external_notice_id == raw.external_notice_id)
            .first()
        )
        if not notice:
            notice = TenderNotice(
                source_provider=raw.source_provider,
                external_notice_id=raw.external_notice_id,
                notice_type=raw.notice_type,
                title=raw.title,
                purchaser_name=raw.purchaser_name,
                winner_name=raw.winner_name,
                province=raw.province,
                budget_amount=raw.budget_amount,
                publish_date=raw.publish_date,
                deadline_date=raw.deadline_date,
                source_url=raw.source_url,
                content_snippet=raw.content_snippet,
            )
            db.add(notice)
            db.flush()

        notice.match_score = evaluation.match_score
        notice.matched_keywords = evaluation.matched_keywords
        notice.matched_competitors = evaluation.matched_competitors
        notice.score_breakdown = evaluation.score_breakdown
        notice.is_strong_xinchuang = evaluation.is_strong_xinchuang
        notice.is_noise_filtered = evaluation.is_noise_filtered
        notice.noise_reason = evaluation.noise_reason
        notice.deadline_days_left = evaluation.deadline_days_left

        if evaluation.is_noise_filtered:
            stats["tenders_noise_filtered"] += 1
            continue

        stats["tenders_matched"] += 1
        for cust in matched_customers:
            for proj in cust.projects:
                link = (
                    db.query(ProjectTenderLink)
                    .filter(
                        ProjectTenderLink.project_id == proj.id,
                        ProjectTenderLink.tender_id == notice.id,
                    )
                    .first()
                )
                if not link:
                    db.add(
                        ProjectTenderLink(
                            project_id=proj.id,
                            tender_id=notice.id,
                            match_reason=f"命中甲方单位「{cust.canonical_name}」+ 评分 {evaluation.match_score}",
                            review_status="pending",
                        )
                    )

    db.flush()

    # 4. Multi-SI conflict detection + Optional EIP read-only verification
    conflicts = detect_multi_si_conflicts(all_projects)
    eip_checker = get_eip_checker()
    ai_analyzer = DeepSeekAnalyzer()

    for proj in all_projects:
        conflict_ids = conflicts.get(proj.crm_project_id, [])
        proj.has_multi_si_conflict = len(conflict_ids) > 0
        proj.conflict_project_ids = conflict_ids

        if eip_cfg.get("enabled") and proj.stagnant_days >= 14:
            eip_res = eip_checker.check_suspected_shipment(
                customer_name=proj.customer.canonical_name,
                reseller_name=proj.reseller.canonical_name if proj.reseller else None,
                product_model=proj.product_model,
                since_date=proj.entered_stage_at,
            )
            proj.eip_suspected_shipped = eip_res.matched
            proj.eip_shipment_note = eip_res.note if eip_res.matched else None
        else:
            proj.eip_suspected_shipped = False
            proj.eip_shipment_note = None

        # Active (non-false-positive, non-noise) linked tenders
        active_tenders = [
            link.tender
            for link in proj.tender_links
            if link.review_status != "false_positive" and not link.tender.is_noise_filtered
        ]
        proj.has_strong_xinchuang_alert = any(t.is_strong_xinchuang for t in active_tenders)

        # 5. DeepSeek AI cross-check (via mandatory outbound sanitizer)
        if ai_cfg.get("enabled"):
            fu_dicts = [
                {
                    "recorded_at": f.recorded_at.isoformat(),
                    "author_name": f.author_name,
                    "content": f.content,
                }
                for f in proj.followups
            ]
            tn_dicts = [
                {
                    "publish_date": t.publish_date.isoformat(),
                    "notice_type": t.notice_type,
                    "title": t.title,
                    "matched_competitors": t.matched_competitors or [],
                    "is_strong_xinchuang": t.is_strong_xinchuang,
                    "winner_name": t.winner_name,
                }
                for t in active_tenders
            ]
            ai_res = ai_analyzer.analyze_project(
                customer_name=proj.customer.canonical_name,
                reseller_name=proj.reseller.canonical_name if proj.reseller else None,
                owner_name=proj.owner_name,
                product_model=proj.product_model,
                estimated_amount=proj.estimated_amount,
                stagnant_days=proj.stagnant_days,
                followups=fu_dicts,
                linked_tenders=tn_dicts,
                reseller_risk_level=proj.reseller.risk_level if proj.reseller else "green",
                reseller_risk_summary=proj.reseller.risk_summary or "" if proj.reseller else "直客",
                eip_suspected_shipped=proj.eip_suspected_shipped,
            )
            proj.ai_summary = ai_res.summary
            proj.ai_risk_tags = ai_res.risk_tags
            proj.ai_cross_check_status = ai_res.cross_check_status
            proj.ai_cross_check_detail = ai_res.cross_check_detail
            proj.ai_next_action = ai_res.next_action
            proj.ai_analyzed_at = now
            stats["ai_analyzed"] += 1

            # Record anonymization audit trail (at most once per sync batch if none today)
            if db.query(AIAnalysisLog).filter(AIAnalysisLog.project_id == proj.id).count() == 0:
                db.add(
                    AIAnalysisLog(
                        project_id=proj.id,
                        model_name=ai_res.model_name,
                        sanitized_prompt_preview=ai_res.sanitized_prompt_preview,
                        replaced_token_count=ai_res.replaced_token_count,
                        raw_leak_check_passed=ai_res.raw_leak_check_passed,
                        response_summary=ai_res.cross_check_detail,
                    )
                )

        # Compute overall health status
        reseller_red = proj.reseller and proj.reseller.risk_level == "red"
        urgent_deadline = any(
            t.deadline_days_left is not None and 0 <= t.deadline_days_left <= 3 for t in active_tenders
        )
        if (
            proj.has_strong_xinchuang_alert
            or reseller_red
            or proj.ai_cross_check_status in ("suspected_loss", "xinchuang_blocker")
            or urgent_deadline
        ):
            proj.health_status = "critical"
        elif (
            proj.ai_cross_check_status == "external_ahead"
            or proj.stagnant_days >= 14
            or proj.has_multi_si_conflict
            or proj.eip_suspected_shipped
            or (proj.reseller and proj.reseller.risk_level == "yellow")
        ):
            proj.health_status = "warning"
        else:
            proj.health_status = "normal"

        # 6. Dispatch WeCom high-priority alert (deduplicated per project)
        if send_alerts and proj.health_status == "critical":
            already_alerted = (
                db.query(AlertLog)
                .filter(AlertLog.project_id == proj.id, AlertLog.alert_type == "high_priority")
                .first()
            )
            if not already_alerted:
                recipients = [proj.owner_wecom_id or "ops_admin", "exec_boss"]
                notifier.send_message(
                    db=db,
                    alert_type="high_priority",
                    recipient_userids=recipients,
                    title=f"🔴 S3 高危预警：{proj.customer.canonical_name}",
                    body=(
                        f"- 项目：{proj.project_name}（¥{proj.estimated_amount:,.0f}）\n"
                        f"- 负责人：{proj.owner_name}｜型号：{proj.product_model}\n"
                        f"- 风险标签：{'、'.join(proj.ai_risk_tags or ['高危异动'])}\n"
                        f"- AI 交叉核验：{proj.ai_cross_check_detail}\n"
                        f"- 建议动作：{proj.ai_next_action}"
                    ),
                    project_id=proj.id,
                )
                stats["alerts_dispatched"] += 1

    # Seed Monday liveness heartbeat log if none exists yet
    if send_alerts and db.query(AlertLog).filter(AlertLog.alert_type == "monday_heartbeat").count() == 0:
        notifier.send_monday_heartbeat(db, stats["projects_synced"], stats["alerts_dispatched"])

    db.commit()
    return stats
