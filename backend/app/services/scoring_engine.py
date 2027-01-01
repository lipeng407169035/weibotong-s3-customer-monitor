"""Scoring engine, Strong-Xinchuang red-alert detector, noise filter, and multi-SI conflict detector."""
from dataclasses import dataclass, field
from datetime import date
import re
from typing import Optional

from app.providers.tender_provider import RawTenderNotice


DEFAULT_SCORING_RULES: dict = {
    "min_score": 30,
    "positive_rules": [
        {"name": "QNAP/威联通品牌", "pattern": r"QNAP|威联通", "weight": 40, "is_competitor": False},
        {"name": "QNAP企业级型号", "pattern": r"\b(TS-h|TVS-|ES1686|ES2486|TDS-|TL-|TS-1655|TS-1273)", "weight": 20, "is_competitor": False},
        {"name": "群晖/Synology", "pattern": r"群晖|Synology|DiskStation|RackStation", "weight": 35, "is_competitor": True},
        {"name": "铁威马/绿联/极空间", "pattern": r"铁威马|TerraMaster|绿联|UGREEN|极空间|飞牛", "weight": 30, "is_competitor": True},
        {"name": "华为/H3C/浪潮/曙光存储", "pattern": r"华为存储|OceanStor|新华三|H3C|浪潮存储|曙光存储", "weight": 20, "is_competitor": True},
        {"name": "NAS/网络存储通用词", "pattern": r"NAS|网络附属存储|网络存储|磁盘阵列|存储服务器", "weight": 25, "is_competitor": False},
        {"name": "政教医院高匹配场景", "pattern": r"备份一体机|影像归档|科研.*存储|实验室.*存储|实训室.*存储|媒资存储|双机热备|万兆存储|容灾备份", "weight": 20, "is_competitor": False},
    ],
    "strong_xinchuang_patterns": [
        r"国办发〔2025〕34",
        r"强信创",
        r"鲲鹏|海光|飞腾",
        r"麒麟|统信",
        r"国密",
        r"国产化替代",
        r"20%\s*价格扣除",
    ],
    "noise_exclusion_patterns": [
        r"纯软件年维保|纯软件维保|不含硬件设备|物业保洁",
        r"运营商集采|雪亮工程集中存储",
    ],
    "deadline_reminder_days": [7, 3],
}


@dataclass
class TenderEvaluation:
    match_score: int
    matched_keywords: list[str] = field(default_factory=list)
    matched_competitors: list[str] = field(default_factory=list)
    score_breakdown: list[str] = field(default_factory=list)
    is_strong_xinchuang: bool = False
    is_noise_filtered: bool = False
    noise_reason: Optional[str] = None
    deadline_days_left: Optional[int] = None


def evaluate_tender_notice(
    notice: RawTenderNotice,
    matched_s3_customer: bool,
    rules: Optional[dict] = None,
) -> TenderEvaluation:
    cfg = rules or DEFAULT_SCORING_RULES
    text = f"{notice.title}\n{notice.content_snippet}\n{notice.winner_name or ''}"

    # 1. Check noise exclusions first (pure software maintenance, property services, etc.)
    for pat in cfg.get("noise_exclusion_patterns", []):
        if re.search(pat, text, re.IGNORECASE):
            return TenderEvaluation(
                match_score=0,
                is_noise_filtered=True,
                noise_reason=f"命中伪机会/排除规则: {pat}",
            )

    score = 0
    matched_keywords: list[str] = []
    matched_competitors: list[str] = []
    breakdown: list[str] = []

    # 2. Target S3 customer purchaser match (+50)
    if matched_s3_customer:
        score += 50
        breakdown.append("命中在途S3甲方单位 (+50)")

    # 3. Positive brand/competitor/scenario regex rules
    for rule in cfg.get("positive_rules", []):
        if re.search(rule["pattern"], text, re.IGNORECASE):
            w = int(rule["weight"])
            score += w
            matched_keywords.append(rule["name"])
            breakdown.append(f"{rule['name']} (+{w})")
            if rule.get("is_competitor"):
                matched_competitors.append(rule["name"])

    # 4. Lifecycle stage weighting
    if notice.notice_type == "采购意向公开":
        score += 20
        breakdown.append("早期采购意向公开 (+20)")
    elif notice.notice_type in ("中标结果", "废标公告"):
        score += 25
        breakdown.append(f"{notice.notice_type}关键节点 (+25)")
    elif notice.notice_type == "更正延期":
        score += 15
        breakdown.append("公告更正/延期异动 (+15)")

    # 5. Budget sweet spot (30k ~ 3M CNY)
    if notice.budget_amount and 30000 <= notice.budget_amount <= 3000000:
        score += 10
        breakdown.append("预算位于黄金区间3万~300万 (+10)")

    # 6. Deadline urgency
    days_left: Optional[int] = None
    if notice.deadline_date:
        days_left = (notice.deadline_date - date.today()).days
        if 0 <= days_left <= 7:
            score += 15
            breakdown.append(f"距截标仅剩{days_left}天 (+15)")
        elif 8 <= days_left <= 21:
            score += 5
            breakdown.append(f"距截标{days_left}天 (+5)")

    # 7. Strong Xinchuang Red Alert (NOT a positive bonus — flags potential disqualification!)
    xinchuang_hits = [
        pat for pat in cfg.get("strong_xinchuang_patterns", []) if re.search(pat, text, re.IGNORECASE)
    ]
    is_strong_xinchuang = len(xinchuang_hits) >= 2 or (
        len(xinchuang_hits) == 1 and ("强信创" in text or "国办发" in text or "鲲鹏" in text or "海光" in text)
    )
    if is_strong_xinchuang:
        breakdown.append("🔴 触发强信创/国产化红警（不加分，需售前核实是否资质受限）")

    return TenderEvaluation(
        match_score=score,
        matched_keywords=matched_keywords,
        matched_competitors=matched_competitors,
        score_breakdown=breakdown,
        is_strong_xinchuang=is_strong_xinchuang,
        is_noise_filtered=False,
        deadline_days_left=days_left,
    )


def normalize_entity_name(name: str) -> str:
    """Normalize Chinese org names for conservative matching."""
    cleaned = re.sub(r"[\s（）()·\-_,，。]", "", (name or "").strip())
    return cleaned


def detect_multi_si_conflicts(projects: list) -> dict[str, list[str]]:
    """Detect pairs of open opportunities with same normalized customer + same exact model +
    entered within 30 days + different resellers. Reminder only, never auto-blocks.
    """
    conflicts: dict[str, list[str]] = {}
    n = len(projects)
    for i in range(n):
        p1 = projects[i]
        c1 = normalize_entity_name(p1.customer.canonical_name if p1.customer else "")
        if len(c1) < 4 or not p1.product_model or not p1.reseller_id:
            continue
        for j in range(i + 1, n):
            p2 = projects[j]
            c2 = normalize_entity_name(p2.customer.canonical_name if p2.customer else "")
            if c1 != c2:
                continue
            if p1.product_model.strip().lower() != p2.product_model.strip().lower():
                continue
            if not p2.reseller_id or p1.reseller_id == p2.reseller_id:
                continue
            if p1.entered_stage_at and p2.entered_stage_at:
                if abs((p1.entered_stage_at - p2.entered_stage_at).days) > 30:
                    continue
            conflicts.setdefault(p1.crm_project_id, []).append(p2.crm_project_id)
            conflicts.setdefault(p2.crm_project_id, []).append(p1.crm_project_id)
    return conflicts
