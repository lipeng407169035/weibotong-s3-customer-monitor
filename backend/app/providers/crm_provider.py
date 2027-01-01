"""Pluggable CRM data providers (Mock for zero-cost testing + HTTP adapter for self-built intranet CRM)."""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Optional

import httpx

from app.core.config import get_settings


@dataclass
class CRMFollowupItem:
    crm_followup_id: str
    author_name: str
    recorded_at: datetime
    content: str
    is_system_event: bool = False


@dataclass
class CRMProjectItem:
    crm_project_id: str
    project_name: str
    stage: str  # S3 / S2
    customer_name: str
    reseller_name: Optional[str]
    product_model: str
    estimated_amount: float
    industry: str  # 教育 / 政府 / 医疗 / 企业
    province: str
    city: str
    owner_crm_id: str
    owner_name: str
    owner_email: str
    owner_wecom_id: str
    department_code: str
    entered_stage_at: Optional[date]
    expected_close_date: Optional[date]
    last_followup_at: Optional[datetime]
    followups: list[CRMFollowupItem] = field(default_factory=list)


class CRMProvider(ABC):
    @abstractmethod
    def fetch_opportunities(
        self, include_s2_min_amount: Optional[float] = None
    ) -> list[CRMProjectItem]:
        """Fetch S3 (and optionally high-value S2) opportunities from CRM."""


class MockCRMProvider(CRMProvider):
    """Realistic anonymized QNAP China mainland S3/S2 opportunities grounded in 9-round backtest."""

    def fetch_opportunities(
        self, include_s2_min_amount: Optional[float] = None
    ) -> list[CRMProjectItem]:
        now = datetime.utcnow()
        today = now.date()

        items = [
            CRMProjectItem(
                crm_project_id="CRM-2026-S3-001",
                project_name="华东某重点高校超算与科研影像共享存储项目",
                stage="S3",
                customer_name="华东示范大学",
                reseller_name="上海恒通信息系统集成有限公司",
                product_model="TVS-h1288X-W1250-16G-CN",
                estimated_amount=185000.0,
                industry="教育",
                province="上海",
                city="上海市",
                owner_crm_id="SALES_EAST_01",
                owner_name="林明",
                owner_email="linming@weibotong.cn",
                owner_wecom_id="linming_wx",
                department_code="EAST",
                entered_stage_at=today - timedelta(days=26),
                expected_close_date=today + timedelta(days=18),
                last_followup_at=now - timedelta(days=12),
                followups=[
                    CRMFollowupItem(
                        crm_followup_id="FU-001-3",
                        author_name="林明",
                        recorded_at=now - timedelta(days=12),
                        content="课题组老师认可 ZFS 快照与万兆并发方案，反馈目前在等设备处走采购审批，尚未听说挂网计划。",
                    ),
                    CRMFollowupItem(
                        crm_followup_id="FU-001-2",
                        author_name="林明",
                        recorded_at=now - timedelta(days=20),
                        content="配合 FAE 完成 12 盘位实测，硬盘近期涨价约 90%，客户要求重新核算含 16TB 酷狼 Pro 整机预算。",
                    ),
                    CRMFollowupItem(
                        crm_followup_id="FU-001-1",
                        author_name="林明",
                        recorded_at=now - timedelta(days=26),
                        content="商机推进至 S3 项目孵化，群晖因 M.2 锁盘政策被课题组排除。",
                    ),
                ],
            ),
            CRMProjectItem(
                crm_project_id="CRM-2026-S3-002",
                project_name="某市第四人民医院医学影像冷归档备份一体机项目",
                stage="S3",
                customer_name="苏南市第四人民医院",
                reseller_name="江苏智联医疗科技股份有限公司",
                product_model="TS-h3087XU-RP-E2378-32G-CN",
                estimated_amount=460000.0,
                industry="医疗",
                province="江苏",
                city="苏州市",
                owner_crm_id="SALES_EAST_01",
                owner_name="林明",
                owner_email="linming@weibotong.cn",
                owner_wecom_id="linming_wx",
                department_code="EAST",
                entered_stage_at=today - timedelta(days=19),
                expected_close_date=today + timedelta(days=10),
                last_followup_at=now - timedelta(days=3),
                followups=[
                    CRMFollowupItem(
                        crm_followup_id="FU-002-2",
                        author_name="林明",
                        recorded_at=now - timedelta(days=3),
                        content="信息科已定稿双机热备参数，预计本周挂公开招标，代理商正在整理投标资质文件。",
                    ),
                    CRMFollowupItem(
                        crm_followup_id="FU-002-1",
                        author_name="林明",
                        recorded_at=now - timedelta(days=15),
                        content="与医院信息科及代理商现场交流 PACS 影像分级存储需求，客户关注防勒索不可变快照。",
                    ),
                ],
            ),
            CRMProjectItem(
                crm_project_id="CRM-2026-S3-003",
                project_name="某省应急管理厅政务档案容灾存储扩容项目",
                stage="S3",
                customer_name="华北省应急管理信息中心",
                reseller_name="北京华信数码科技有限公司",
                product_model="ES2486dc-2142IT-128G-CN",
                estimated_amount=720000.0,
                industry="政府",
                province="北京",
                city="北京市",
                owner_crm_id="SALES_NORTH_01",
                owner_name="周锐",
                owner_email="zhourui@weibotong.cn",
                owner_wecom_id="zhourui_wx",
                department_code="NORTH",
                entered_stage_at=today - timedelta(days=34),
                expected_close_date=today + timedelta(days=25),
                last_followup_at=now - timedelta(days=8),
                followups=[
                    CRMFollowupItem(
                        crm_followup_id="FU-003-2",
                        author_name="周锐",
                        recorded_at=now - timedelta(days=8),
                        content="双控方案技术交流顺利，客户内部正在讨论是否纳入年度信创国产化替代清单，待进一步确认。",
                    ),
                    CRMFollowupItem(
                        crm_followup_id="FU-003-1",
                        author_name="周锐",
                        recorded_at=now - timedelta(days=28),
                        content="提交 ES2486dc 双控配置清单与预算书，总包商反馈竞争对手华为存储也在接触。",
                    ),
                ],
            ),
            CRMProjectItem(
                crm_project_id="CRM-2026-S3-004",
                project_name="某职业技术学院信创与网安实训室机架存储项目",
                stage="S3",
                customer_name="济南科技职业学院",
                reseller_name="山东瑞达教育装备有限公司",
                product_model="TS-1273AU-RP-8G-CN",
                estimated_amount=148000.0,
                industry="教育",
                province="山东",
                city="济南市",
                owner_crm_id="SALES_NORTH_01",
                owner_name="周锐",
                owner_email="zhourui@weibotong.cn",
                owner_wecom_id="zhourui_wx",
                department_code="NORTH",
                entered_stage_at=today - timedelta(days=41),
                expected_close_date=None,  # Reflects realistic low expected_close_date fill rate
                last_followup_at=now - timedelta(days=21),
                followups=[
                    CRMFollowupItem(
                        crm_followup_id="FU-004-2",
                        author_name="周锐",
                        recorded_at=now - timedelta(days=21),
                        content="实训室方案基本认可，代理商称在等财政拨款下达后再走校内采购流程。",
                    ),
                    CRMFollowupItem(
                        crm_followup_id="FU-004-1",
                        author_name="周锐",
                        recorded_at=now - timedelta(days=39),
                        content="提交 4 台 TS-1273AU-RP 机架方案报价。",
                    ),
                ],
            ),
            CRMProjectItem(
                crm_project_id="CRM-2026-S3-005",
                project_name="济南科技职业学院二期教学资料备份节点（多渠道撞单测试）",
                stage="S3",
                customer_name="济南科技职业学院",
                reseller_name="青岛海润系统工程有限公司",
                product_model="TS-1273AU-RP-8G-CN",
                estimated_amount=132000.0,
                industry="教育",
                province="山东",
                city="济南市",
                owner_crm_id="SALES_EAST_02",
                owner_name="陈雪",
                owner_email="chenxue@weibotong.cn",
                owner_wecom_id="chenxue_wx",
                department_code="EAST",
                entered_stage_at=today - timedelta(days=29),
                expected_close_date=None,
                last_followup_at=now - timedelta(days=9),
                followups=[
                    CRMFollowupItem(
                        crm_followup_id="FU-005-1",
                        author_name="陈雪",
                        recorded_at=now - timedelta(days=9),
                        content="渠道青岛海润主动报备该校机架 NAS 采购，型号 TS-1273AU-RP，申请项目授权函。",
                    ),
                ],
            ),
            CRMProjectItem(
                crm_project_id="CRM-2026-S3-006",
                project_name="华南某广电传媒 4K 媒资高速剪辑共享存储项目",
                stage="S3",
                customer_name="岭南广播影视传媒集团",
                reseller_name="广州宏业音视频科技有限公司",
                product_model="TVS-AIh1688ATX-32G-CN",
                estimated_amount=295000.0,
                industry="企业",
                province="广东",
                city="广州市",
                owner_crm_id="SALES_SOUTH_01",
                owner_name="何志远",
                owner_email="hezhiyuan@weibotong.cn",
                owner_wecom_id="hezhiyuan_wx",
                department_code="SOUTH",
                entered_stage_at=today - timedelta(days=38),
                expected_close_date=today - timedelta(days=5),
                last_followup_at=now - timedelta(days=31),
                followups=[
                    CRMFollowupItem(
                        crm_followup_id="FU-006-1",
                        author_name="何志远",
                        recorded_at=now - timedelta(days=31),
                        content="客户认可 25GbE 剪辑性能，中间商反馈资金周转略紧，正在谈 60 天账期。",
                    ),
                ],
            ),
            CRMProjectItem(
                crm_project_id="CRM-2026-S3-007",
                project_name="某双一流高校脉冲实验数据归档 NAS 项目",
                stage="S3",
                customer_name="江城理工大学",
                reseller_name="武汉科创仪器设备有限公司",
                product_model="TS-1655-8G-CN",
                estimated_amount=96000.0,
                industry="教育",
                province="湖北",
                city="武汉市",
                owner_crm_id="SALES_SOUTH_01",
                owner_name="何志远",
                owner_email="hezhiyuan@weibotong.cn",
                owner_wecom_id="hezhiyuan_wx",
                department_code="SOUTH",
                entered_stage_at=today - timedelta(days=45),
                expected_close_date=None,
                last_followup_at=now - timedelta(days=34),
                followups=[
                    CRMFollowupItem(
                        crm_followup_id="FU-007-1",
                        author_name="何志远",
                        recorded_at=now - timedelta(days=34),
                        content="实验室老师确认 TS-1655 配置，准备走设备处合同，预计近期提货。",
                    ),
                ],
            ),
            CRMProjectItem(
                crm_project_id="CRM-2026-S3-008",
                project_name="某市级档案馆历史数字化备份存储项目",
                stage="S3",
                customer_name="蓉城城市建设档案馆",
                reseller_name="成都天府数智科技有限公司",
                product_model="TS-h1277AXU-RP-R5-16G-CN",
                estimated_amount=210000.0,
                industry="政府",
                province="四川",
                city="成都市",
                owner_crm_id="SALES_SOUTH_01",
                owner_name="何志远",
                owner_email="hezhiyuan@weibotong.cn",
                owner_wecom_id="hezhiyuan_wx",
                department_code="SOUTH",
                entered_stage_at=today - timedelta(days=15),
                expected_close_date=today + timedelta(days=20),
                last_followup_at=now - timedelta(days=4),
                followups=[
                    CRMFollowupItem(
                        crm_followup_id="FU-008-2",
                        author_name="何志远",
                        recorded_at=now - timedelta(days=4),
                        content="首次挂网因有效投标人不足流标，客户计划本月重启竞争性磋商，已提醒代理准备备选资质。",
                    ),
                ],
            ),
            CRMProjectItem(
                crm_project_id="CRM-2026-S3-009",
                project_name="某重点中学智慧校园监控与录播存储项目",
                stage="S3",
                customer_name="杭城第一实验中学",
                reseller_name="浙江博远数通科技有限公司",
                product_model="TS-h1887XU-RP-E2336-16G-CN",
                estimated_amount=168000.0,
                industry="教育",
                province="浙江",
                city="杭州市",
                owner_crm_id="SALES_EAST_02",
                owner_name="陈雪",
                owner_email="chenxue@weibotong.cn",
                owner_wecom_id="chenxue_wx",
                department_code="EAST",
                entered_stage_at=today - timedelta(days=22),
                expected_close_date=today + timedelta(days=12),
                last_followup_at=now - timedelta(days=15),
                followups=[
                    CRMFollowupItem(
                        crm_followup_id="FU-009-1",
                        author_name="陈雪",
                        recorded_at=now - timedelta(days=15),
                        content="已完成校方方案汇报，竞争对手群晖与绿联均在低价切入，客户偏重稳定性和 5 年维保。",
                    ),
                ],
            ),
            # High-value S2 projects (included dynamically when include_s2_min_amount is enabled)
            CRMProjectItem(
                crm_project_id="CRM-2026-S2-101",
                project_name="某医学院附属医院生物样本库科研存储立项",
                stage="S2",
                customer_name="滨海医学院附属第一医院",
                reseller_name="江苏智联医疗科技股份有限公司",
                product_model="TS-h2490FU-7232P-64G-CN",
                estimated_amount=380000.0,
                industry="医疗",
                province="浙江",
                city="宁波市",
                owner_crm_id="SALES_EAST_02",
                owner_name="陈雪",
                owner_email="chenxue@weibotong.cn",
                owner_wecom_id="chenxue_wx",
                department_code="EAST",
                entered_stage_at=today - timedelta(days=18),
                expected_close_date=None,
                last_followup_at=now - timedelta(days=6),
                followups=[
                    CRMFollowupItem(
                        crm_followup_id="FU-101-1",
                        author_name="陈雪",
                        recorded_at=now - timedelta(days=6),
                        content="全闪 NVMe 方案已进入科教处立项评审，预计下月发布采购意向。",
                    ),
                ],
            ),
            CRMProjectItem(
                crm_project_id="CRM-2026-S2-102",
                project_name="某县级融媒体中心轻量素材备份立项",
                stage="S2",
                customer_name="安庆某县融媒体中心",
                reseller_name="上海恒通信息系统集成有限公司",
                product_model="TS-873A-8G-CN",
                estimated_amount=32000.0,  # Below 50k threshold
                industry="政府",
                province="安徽",
                city="安庆市",
                owner_crm_id="SALES_EAST_01",
                owner_name="林明",
                owner_email="linming@weibotong.cn",
                owner_wecom_id="linming_wx",
                department_code="EAST",
                entered_stage_at=today - timedelta(days=25),
                expected_close_date=None,
                last_followup_at=now - timedelta(days=18),
                followups=[],
            ),
        ]

        result: list[CRMProjectItem] = []
        for item in items:
            if item.stage == "S3":
                result.append(item)
            elif (
                item.stage == "S2"
                and include_s2_min_amount is not None
                and include_s2_min_amount > 0
                and item.estimated_amount >= include_s2_min_amount
            ):
                result.append(item)
        return result


class HttpCRMProvider(CRMProvider):
    """Production adapter for Weibotong self-built intranet CRM API (read-only)."""

    def __init__(self, base_url: str, token: str):
        self.base_url = base_url.rstrip("/")
        self.token = token

    def fetch_opportunities(
        self, include_s2_min_amount: Optional[float] = None
    ) -> list[CRMProjectItem]:
        stages = ["S3"]
        params: dict[str, str | float] = {"stage": "S3"}
        if include_s2_min_amount and include_s2_min_amount > 0:
            stages.append("S2")
            params["stage"] = ",".join(stages)
            params["s2_min_amount"] = include_s2_min_amount

        headers = {"Authorization": f"Bearer {self.token}", "Accept": "application/json"}
        with httpx.Client(timeout=20.0) as client:
            resp = client.get(f"{self.base_url}/api/v1/opportunities", params=params, headers=headers)
            resp.raise_for_status()
            payload = resp.json()

        raw_list = payload.get("data", payload if isinstance(payload, list) else [])
        items: list[CRMProjectItem] = []
        for row in raw_list:
            followups = [
                CRMFollowupItem(
                    crm_followup_id=str(f.get("id", f"{row['project_id']}-{idx}")),
                    author_name=f.get("author_name", "未知"),
                    recorded_at=datetime.fromisoformat(f["recorded_at"]),
                    content=f.get("content", ""),
                    is_system_event=bool(f.get("is_system_event", False)),
                )
                for idx, f in enumerate(row.get("followups", []))
            ]
            items.append(
                CRMProjectItem(
                    crm_project_id=str(row["project_id"]),
                    project_name=row["project_name"],
                    stage=row.get("stage", "S3"),
                    customer_name=row["customer_name"],
                    reseller_name=row.get("reseller_name"),
                    product_model=row.get("product_model", ""),
                    estimated_amount=float(row.get("estimated_amount", 0)),
                    industry=row.get("industry", "企业"),
                    province=row.get("province", ""),
                    city=row.get("city", ""),
                    owner_crm_id=str(row["owner_id"]),
                    owner_name=row.get("owner_name", ""),
                    owner_email=row.get("owner_email", ""),
                    owner_wecom_id=row.get("owner_wecom_id", ""),
                    department_code=row.get("department_code", "EAST"),
                    entered_stage_at=(
                        date.fromisoformat(row["entered_stage_at"]) if row.get("entered_stage_at") else None
                    ),
                    expected_close_date=(
                        date.fromisoformat(row["expected_close_date"]) if row.get("expected_close_date") else None
                    ),
                    last_followup_at=(
                        datetime.fromisoformat(row["last_followup_at"]) if row.get("last_followup_at") else None
                    ),
                    followups=followups,
                )
            )
        return items


def get_crm_provider() -> CRMProvider:
    settings = get_settings()
    if settings.crm_provider == "real" and settings.crm_api_base_url:
        return HttpCRMProvider(settings.crm_api_base_url, settings.crm_api_token)
    return MockCRMProvider()
