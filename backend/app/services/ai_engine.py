"""DeepSeek Official API integration with MANDATORY intranet outbound anonymization gateway."""
from dataclasses import dataclass, field
import json
import re
from typing import Optional

import httpx

from app.core.config import get_settings


def _amount_band(amount: float) -> str:
    if amount < 50000:
        return "[金额区间:5万以下]"
    if amount < 150000:
        return "[金额区间:5~15万]"
    if amount < 300000:
        return "[金额区间:15~30万]"
    if amount < 600000:
        return "[金额区间:30~60万]"
    return "[金额区间:60万以上]"


@dataclass
class SanitizedPayload:
    sanitized_text: str
    reverse_map: dict[str, str]
    replaced_count: int
    leak_check_passed: bool


class OutboundSanitizer:
    """Replaces sensitive business identifiers before any prompt leaves the intranet."""

    PHONE_RE = re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")
    EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
    CRM_ID_RE = re.compile(r"CRM-\d{4}-[A-Z0-9-]+")

    def sanitize(
        self,
        raw_text: str,
        customer_name: str,
        reseller_name: Optional[str],
        owner_name: str,
        estimated_amount: float,
        extra_sensitive_terms: Optional[list[str]] = None,
    ) -> SanitizedPayload:
        text = raw_text
        reverse_map: dict[str, str] = {}
        count = 0

        replacements: list[tuple[str, str]] = []
        if customer_name:
            replacements.append((customer_name, "[甲方_ORG]"))
            # Also mask prefix before 大学/医院/集团/中心/学院/中学 if >=4 chars
            if len(customer_name) >= 4:
                replacements.append((customer_name[:4], "[甲方简称]"))
        if reseller_name:
            replacements.append((reseller_name, "[中间商_SI]"))
            if len(reseller_name) >= 4:
                replacements.append((reseller_name[:4], "[中间商简称]"))
        if owner_name:
            replacements.append((owner_name, "[业务员_A]"))
        for idx, term in enumerate(extra_sensitive_terms or []):
            if term and len(term) >= 2:
                replacements.append((term, f"[敏感词_{idx + 1}]"))

        # Longest first to prevent partial overlap leaks
        replacements.sort(key=lambda pair: len(pair[0]), reverse=True)
        for secret, placeholder in replacements:
            if secret in text:
                text = text.replace(secret, placeholder)
                reverse_map[placeholder] = secret
                count += 1

        # Mask exact numeric amounts matching estimated_amount
        exact_int = str(int(round(estimated_amount)))
        wan_str = f"{estimated_amount / 10000:.1f}万"
        for amt_token in (exact_int, f"{estimated_amount:,.0f}", wan_str):
            if amt_token and len(amt_token) >= 4 and amt_token in text:
                band = _amount_band(estimated_amount)
                text = text.replace(amt_token, band)
                count += 1

        # Mask phones, emails, internal CRM project IDs
        text, n_phone = self.PHONE_RE.subn("[手机号_MASKED]", text)
        text, n_email = self.EMAIL_RE.subn("[邮箱_MASKED]", text)
        text, n_id = self.CRM_ID_RE.subn("[内部单号_MASKED]", text)
        count += n_phone + n_email + n_id

        # Hard leak self-check before outbound transmission
        must_not_appear = [t for t in [customer_name, reseller_name, owner_name] if t and len(t) >= 2]
        leak_check_passed = all(term not in text for term in must_not_appear)
        return SanitizedPayload(
            sanitized_text=text,
            reverse_map=reverse_map,
            replaced_count=count,
            leak_check_passed=leak_check_passed,
        )

    def restore(self, text: str, reverse_map: dict[str, str]) -> str:
        restored = text
        for placeholder, original in reverse_map.items():
            restored = restored.replace(placeholder, original)
        return restored


@dataclass
class AIAnalysisResult:
    summary: str
    risk_tags: list[str] = field(default_factory=list)
    cross_check_status: str = "consistent"  # consistent | external_ahead | suspected_loss | xinchuang_blocker
    cross_check_detail: str = ""
    next_action: str = ""
    model_name: str = "deepseek-chat (offline-fallback)"
    sanitized_prompt_preview: str = ""
    replaced_token_count: int = 0
    raw_leak_check_passed: bool = True


class DeepSeekAnalyzer:
    """Calls DeepSeek Official API with mandatory anonymization, or runs deterministic local fallback."""

    def __init__(self) -> None:
        self.sanitizer = OutboundSanitizer()

    def analyze_project(
        self,
        customer_name: str,
        reseller_name: Optional[str],
        owner_name: str,
        product_model: str,
        estimated_amount: float,
        stagnant_days: int,
        followups: list[dict],
        linked_tenders: list[dict],
        reseller_risk_level: str,
        reseller_risk_summary: str,
        eip_suspected_shipped: bool = False,
        enable_remote_ai: bool = True,
    ) -> AIAnalysisResult:
        followup_lines = [
            f"- [{f['recorded_at'][:10]}] {f['author_name']}: {f['content']}"
            for f in followups[:5]
        ] or ["- （系统暂无人工跟进记录）"]

        tender_lines = [
            f"- [{t['publish_date']}] {t['notice_type']} | {t['title']} | 竞品:{','.join(t.get('matched_competitors', [])) or '无'} | 强信创:{t.get('is_strong_xinchuang', False)} | 中标商:{t.get('winner_name') or '无'}"
            for t in linked_tenders
        ] or ["- （近期无关联外部标讯）"]

        raw_prompt = (
            f"项目主体: {customer_name}，中间商: {reseller_name or '直客'}，负责人: {owner_name}\n"
            f"型号: {product_model}，预计金额: {estimated_amount:.0f} ({_amount_band(estimated_amount)})，停滞天数: {stagnant_days}天\n"
            f"中间商企查查风控: {reseller_risk_level} ({reseller_risk_summary})\n"
            f"最近跟进记录:\n" + "\n".join(followup_lines) + "\n"
            f"外部标讯动态:\n" + "\n".join(tender_lines)
        )

        sanitized = self.sanitizer.sanitize(
            raw_text=raw_prompt,
            customer_name=customer_name,
            reseller_name=reseller_name,
            owner_name=owner_name,
            estimated_amount=estimated_amount,
        )

        settings = get_settings()
        if (
            enable_remote_ai
            and settings.deepseek_api_key
            and sanitized.leak_check_passed
        ):
            try:
                return self._call_deepseek_api(sanitized, settings)
            except Exception:
                # Graceful fallback so monitoring never breaks on remote LLM timeout
                pass

        return self._deterministic_analysis(
            sanitized=sanitized,
            customer_name=customer_name,
            reseller_name=reseller_name,
            stagnant_days=stagnant_days,
            followups=followups,
            linked_tenders=linked_tenders,
            reseller_risk_level=reseller_risk_level,
            eip_suspected_shipped=eip_suspected_shipped,
        )

    def _call_deepseek_api(self, sanitized: SanitizedPayload, settings) -> AIAnalysisResult:
        system_msg = (
            "你是威博通企业级存储销售风控专家。请根据已脱敏的商机跟进与外部标讯，"
            "输出严格 JSON：{\"summary\":\"一句话总结\",\"risk_tags\":[\"标签\"],"
            "\"cross_check_status\":\"consistent|external_ahead|suspected_loss|xinchuang_blocker\","
            "\"cross_check_detail\":\"交叉核验说明\",\"next_action\":\"建议下一步\"}。"
        )
        headers = {
            "Authorization": f"Bearer {settings.deepseek_api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": settings.deepseek_model,
            "temperature": 0.1,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_msg},
                {"role": "user", "content": sanitized.sanitized_text},
            ],
        }
        with httpx.Client(timeout=20.0) as client:
            resp = client.post(
                f"{settings.deepseek_api_base_url.rstrip('/')}/chat/completions",
                headers=headers,
                json=payload,
            )
            resp.raise_for_status()
            content = resp.json()["choices"][0]["message"]["content"]
        parsed = json.loads(content)
        return AIAnalysisResult(
            summary=self.sanitizer.restore(parsed.get("summary", ""), sanitized.reverse_map),
            risk_tags=parsed.get("risk_tags", []),
            cross_check_status=parsed.get("cross_check_status", "consistent"),
            cross_check_detail=self.sanitizer.restore(parsed.get("cross_check_detail", ""), sanitized.reverse_map),
            next_action=self.sanitizer.restore(parsed.get("next_action", ""), sanitized.reverse_map),
            model_name=settings.deepseek_model,
            sanitized_prompt_preview=sanitized.sanitized_text,
            replaced_token_count=sanitized.replaced_count,
            raw_leak_check_passed=sanitized.leak_check_passed,
        )

    def _deterministic_analysis(
        self,
        sanitized: SanitizedPayload,
        customer_name: str,
        reseller_name: Optional[str],
        stagnant_days: int,
        followups: list[dict],
        linked_tenders: list[dict],
        reseller_risk_level: str,
        eip_suspected_shipped: bool,
    ) -> AIAnalysisResult:
        risk_tags: list[str] = []
        latest_text = followups[0]["content"] if followups else ""
        all_fu_text = " ".join(f["content"] for f in followups)

        cross_status = "consistent"
        cross_detail = "CRM 跟进节奏与外部公开标讯基本一致。"
        next_action = "按原计划跟进决策节点并及时更新 CRM 记录。"

        # Detect HDD surge / budget pressure / credit term
        if any(k in all_fu_text for k in ("硬盘", "涨价", "预算")):
            risk_tags.append("含盘预算/硬盘涨价承压")
        if any(k in all_fu_text for k in ("账期", "资金周转")):
            risk_tags.append("中间商账期/资金风险")
        if any(k in all_fu_text for k in ("群晖", "绿联", "华为", "铁威马")):
            risk_tags.append("存在竞品介入")
        if reseller_risk_level == "red":
            risk_tags.append("中间商高危风控")
        elif reseller_risk_level == "yellow":
            risk_tags.append("中间商风控关注")
        if stagnant_days >= 14:
            risk_tags.append(f"跟进停滞{stagnant_days}天")

        # Cross-check external tenders vs CRM followups
        for t in linked_tenders:
            if t.get("is_strong_xinchuang"):
                cross_status = "xinchuang_blocker"
                risk_tags.append("强信创红警")
                cross_detail = (
                    f"外部更正/招标公告（{t['publish_date']}）已明确引入强信创/国产化锁定条款（鲲鹏/海光/麒麟/国密），"
                    f"而 CRM 最新跟进仍显示“待确认是否纳入信创”，项目存在资质受限风险。"
                )
                next_action = "立即联动售前 FAE 核查是否可拆分非信创边缘归档包，否则及时评估投入止损。"
                break
            if t["notice_type"] == "中标结果":
                winner = t.get("winner_name") or ""
                if (reseller_name and winner and reseller_name not in winner) or t.get("matched_competitors"):
                    cross_status = "suspected_loss"
                    risk_tags.append("疑似截胡/丢单")
                    cross_detail = (
                        f"外部已于 {t['publish_date']} 公示中标结果（中标商：{winner or '其他供应商'}，"
                        f"命中竞品：{','.join(t.get('matched_competitors', [])) or '待确认'}），"
                        f"但 CRM 仍处于在途未结状态。"
                    )
                    next_action = "请负责人 24 小时内核实是否已丢单或为同一客户另一标段，复盘竞品价格与方案。"
                    break
            if t["notice_type"] in ("采购意向公开", "招标公告"):
                if any(k in latest_text for k in ("尚未听说挂网", "等采购审批", "等财政拨款")) or stagnant_days >= 7:
                    cross_status = "external_ahead"
                    risk_tags.append("外部已挂网·跟进滞后")
                    cross_detail = (
                        f"外部平台已于 {t['publish_date']} 发布「{t['notice_type']}」，"
                        f"但 CRM 最近一次跟进（{stagnant_days} 天前）尚未体现挂网/标书准备进度，存在信息差。"
                    )
                    next_action = "立即将公告原文及预算发给对应业务员与中间商，抢在正式发标/截标前确认技术参数。"

        if eip_suspected_shipped:
            risk_tags.append("EIP疑似已出货")
            cross_detail = "CRM 已停滞超 30 天，但 EIP 检出同渠道同型号近期出货记录，建议先核单再催单。"
            next_action = "联系渠道核对 EIP 订单归属，确认是否已成单未在 CRM 关单。"

        # Deduplicate risk tags preserving order
        seen = set()
        dedup_tags = []
        for tag in risk_tags:
            if tag not in seen:
                seen.add(tag)
                dedup_tags.append(tag)

        summary_base = latest_text[:68] + ("…" if len(latest_text) > 68 else "") if latest_text else "暂无人工跟进备注，需业务员补充状态"
        summary = f"最新进展：{summary_base}"

        return AIAnalysisResult(
            summary=summary,
            risk_tags=dedup_tags,
            cross_check_status=cross_status,
            cross_check_detail=cross_detail,
            next_action=next_action,
            model_name="deepseek-chat (sanitized-local-engine)",
            sanitized_prompt_preview=sanitized.sanitized_text,
            replaced_token_count=sanitized.replaced_count,
            raw_leak_check_passed=sanitized.leak_check_passed,
        )
