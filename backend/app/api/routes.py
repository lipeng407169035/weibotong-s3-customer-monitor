"""FastAPI REST endpoints with strict server-side L1/L2/L3 RBAC data isolation."""
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.security import (
    create_access_token,
    get_current_user,
    require_l1_admin,
    verify_password,
    visible_owner_crm_ids,
)
from app.models.entities import (
    AIAnalysisLog,
    AlertLog,
    ApiUsageLog,
    CustomerEntity,
    Department,
    Project,
    ProjectTenderLink,
    ResellerEntity,
    SystemSetting,
    TenderNotice,
    User,
)
from app.services.sync_orchestrator import get_setting_value, run_full_monitoring_cycle
from app.services.wecom_notifier import WeComNotifier

router = APIRouter(prefix="/api")


# --- Pydantic Schemas ---


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=64)
    password: str = Field(..., min_length=1, max_length=128)


class FeedbackRequest(BaseModel):
    status: str = Field(..., max_length=64)
    note: str = Field("", max_length=500)


class AliasRequest(BaseModel):
    alias: str = Field(..., min_length=2, max_length=128)


class TenderReviewRequest(BaseModel):
    review_status: str = Field(..., pattern="^(confirmed|false_positive|pending)$")


class SettingUpdateRequest(BaseModel):
    value_json: dict


# --- Helper ---


def _apply_project_rbac(query, user: User, db: Session):
    allowed = visible_owner_crm_ids(user, db)
    if allowed is not None:
        query = query.filter(Project.owner_crm_id.in_(allowed))
    return query


def _serialize_project_summary(p: Project) -> dict:
    active_links = [
        lnk
        for lnk in p.tender_links
        if lnk.review_status != "false_positive" and not lnk.tender.is_noise_filtered
    ]
    urgent_days = [
        lnk.tender.deadline_days_left
        for lnk in active_links
        if lnk.tender.deadline_days_left is not None and lnk.tender.deadline_days_left >= 0
    ]
    return {
        "id": p.id,
        "crm_project_id": p.crm_project_id,
        "project_name": p.project_name,
        "stage": p.stage,
        "customer_id": p.customer_id,
        "customer_name": p.customer.canonical_name if p.customer else "",
        "customer_aliases": p.customer.aliases if p.customer else [],
        "reseller_id": p.reseller_id,
        "reseller_name": p.reseller.canonical_name if p.reseller else "直客",
        "reseller_risk_level": p.reseller.risk_level if p.reseller else "green",
        "product_model": p.product_model,
        "estimated_amount": p.estimated_amount,
        "industry": p.industry,
        "province": p.province,
        "city": p.city,
        "owner_crm_id": p.owner_crm_id,
        "owner_name": p.owner_name,
        "owner_wecom_id": p.owner_wecom_id,
        "department_code": p.department_code,
        "entered_stage_at": p.entered_stage_at.isoformat() if p.entered_stage_at else None,
        "expected_close_date": p.expected_close_date.isoformat() if p.expected_close_date else None,
        "last_followup_at": p.last_followup_at.isoformat() if p.last_followup_at else None,
        "stagnant_days": p.stagnant_days,
        "health_status": p.health_status,
        "has_strong_xinchuang_alert": p.has_strong_xinchuang_alert,
        "has_multi_si_conflict": p.has_multi_si_conflict,
        "conflict_project_ids": p.conflict_project_ids or [],
        "eip_suspected_shipped": p.eip_suspected_shipped,
        "eip_shipment_note": p.eip_shipment_note,
        "sales_feedback_status": p.sales_feedback_status,
        "sales_feedback_note": p.sales_feedback_note,
        "ai_summary": p.ai_summary,
        "ai_risk_tags": p.ai_risk_tags or [],
        "ai_cross_check_status": p.ai_cross_check_status,
        "ai_cross_check_detail": p.ai_cross_check_detail,
        "ai_next_action": p.ai_next_action,
        "linked_tender_count": len(active_links),
        "nearest_deadline_days": min(urgent_days) if urgent_days else None,
    }


# --- Health & Auth ---


@router.get("/health")
def health_check():
    return {"status": "ok", "service": "weibotong-s3-monitor"}


@router.post("/auth/login")
def login(req: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == req.username.strip(), User.is_active.is_(True)).first()
    if not user or not verify_password(req.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="用户名或密码错误")

    token = create_access_token(user.id, user.username, user.role_level)
    dept_name = user.department.name if user.department else "未分配"
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "username": user.username,
            "display_name": user.display_name,
            "email": user.email,
            "role_level": user.role_level,
            "department_name": dept_name,
            "crm_sales_id": user.crm_sales_id,
            "wecom_userid": user.wecom_userid,
        },
    }


@router.get("/auth/me")
def get_me(user: User = Depends(get_current_user)):
    return {
        "id": user.id,
        "username": user.username,
        "display_name": user.display_name,
        "email": user.email,
        "role_level": user.role_level,
        "department_name": user.department.name if user.department else "未分配",
        "crm_sales_id": user.crm_sales_id,
        "wecom_userid": user.wecom_userid,
    }


# --- Dashboard Overview ---


@router.get("/dashboard/overview")
def dashboard_overview(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = _apply_project_rbac(
        db.query(Project).options(
            joinedload(Project.customer),
            joinedload(Project.reseller),
            joinedload(Project.tender_links).joinedload(ProjectTenderLink.tender),
        ),
        user,
        db,
    )
    projects = q.all()

    total_projects = len(projects)
    total_amount = sum(p.estimated_amount for p in projects)
    critical_count = sum(1 for p in projects if p.health_status == "critical")
    xinchuang_count = sum(1 for p in projects if p.has_strong_xinchuang_alert)
    stagnant_14_count = sum(1 for p in projects if p.stagnant_days >= 14)
    conflict_count = sum(1 for p in projects if p.has_multi_si_conflict)
    eip_shipped_count = sum(1 for p in projects if p.eip_suspected_shipped)
    ai_mismatch_count = sum(
        1 for p in projects if p.ai_cross_check_status in ("external_ahead", "suspected_loss", "xinchuang_blocker")
    )

    visible_tender_ids: set[int] = set()
    urgent_deadline_count = 0
    intent_count = 0
    visible_reseller_ids: set[int] = set()

    province_stats: dict[str, dict] = {}
    industry_stats: dict[str, dict] = {}
    tender_type_counts: dict[str, int] = {
        "采购意向公开": 0,
        "招标公告": 0,
        "更正延期": 0,
        "中标结果": 0,
        "废标公告": 0,
    }

    for p in projects:
        prov = p.province or "其他"
        province_stats.setdefault(prov, {"name": prov, "count": 0, "amount": 0.0, "critical": 0})
        province_stats[prov]["count"] += 1
        province_stats[prov]["amount"] += p.estimated_amount
        if p.health_status == "critical":
            province_stats[prov]["critical"] += 1

        ind = p.industry or "其他"
        industry_stats.setdefault(ind, {"name": ind, "count": 0, "amount": 0.0})
        industry_stats[ind]["count"] += 1
        industry_stats[ind]["amount"] += p.estimated_amount

        if p.reseller_id:
            visible_reseller_ids.add(p.reseller_id)

        for lnk in p.tender_links:
            if lnk.review_status == "false_positive" or lnk.tender.is_noise_filtered:
                continue
            if lnk.tender_id not in visible_tender_ids:
                visible_tender_ids.add(lnk.tender_id)
                t = lnk.tender
                tender_type_counts[t.notice_type] = tender_type_counts.get(t.notice_type, 0) + 1
                if t.notice_type == "采购意向公开":
                    intent_count += 1
                if t.deadline_days_left is not None and 0 <= t.deadline_days_left <= 7:
                    urgent_deadline_count += 1

    red_reseller_count = 0
    if visible_reseller_ids:
        red_reseller_count = (
            db.query(ResellerEntity)
            .filter(ResellerEntity.id.in_(visible_reseller_ids), ResellerEntity.risk_level == "red")
            .count()
        )

    # Top priority action cards
    priority_projects = sorted(
        projects,
        key=lambda p: (
            0 if p.health_status == "critical" else (1 if p.health_status == "warning" else 2),
            -p.estimated_amount,
        ),
    )[:6]

    s2_cfg = get_setting_value(db, "include_s2_min_amount", {"enabled": False, "min_amount": 50000})
    eip_cfg = get_setting_value(db, "eip_verify_enabled", {"enabled": True})

    return {
        "role_level": user.role_level,
        "scope_label": (
            "全国全量视角（L1）"
            if user.role_level == "L1"
            else (
                f"{user.department.name if user.department else '本团队'}视角（L2）"
                if user.role_level == "L2"
                else f"个人名下视角 · {user.display_name}（L3）"
            )
        ),
        "active_config": {
            "include_s2_enabled": bool(s2_cfg.get("enabled")),
            "include_s2_min_amount": s2_cfg.get("min_amount", 50000),
            "eip_verify_enabled": bool(eip_cfg.get("enabled")),
        },
        "kpis": {
            "total_projects": total_projects,
            "total_amount": total_amount,
            "critical_count": critical_count,
            "intent_count": intent_count,
            "urgent_deadline_count": urgent_deadline_count,
            "xinchuang_count": xinchuang_count,
            "red_reseller_count": red_reseller_count,
            "stagnant_14_count": stagnant_14_count,
            "ai_mismatch_count": ai_mismatch_count,
            "conflict_count": conflict_count,
            "eip_shipped_count": eip_shipped_count,
        },
        "province_distribution": sorted(province_stats.values(), key=lambda x: x["amount"], reverse=True),
        "industry_distribution": sorted(industry_stats.values(), key=lambda x: x["amount"], reverse=True),
        "tender_lifecycle": [{"stage": k, "count": v} for k, v in tender_type_counts.items()],
        "priority_alerts": [_serialize_project_summary(p) for p in priority_projects],
    }


# --- Projects & Dual-Track Detail ---


@router.get("/projects")
def list_projects(
    industry: Optional[str] = Query(None),
    province: Optional[str] = Query(None),
    health: Optional[str] = Query(None),
    stage: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = _apply_project_rbac(
        db.query(Project).options(
            joinedload(Project.customer),
            joinedload(Project.reseller),
            joinedload(Project.tender_links).joinedload(ProjectTenderLink.tender),
        ),
        user,
        db,
    )
    if industry:
        q = q.filter(Project.industry == industry)
    if province:
        q = q.filter(Project.province == province)
    if health:
        q = q.filter(Project.health_status == health)
    if stage:
        q = q.filter(Project.stage == stage)

    rows = q.order_by(Project.estimated_amount.desc()).all()
    if search:
        kw = search.strip().lower()
        rows = [
            p
            for p in rows
            if kw in p.project_name.lower()
            or kw in (p.customer.canonical_name.lower() if p.customer else "")
            or kw in (p.reseller.canonical_name.lower() if p.reseller else "")
            or kw in p.product_model.lower()
            or kw in p.owner_name.lower()
        ]
    return {"items": [_serialize_project_summary(p) for p in rows], "total": len(rows)}


@router.get("/projects/{project_id}")
def get_project_detail(
    project_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = _apply_project_rbac(
        db.query(Project)
        .filter(Project.id == project_id)
        .options(
            joinedload(Project.customer),
            joinedload(Project.reseller).joinedload(ResellerEntity.risk_events),
            joinedload(Project.followups),
            joinedload(Project.tender_links).joinedload(ProjectTenderLink.tender),
        ),
        user,
        db,
    )
    proj = q.first()
    if not proj:
        raise HTTPException(status_code=404, detail="项目不存在或无权查看")

    summary = _serialize_project_summary(proj)
    followups = [
        {
            "id": f.id,
            "crm_followup_id": f.crm_followup_id,
            "author_name": f.author_name,
            "recorded_at": f.recorded_at.isoformat(),
            "content": f.content,
            "is_system_event": f.is_system_event,
        }
        for f in proj.followups
    ]

    tenders = []
    for lnk in sorted(proj.tender_links, key=lambda x: x.tender.publish_date, reverse=True):
        t = lnk.tender
        tenders.append(
            {
                "link_id": lnk.id,
                "tender_id": t.id,
                "review_status": lnk.review_status,
                "match_reason": lnk.match_reason,
                "source_provider": t.source_provider,
                "notice_type": t.notice_type,
                "title": t.title,
                "purchaser_name": t.purchaser_name,
                "winner_name": t.winner_name,
                "budget_amount": t.budget_amount,
                "publish_date": t.publish_date.isoformat(),
                "deadline_date": t.deadline_date.isoformat() if t.deadline_date else None,
                "deadline_days_left": t.deadline_days_left,
                "source_url": t.source_url,
                "content_snippet": t.content_snippet,
                "match_score": t.match_score,
                "matched_keywords": t.matched_keywords or [],
                "matched_competitors": t.matched_competitors or [],
                "score_breakdown": t.score_breakdown or [],
                "is_strong_xinchuang": t.is_strong_xinchuang,
            }
        )

    reseller_card = None
    if proj.reseller:
        r = proj.reseller
        win_rate = round((r.crm_won_count / r.crm_reported_count) * 100, 1) if r.crm_reported_count else None
        reseller_card = {
            "id": r.id,
            "canonical_name": r.canonical_name,
            "credit_code": r.credit_code,
            "legal_person": r.legal_person,
            "reg_status": r.reg_status,
            "reg_capital": r.reg_capital,
            "risk_level": r.risk_level,
            "risk_score": r.risk_score,
            "risk_summary": r.risk_summary,
            "crm_reported_count": r.crm_reported_count,
            "crm_won_count": r.crm_won_count,
            "crm_win_rate_pct": win_rate,
            "recent_bid_wins": r.recent_bid_wins or [],
            "qcc_base_cached_at": r.qcc_base_cached_at.isoformat() if r.qcc_base_cached_at else None,
            "risk_events": [
                {
                    "id": e.id,
                    "category": e.category,
                    "severity": e.severity,
                    "event_date": e.event_date.isoformat(),
                    "title": e.title,
                    "detail": e.detail,
                }
                for e in sorted(r.risk_events, key=lambda x: x.event_date, reverse=True)
            ],
        }

    ai_audit = (
        db.query(AIAnalysisLog)
        .filter(AIAnalysisLog.project_id == proj.id)
        .order_by(AIAnalysisLog.created_at.desc())
        .first()
    )

    return {
        "project": summary,
        "followups": followups,
        "tenders": tenders,
        "reseller": reseller_card,
        "ai_audit": (
            {
                "model_name": ai_audit.model_name,
                "replaced_token_count": ai_audit.replaced_token_count,
                "raw_leak_check_passed": ai_audit.raw_leak_check_passed,
                "sanitized_prompt_preview": ai_audit.sanitized_prompt_preview,
                "created_at": ai_audit.created_at.isoformat(),
            }
            if ai_audit
            else None
        ),
    }


@router.post("/projects/{project_id}/feedback")
def submit_sales_feedback(
    project_id: int,
    req: FeedbackRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    proj = _apply_project_rbac(db.query(Project).filter(Project.id == project_id), user, db).first()
    if not proj:
        raise HTTPException(status_code=404, detail="项目不存在或无权操作")
    proj.sales_feedback_status = req.status
    proj.sales_feedback_note = req.note
    db.commit()
    return {"ok": True, "sales_feedback_status": proj.sales_feedback_status, "sales_feedback_note": proj.sales_feedback_note}


@router.post("/customers/{customer_id}/aliases")
def add_customer_alias(
    customer_id: int,
    req: AliasRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cust = db.query(CustomerEntity).filter(CustomerEntity.id == customer_id).first()
    if not cust:
        raise HTTPException(status_code=404, detail="甲方单位不存在")
    aliases = list(cust.aliases or [])
    clean = req.alias.strip()
    if clean and clean not in aliases:
        aliases.append(clean)
        cust.aliases = aliases
        db.commit()
    return {"ok": True, "aliases": cust.aliases}


# --- Tender & Competitor Intelligence Center ---


@router.get("/tenders")
def list_tenders(
    notice_type: Optional[str] = Query(None),
    only_xinchuang: bool = Query(False),
    only_competitor: bool = Query(False),
    include_noise: bool = Query(False),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    visible_projects = _apply_project_rbac(db.query(Project.id), user, db).all()
    visible_pids = {row[0] for row in visible_projects}

    links = (
        db.query(ProjectTenderLink)
        .options(
            joinedload(ProjectTenderLink.tender),
            joinedload(ProjectTenderLink.project).joinedload(Project.customer),
        )
        .filter(ProjectTenderLink.project_id.in_(visible_pids) if visible_pids else False)
        .all()
    )

    items = []
    seen_ids: set[int] = set()
    for lnk in links:
        t = lnk.tender
        if not include_noise and t.is_noise_filtered:
            continue
        if notice_type and t.notice_type != notice_type:
            continue
        if only_xinchuang and not t.is_strong_xinchuang:
            continue
        if only_competitor and not (t.matched_competitors or []):
            continue
        seen_ids.add(t.id)
        items.append(
            {
                "link_id": lnk.id,
                "tender_id": t.id,
                "project_id": lnk.project_id,
                "project_name": lnk.project.project_name,
                "owner_name": lnk.project.owner_name,
                "review_status": lnk.review_status,
                "source_provider": t.source_provider,
                "notice_type": t.notice_type,
                "title": t.title,
                "purchaser_name": t.purchaser_name,
                "winner_name": t.winner_name,
                "province": t.province,
                "budget_amount": t.budget_amount,
                "publish_date": t.publish_date.isoformat(),
                "deadline_date": t.deadline_date.isoformat() if t.deadline_date else None,
                "deadline_days_left": t.deadline_days_left,
                "source_url": t.source_url,
                "content_snippet": t.content_snippet,
                "match_score": t.match_score,
                "matched_keywords": t.matched_keywords or [],
                "matched_competitors": t.matched_competitors or [],
                "score_breakdown": t.score_breakdown or [],
                "is_strong_xinchuang": t.is_strong_xinchuang,
                "is_noise_filtered": t.is_noise_filtered,
                "noise_reason": t.noise_reason,
            }
        )

    # For L1 admins requesting include_noise, also show auto-filtered noise notices for transparency
    if include_noise and user.role_level == "L1":
        noise_rows = db.query(TenderNotice).filter(TenderNotice.is_noise_filtered.is_(True)).all()
        for t in noise_rows:
            if t.id not in seen_ids:
                items.append(
                    {
                        "link_id": None,
                        "tender_id": t.id,
                        "project_id": None,
                        "project_name": "已自动降噪过滤",
                        "owner_name": "-",
                        "review_status": "noise_filtered",
                        "source_provider": t.source_provider,
                        "notice_type": t.notice_type,
                        "title": t.title,
                        "purchaser_name": t.purchaser_name,
                        "winner_name": t.winner_name,
                        "province": t.province,
                        "budget_amount": t.budget_amount,
                        "publish_date": t.publish_date.isoformat(),
                        "deadline_date": t.deadline_date.isoformat() if t.deadline_date else None,
                        "deadline_days_left": t.deadline_days_left,
                        "source_url": t.source_url,
                        "content_snippet": t.content_snippet,
                        "match_score": t.match_score,
                        "matched_keywords": [],
                        "matched_competitors": [],
                        "score_breakdown": [],
                        "is_strong_xinchuang": False,
                        "is_noise_filtered": True,
                        "noise_reason": t.noise_reason,
                    }
                )

    items.sort(key=lambda x: (-x["match_score"], x["publish_date"]), reverse=False)
    items.sort(key=lambda x: x["match_score"], reverse=True)
    return {"items": items, "total": len(items)}


@router.patch("/tender-links/{link_id}/review")
def review_tender_link(
    link_id: int,
    req: TenderReviewRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    lnk = db.query(ProjectTenderLink).filter(ProjectTenderLink.id == link_id).first()
    if not lnk:
        raise HTTPException(status_code=404, detail="关联记录不存在")
    allowed = visible_owner_crm_ids(user, db)
    if allowed is not None and lnk.project.owner_crm_id not in allowed:
        raise HTTPException(status_code=403, detail="无权操作其他业务员的项目标讯")
    lnk.review_status = req.review_status
    lnk.reviewed_by = user.display_name
    lnk.reviewed_at = datetime.utcnow()
    db.commit()
    return {"ok": True, "link_id": lnk.id, "review_status": lnk.review_status}


# --- Reseller Risk Control Center ---


@router.get("/resellers")
def list_resellers(
    risk_level: Optional[str] = Query(None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    visible_projects = _apply_project_rbac(db.query(Project), user, db).all()
    reseller_proj_map: dict[int, list[Project]] = {}
    for p in visible_projects:
        if p.reseller_id:
            reseller_proj_map.setdefault(p.reseller_id, []).append(p)

    if not reseller_proj_map:
        return {"items": [], "total": 0}

    q = (
        db.query(ResellerEntity)
        .options(joinedload(ResellerEntity.risk_events))
        .filter(ResellerEntity.id.in_(reseller_proj_map.keys()))
    )
    if risk_level:
        q = q.filter(ResellerEntity.risk_level == risk_level)

    resellers = q.order_by(ResellerEntity.risk_score.desc()).all()
    items = []
    for r in resellers:
        linked = reseller_proj_map.get(r.id, [])
        win_rate = round((r.crm_won_count / r.crm_reported_count) * 100, 1) if r.crm_reported_count else None
        items.append(
            {
                "id": r.id,
                "canonical_name": r.canonical_name,
                "credit_code": r.credit_code,
                "legal_person": r.legal_person,
                "reg_status": r.reg_status,
                "reg_capital": r.reg_capital,
                "risk_level": r.risk_level,
                "risk_score": r.risk_score,
                "risk_summary": r.risk_summary,
                "crm_reported_count": r.crm_reported_count,
                "crm_won_count": r.crm_won_count,
                "crm_win_rate_pct": win_rate,
                "low_win_rate_warning": bool(r.crm_reported_count >= 30 and (win_rate or 0) < 5.0),
                "active_s3_count": len(linked),
                "active_s3_amount": sum(p.estimated_amount for p in linked),
                "recent_bid_wins": r.recent_bid_wins or [],
                "qcc_base_cached_at": r.qcc_base_cached_at.isoformat() if r.qcc_base_cached_at else None,
                "risk_events": [
                    {
                        "id": e.id,
                        "category": e.category,
                        "severity": e.severity,
                        "event_date": e.event_date.isoformat(),
                        "title": e.title,
                        "detail": e.detail,
                    }
                    for e in sorted(r.risk_events, key=lambda x: x.event_date, reverse=True)
                ],
            }
        )
    return {"items": items, "total": len(items)}


# --- L1 Admin: Hot Settings, Manual Sync, WeCom Logs, API Cost & Sanitizer Audit ---


@router.get("/admin/settings")
def get_admin_settings(
    _: User = Depends(require_l1_admin),
    db: Session = Depends(get_db),
):
    settings_rows = db.query(SystemSetting).all()
    alerts = db.query(AlertLog).order_by(AlertLog.created_at.desc()).limit(30).all()
    usage_rows = db.query(ApiUsageLog).all()
    ai_logs = db.query(AIAnalysisLog).order_by(AIAnalysisLog.created_at.desc()).limit(15).all()
    users = db.query(User).options(joinedload(User.department)).all()

    provider_summary: dict[str, dict] = {}
    for u in usage_rows:
        ps = provider_summary.setdefault(
            u.provider, {"provider": u.provider, "calls": 0, "cache_hits": 0, "estimated_cost_cny": 0.0}
        )
        ps["calls"] += 1
        if u.cache_hit:
            ps["cache_hits"] += 1
        ps["estimated_cost_cny"] = round(ps["estimated_cost_cny"] + u.estimated_cost_cny, 2)

    return {
        "settings": [
            {
                "key": s.key,
                "value_json": s.value_json,
                "description": s.description,
                "updated_by": s.updated_by,
                "updated_at": s.updated_at.isoformat() if s.updated_at else None,
            }
            for s in settings_rows
        ],
        "api_usage": list(provider_summary.values()),
        "alert_logs": [
            {
                "id": a.id,
                "alert_type": a.alert_type,
                "recipient_userids": a.recipient_userids,
                "title": a.title,
                "body": a.body,
                "delivery_status": a.delivery_status,
                "created_at": a.created_at.isoformat(),
            }
            for a in alerts
        ],
        "ai_audit_logs": [
            {
                "id": lg.id,
                "project_id": lg.project_id,
                "model_name": lg.model_name,
                "replaced_token_count": lg.replaced_token_count,
                "raw_leak_check_passed": lg.raw_leak_check_passed,
                "sanitized_prompt_preview": lg.sanitized_prompt_preview[:260],
                "created_at": lg.created_at.isoformat(),
            }
            for lg in ai_logs
        ],
        "users": [
            {
                "id": u.id,
                "username": u.username,
                "display_name": u.display_name,
                "role_level": u.role_level,
                "department_name": u.department.name if u.department else "-",
                "crm_sales_id": u.crm_sales_id,
                "wecom_userid": u.wecom_userid,
                "is_active": u.is_active,
            }
            for u in users
        ],
    }


@router.put("/admin/settings/{key}")
def update_admin_setting(
    key: str,
    req: SettingUpdateRequest,
    admin: User = Depends(require_l1_admin),
    db: Session = Depends(get_db),
):
    row = db.query(SystemSetting).filter(SystemSetting.key == key).first()
    if not row:
        raise HTTPException(status_code=404, detail="配置项不存在")
    # Compliance guardrail: never allow disabling outbound anonymization for remote LLM
    if key == "ai_analysis_config":
        req.value_json["force_outbound_anonymize"] = True
    row.value_json = req.value_json
    row.updated_by = admin.display_name
    row.updated_at = datetime.utcnow()
    db.commit()

    # Re-run lightweight sync immediately when scope/EIP settings toggle so UI reflects instantly
    sync_stats = None
    if key in ("include_s2_min_amount", "eip_verify_enabled", "scoring_rules"):
        sync_stats = run_full_monitoring_cycle(db, send_alerts=False)
    return {"ok": True, "key": key, "value_json": row.value_json, "sync_stats": sync_stats}


@router.post("/admin/sync")
def trigger_manual_sync(
    _: User = Depends(require_l1_admin),
    db: Session = Depends(get_db),
):
    stats = run_full_monitoring_cycle(db, send_alerts=True)
    return {"ok": True, "stats": stats}


@router.post("/admin/test-heartbeat")
def trigger_test_heartbeat(
    _: User = Depends(require_l1_admin),
    db: Session = Depends(get_db),
):
    count = db.query(Project).count()
    log = WeComNotifier().send_monday_heartbeat(db, monitored_count=count, new_alerts_count=0)
    db.commit()
    return {"ok": True, "alert_id": log.id, "delivery_status": log.delivery_status}
