"""Pluggable Qichacha (企查查) OpenAPI provider with 180-day base profile cache."""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import date, timedelta
import hashlib
import time
from typing import Optional

import httpx

from app.core.config import get_settings


@dataclass
class RawRiskEvent:
    external_event_id: str
    category: str  # 司法涉诉 / 失信被执行 / 经营异常 / 欠税公告 / 法人高管变更
    severity: str  # high / medium / low
    event_date: date
    title: str
    detail: str


@dataclass
class RawResellerProfile:
    canonical_name: str
    credit_code: str
    legal_person: str
    reg_status: str
    reg_capital: str
    crm_reported_count: int = 0
    crm_won_count: int = 0
    recent_bid_wins: list[dict] = field(default_factory=list)
    risk_events: list[RawRiskEvent] = field(default_factory=list)


class QccProvider(ABC):
    provider_name: str = "qcc"

    @abstractmethod
    def fetch_reseller_risk(self, company_name: str) -> RawResellerProfile:
        """Fetch enterprise base profile + judicial/dishonest/abnormal/tax/executive changes."""


class MockQccProvider(QccProvider):
    """Realistic reseller risk profiles including high-risk red flags & low-win-rate SI warning."""

    provider_name = "mock_qcc"

    def fetch_reseller_risk(self, company_name: str) -> RawResellerProfile:
        today = date.today()
        profiles = {
            "广州宏业音视频科技有限公司": RawResellerProfile(
                canonical_name="广州宏业音视频科技有限公司",
                credit_code="91440101MA59K82X1P",
                legal_person="张伟东",
                reg_status="存续（风险预警）",
                reg_capital="1000万元人民币",
                crm_reported_count=94,
                crm_won_count=2,  # Mirrors backtest finding: <5% win rate SI!
                recent_bid_wins=[
                    {
                        "date": (today - timedelta(days=18)).isoformat(),
                        "project": "某传媒工作室存储升级采购",
                        "brand_hint": "群晖 Synology",
                        "amount": 86000,
                    }
                ],
                risk_events=[
                    RawRiskEvent(
                        external_event_id="QCC-GZHY-001",
                        category="失信被执行",
                        severity="high",
                        event_date=today - timedelta(days=6),
                        title="新增被执行人记录（执行标的 142.8 万元）",
                        detail="广州市天河区人民法院立案执行，案号 (2026)粤0106执8842号，存在严重回款及履约违约风险。",
                    ),
                    RawRiskEvent(
                        external_event_id="QCC-GZHY-002",
                        category="欠税公告",
                        severity="high",
                        event_date=today - timedelta(days=14),
                        title="税务局发布增值税欠税公告（余额 28.4 万元）",
                        detail="国家税务总局广州市税务局公示欠税记录，建议严控账期、要求全款提货。",
                    ),
                    RawRiskEvent(
                        external_event_id="QCC-GZHY-003",
                        category="法人高管变更",
                        severity="medium",
                        event_date=today - timedelta(days=25),
                        title="法定代表人及执行董事发生变更",
                        detail="原法定代表人退出，变更后需重新核实签约授权书与实控人背景。",
                    ),
                ],
            ),
            "山东瑞达教育装备有限公司": RawResellerProfile(
                canonical_name="山东瑞达教育装备有限公司",
                credit_code="91370100MA3C9P442L",
                legal_person="王建国",
                reg_status="存续",
                reg_capital="2000万元人民币",
                crm_reported_count=70,
                crm_won_count=3,
                recent_bid_wins=[
                    {
                        "date": (today - timedelta(days=10)).isoformat(),
                        "project": "某职校电子阅览室设备采购",
                        "brand_hint": "绿联 / 国产组装",
                        "amount": 115000,
                    }
                ],
                risk_events=[
                    RawRiskEvent(
                        external_event_id="QCC-SDRD-001",
                        category="司法涉诉",
                        severity="medium",
                        event_date=today - timedelta(days=11),
                        title="买卖合同纠纷开庭公告（被告）",
                        detail="与上游硬件分销商存在货款结算纠纷，涉案金额 45 万元。",
                    ),
                    RawRiskEvent(
                        external_event_id="QCC-SDRD-002",
                        category="经营异常",
                        severity="medium",
                        event_date=today - timedelta(days=30),
                        title="通过登记的住所无法联系（已移入经营异常名录）",
                        detail="济南市市场监督管理局列入经营异常名录，请核实办公地址及开票资质。",
                    ),
                ],
            ),
            "上海恒通信息系统集成有限公司": RawResellerProfile(
                canonical_name="上海恒通信息系统集成有限公司",
                credit_code="91310115789521403G",
                legal_person="李志明",
                reg_status="存续",
                reg_capital="5000万元人民币",
                crm_reported_count=48,
                crm_won_count=19,
                recent_bid_wins=[
                    {
                        "date": (today - timedelta(days=9)).isoformat(),
                        "project": "上海某高校科研计算节点扩容",
                        "brand_hint": "QNAP 威联通",
                        "amount": 268000,
                    }
                ],
                risk_events=[],
            ),
            "江苏智联医疗科技股份有限公司": RawResellerProfile(
                canonical_name="江苏智联医疗科技股份有限公司",
                credit_code="91320500695412088K",
                legal_person="赵敏华",
                reg_status="存续",
                reg_capital="3500万元人民币",
                crm_reported_count=32,
                crm_won_count=14,
                recent_bid_wins=[
                    {
                        "date": (today - timedelta(days=20)).isoformat(),
                        "project": "苏南某三甲医院影像备份存储",
                        "brand_hint": "QNAP 威联通",
                        "amount": 390000,
                    }
                ],
                risk_events=[],
            ),
            "北京华信数码科技有限公司": RawResellerProfile(
                canonical_name="北京华信数码科技有限公司",
                credit_code="91110108551398421B",
                legal_person="孙立军",
                reg_status="存续",
                reg_capital="8000万元人民币",
                crm_reported_count=26,
                crm_won_count=9,
                recent_bid_wins=[
                    {
                        "date": (today - timedelta(days=12)).isoformat(),
                        "project": "某政务云数据容灾改造",
                        "brand_hint": "华为 OceanStor",
                        "amount": 1280000,
                    }
                ],
                risk_events=[
                    RawRiskEvent(
                        external_event_id="QCC-BJHX-001",
                        category="法人高管变更",
                        severity="low",
                        event_date=today - timedelta(days=19),
                        title="监事及部分高级管理人员备案变更",
                        detail="常规高管调整，无负面司法与失信记录。",
                    )
                ],
            ),
        }

        if company_name in profiles:
            return profiles[company_name]

        return RawResellerProfile(
            canonical_name=company_name,
            credit_code="91310000MA1FL0000X",
            legal_person="渠道负责人",
            reg_status="存续",
            reg_capital="1000万元人民币",
            crm_reported_count=12,
            crm_won_count=4,
            recent_bid_wins=[],
            risk_events=[],
        )


class QccOpenApiProvider(QccProvider):
    """Official Qichacha OpenAPI adapter (ECIInfoOverview / Enterprise Risk Scan)."""

    provider_name = "qcc_openapi"

    def __init__(self, base_url: str, app_key: str, secret_key: str):
        self.base_url = base_url.rstrip("/")
        self.app_key = app_key
        self.secret_key = secret_key

    def _auth_headers(self) -> dict[str, str]:
        ts = str(int(time.time()))
        raw = f"{self.app_key}{ts}{self.secret_key}".encode("utf-8")
        token = hashlib.md5(raw).hexdigest().upper()
        return {"Token": token, "Timespan": ts}

    def fetch_reseller_risk(self, company_name: str) -> RawResellerProfile:
        url = f"{self.base_url}/ECIInfoOverview/GetInfo"
        with httpx.Client(timeout=15.0) as client:
            resp = client.get(
                url,
                params={"key": self.app_key, "searchKey": company_name},
                headers=self._auth_headers(),
            )
            resp.raise_for_status()
            body = resp.json()

        result = body.get("Result", {}) or {}
        events: list[RawRiskEvent] = []
        today = date.today()

        for idx, item in enumerate(result.get("ExceptionCheck", []) or []):
            events.append(
                RawRiskEvent(
                    external_event_id=str(item.get("Id") or f"qcc-exc-{idx}-{item.get('AddDate', '')}"),
                    category="经营异常",
                    severity="medium",
                    event_date=date.fromisoformat(item["AddDate"][:10]) if item.get("AddDate") else today,
                    title=item.get("AddReason", "经营异常名录"),
                    detail=item.get("DecisionOffice", ""),
                )
            )
        for idx, item in enumerate(result.get("ShiXinItems", []) or []):
            events.append(
                RawRiskEvent(
                    external_event_id=str(item.get("Id") or f"qcc-sx-{idx}-{item.get('Liandate', '')}"),
                    category="失信被执行",
                    severity="high",
                    event_date=date.fromisoformat(item["Liandate"][:10]) if item.get("Liandate") else today,
                    title=f"失信被执行人 {item.get('Anno', '')}".strip(),
                    detail=item.get("Yiwu", ""),
                )
            )
        for idx, item in enumerate(result.get("ZhiXingItems", []) or []):
            events.append(
                RawRiskEvent(
                    external_event_id=str(item.get("Id") or f"qcc-jud-{idx}-{item.get('CaseCreateTime', '')}"),
                    category="司法涉诉",
                    severity="medium",
                    event_date=date.fromisoformat(item["CaseCreateTime"][:10]) if item.get("CaseCreateTime") else today,
                    title=item.get("Title", "司法涉诉/被执行记录"),
                    detail=item.get("Detail", ""),
                )
            )
        for idx, item in enumerate(result.get("TaxOweItems", []) or []):
            events.append(
                RawRiskEvent(
                    external_event_id=str(item.get("Id") or f"qcc-tax-{idx}-{item.get('PublishDate', '')}"),
                    category="欠税公告",
                    severity="high",
                    event_date=date.fromisoformat(item["PublishDate"][:10]) if item.get("PublishDate") else today,
                    title=item.get("Title", "税务欠税公告"),
                    detail=item.get("Detail", ""),
                )
            )
        for idx, item in enumerate(result.get("ChangeRecords", []) or []):
            proj_name = item.get("ProjectName", "工商变更")
            sev = "medium" if any(k in proj_name for k in ("法定代表人", "法人", "执行董事", "实控人")) else "low"
            events.append(
                RawRiskEvent(
                    external_event_id=str(item.get("Id") or f"qcc-chg-{idx}-{item.get('ChangeDate', '')}"),
                    category="法人高管变更",
                    severity=sev,
                    event_date=date.fromisoformat(item["ChangeDate"][:10]) if item.get("ChangeDate") else today,
                    title=proj_name,
                    detail=item.get("AfterContent", ""),
                )
            )

        return RawResellerProfile(
            canonical_name=result.get("Name", company_name),
            credit_code=result.get("CreditCode", ""),
            legal_person=result.get("OperName", ""),
            reg_status=result.get("Status", "存续"),
            reg_capital=result.get("RegistCapi", ""),
            crm_reported_count=int(result.get("CrmReportedCount", 0) or 0),
            crm_won_count=int(result.get("CrmWonCount", 0) or 0),
            recent_bid_wins=list(result.get("BidWins", []) or []),
            risk_events=events,
        )


def get_qcc_provider() -> QccProvider:
    settings = get_settings()
    if settings.qcc_provider == "qcc_openapi" and settings.qcc_app_key and settings.qcc_secret_key:
        return QccOpenApiProvider(settings.qcc_api_base_url, settings.qcc_app_key, settings.qcc_secret_key)
    return MockQccProvider()
