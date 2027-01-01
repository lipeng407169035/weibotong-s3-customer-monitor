"""Pluggable commercial bidding/tender aggregation providers (zero scraping of ccgp.gov.cn)."""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Optional

import httpx

from app.core.config import get_settings


@dataclass
class RawTenderNotice:
    source_provider: str
    external_notice_id: str
    notice_type: str  # 采购意向公开 / 招标公告 / 更正延期 / 中标结果 / 废标公告
    title: str
    purchaser_name: str
    winner_name: Optional[str]
    province: str
    budget_amount: Optional[float]
    publish_date: date
    deadline_date: Optional[date]
    source_url: str
    content_snippet: str


class TenderProvider(ABC):
    provider_name: str = "base"

    @abstractmethod
    def query_by_entities(
        self, entity_names: list[str], since_days: int = 30
    ) -> list[RawTenderNotice]:
        """Query public tender notices matching given normalized purchaser/reseller names."""


class MockTenderProvider(TenderProvider):
    """Realistic China mainland Gov/Edu/Hospital bidding notices covering all 5 lifecycle stages."""

    provider_name = "mock_tender"

    def query_by_entities(
        self, entity_names: list[str], since_days: int = 30
    ) -> list[RawTenderNotice]:
        today = date.today()
        catalog = [
            RawTenderNotice(
                source_provider="mock_jianyu",
                external_notice_id="TN-2026-INTENT-001",
                notice_type="采购意向公开",
                title="华东示范大学 2027 年一季度科研数据共享 NAS 存储系统采购意向公告",
                purchaser_name="华东示范大学",
                winner_name=None,
                province="上海",
                budget_amount=220000.0,
                publish_date=today - timedelta(days=2),
                deadline_date=today + timedelta(days=35),
                source_url="https://cgyx.ccgp.gov.cn/demo/intent-001",
                content_snippet="拟采购 12 盘位万兆网络附属存储（NAS）及配套 16TB 企业级硬盘，支持 ZFS 文件系统与科研影像高速共享，预计采购时间次月。",
            ),
            RawTenderNotice(
                source_provider="mock_jianyu",
                external_notice_id="TN-2026-BID-002",
                notice_type="招标公告",
                title="苏南市第四人民医院医学影像冷归档备份一体机公开招标公告",
                purchaser_name="苏南市第四人民医院",
                winner_name=None,
                province="江苏",
                budget_amount=480000.0,
                publish_date=today - timedelta(days=4),
                deadline_date=today + timedelta(days=3),  # 3-day urgent deadline!
                source_url="https://www.ccgp-jiangsu.gov.cn/demo/bid-002",
                content_snippet="采购双机热备网络存储与备份一体机，用于医院 PACS 影像归档，要求防勒索不可变快照，欢迎 QNAP/威联通或同等企业级品牌参与。",
            ),
            RawTenderNotice(
                source_provider="mock_qianlima",
                external_notice_id="TN-2026-XC-003",
                notice_type="更正延期",
                title="华北省应急管理信息中心政务档案容灾存储扩容项目更正公告",
                purchaser_name="华北省应急管理信息中心",
                winner_name=None,
                province="北京",
                budget_amount=750000.0,
                publish_date=today - timedelta(days=1),
                deadline_date=today + timedelta(days=6),
                source_url="https://www.ccgp.gov.cn/demo/corr-003",
                content_snippet="更正说明：依据国办发〔2025〕34号要求，本项目核心存储节点须满足强信创国产化替代标准，处理器限定鲲鹏或海光，操作系统须适配麒麟/统信及国密算法，报价评审享 20% 价格扣除。",
            ),
            RawTenderNotice(
                source_provider="mock_jianyu",
                external_notice_id="TN-2026-AWARD-004",
                notice_type="中标结果",
                title="杭城第一实验中学智慧校园录播与监控存储采购成交结果公告",
                purchaser_name="杭城第一实验中学",
                winner_name="杭州锐科网络工程有限公司",
                province="浙江",
                budget_amount=162000.0,
                publish_date=today - timedelta(days=1),
                deadline_date=None,
                source_url="https://zfcg.czt.zj.gov.cn/demo/award-004",
                content_snippet="成交供应商：杭州锐科网络工程有限公司；成交品牌型号：群晖 Synology RackStation 机架式 NAS 存储 2 台及硬盘配套，成交金额 16.2 万元。",
            ),
            RawTenderNotice(
                source_provider="mock_aliyun",
                external_notice_id="TN-2026-FAIL-005",
                notice_type="废标公告",
                title="蓉城城市建设档案馆数字化档案备份存储采购流标（废标）公告",
                purchaser_name="蓉城城市建设档案馆",
                winner_name=None,
                province="四川",
                budget_amount=215000.0,
                publish_date=today - timedelta(days=5),
                deadline_date=None,
                source_url="https://www.ccgp-sichuan.gov.cn/demo/fail-005",
                content_snippet="因实质性响应招标文件的供应商不足三家，本次网络存储磁盘阵列采购予以废标，后续将择期重新发布竞争性磋商公告。",
            ),
            RawTenderNotice(
                source_provider="mock_jianyu",
                external_notice_id="TN-2026-INTENT-006",
                notice_type="采购意向公开",
                title="滨海医学院附属第一医院生物样本库全闪存科研存储采购意向",
                purchaser_name="滨海医学院附属第一医院",
                winner_name=None,
                province="浙江",
                budget_amount=400000.0,
                publish_date=today - timedelta(days=3),
                deadline_date=today + timedelta(days=45),
                source_url="https://cgyx.ccgp.gov.cn/demo/intent-006",
                content_snippet="计划采购全闪 NVMe 网络附属存储及万兆交换机，用于基因组影像数据高频读写与备份。",
            ),
            RawTenderNotice(
                source_provider="mock_qcc_tender",
                external_notice_id="TN-2026-NOISE-007",
                notice_type="招标公告",
                title="华东示范大学 2027 年度教务软件系统年维保与物业保洁服务采购",
                purchaser_name="华东示范大学",
                winner_name=None,
                province="上海",
                budget_amount=95000.0,
                publish_date=today - timedelta(days=2),
                deadline_date=today + timedelta(days=14),
                source_url="https://cgyx.ccgp.gov.cn/demo/noise-007",
                content_snippet="采购教务软件纯软件年维保及教学楼物业服务，不含硬件设备采购。",
            ),
            RawTenderNotice(
                source_provider="mock_jianyu",
                external_notice_id="TN-2026-BID-008",
                notice_type="招标公告",
                title="济南科技职业学院实训室机架式存储服务器询价采购公告",
                purchaser_name="济南科技职业学院",
                winner_name=None,
                province="山东",
                budget_amount=150000.0,
                publish_date=today - timedelta(days=2),
                deadline_date=today + timedelta(days=5),
                source_url="https://www.ccgp-shandong.gov.cn/demo/bid-008",
                content_snippet="询价采购 4 台 12 盘位机架式 NAS 存储服务器（参考型号 TS-1273AU-RP 或同等配置），用于学生实训室数据集中存储。",
            ),
        ]

        if not entity_names:
            return catalog

        matched: list[RawTenderNotice] = []
        for notice in catalog:
            for name in entity_names:
                if name and (name in notice.purchaser_name or notice.purchaser_name in name):
                    matched.append(notice)
                    break
        return matched


class CommercialHttpTenderProvider(TenderProvider):
    """Pluggable HTTP adapter supporting Aliyun Market / Jianyu / Qianlima / QCC Tender APIs.

    Follows compliance rule: queries public tender APIs by individual entity/keyword without
    bulk-uploading internal CRM lists or scraping ccgp.gov.cn.
    """

    def __init__(self, provider_name: str, base_url: str, api_key: str):
        self.provider_name = provider_name
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key

    @staticmethod
    def _normalize_notice_type(raw_type: str) -> str:
        t = (raw_type or "").strip()
        if "意向" in t:
            return "采购意向公开"
        if "更正" in t or "变更" in t or "延期" in t:
            return "更正延期"
        if "中标" in t or "成交" in t:
            return "中标结果"
        if "废标" in t or "流标" in t or "终止" in t:
            return "废标公告"
        return "招标公告"

    def query_by_entities(
        self, entity_names: list[str], since_days: int = 30
    ) -> list[RawTenderNotice]:
        results: list[RawTenderNotice] = []
        seen_ids: set[str] = set()
        since_date = (date.today() - timedelta(days=since_days)).isoformat()
        headers = {"Authorization": f"APPCODE {self.api_key}", "X-API-Key": self.api_key}

        with httpx.Client(timeout=15.0) as client:
            for entity in entity_names:
                resp = client.get(
                    f"{self.base_url}/tenders/search",
                    params={"purchaser": entity, "since": since_date},
                    headers=headers,
                )
                resp.raise_for_status()
                body = resp.json()
                # Supports Jianyu/Aliyun ("data") and Qianlima ("records") response shapes
                rows = body.get("data") if "data" in body else body.get("records", [])
                for row in rows or []:
                    ext_id = str(row.get("notice_id") or row.get("id") or "")
                    if not ext_id or ext_id in seen_ids:
                        continue
                    seen_ids.add(ext_id)
                    pub_raw = str(row.get("publish_date") or row.get("pubTime") or date.today().isoformat())[:10]
                    dl_raw = row.get("deadline_date") or row.get("endTime")
                    budget_val = row.get("budget_amount") if row.get("budget_amount") is not None else row.get("budgetYuan")
                    results.append(
                        RawTenderNotice(
                            source_provider=self.provider_name,
                            external_notice_id=ext_id,
                            notice_type=self._normalize_notice_type(
                                row.get("notice_type") or row.get("infoType") or "招标公告"
                            ),
                            title=row.get("title") or row.get("projectName") or "",
                            purchaser_name=row.get("purchaser_name") or row.get("buyer") or entity,
                            winner_name=(row.get("winner_name") or row.get("winCompany") or None) or None,
                            province=row.get("province") or row.get("areaName") or "",
                            budget_amount=float(budget_val) if budget_val not in (None, "") else None,
                            publish_date=date.fromisoformat(pub_raw),
                            deadline_date=date.fromisoformat(str(dl_raw)[:10]) if dl_raw else None,
                            source_url=row.get("source_url") or row.get("detailUrl") or "",
                            content_snippet=row.get("content") or row.get("summary") or "",
                        )
                    )
        return results


def get_tender_provider() -> TenderProvider:
    settings = get_settings()
    if settings.tender_provider != "mock" and settings.tender_api_base_url and settings.tender_api_key:
        return CommercialHttpTenderProvider(
            provider_name=settings.tender_provider,
            base_url=settings.tender_api_base_url,
            api_key=settings.tender_api_key,
        )
    return MockTenderProvider()
