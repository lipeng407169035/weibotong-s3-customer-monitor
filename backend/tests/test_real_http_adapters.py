"""Integration tests validating REAL HTTP adapters (CRM, Jianyu, Qianlima, QCC MD5, EIP)
against the local mock external API gateway and customizable samples/*.json fixtures.
"""
import json
from pathlib import Path
import sys
import threading
import time

import httpx
import pytest
import uvicorn

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "backend"))
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

from app.providers.crm_provider import HttpCRMProvider  # noqa: E402
from app.providers.eip_provider import HttpEIPProvider  # noqa: E402
from app.providers.qcc_provider import QccOpenApiProvider  # noqa: E402
from app.providers.tender_provider import CommercialHttpTenderProvider  # noqa: E402
from mock_external_gateway import gateway  # noqa: E402


TEST_PORT = 18099
BASE_URL = f"http://127.0.0.1:{TEST_PORT}"


@pytest.fixture(scope="module")
def test_keys() -> dict:
    with (PROJECT_ROOT / "samples" / "test_keys.json").open("r", encoding="utf-8") as fh:
        return json.load(fh)


@pytest.fixture(scope="module", autouse=True)
def run_gateway_server():
    config = uvicorn.Config(gateway, host="127.0.0.1", port=TEST_PORT, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    for _ in range(30):
        try:
            r = httpx.get(f"{BASE_URL}/health", timeout=1.0)
            if r.status_code == 200:
                break
        except Exception:
            time.sleep(0.1)
    yield
    server.should_exit = True
    thread.join(timeout=3)


def test_http_crm_provider_real_auth_and_s2_filter(test_keys):
    # Invalid token must be rejected with 401
    bad_crm = HttpCRMProvider(BASE_URL, "WRONG_TOKEN")
    with pytest.raises(httpx.HTTPStatusError) as exc:
        bad_crm.fetch_opportunities()
    assert exc.value.response.status_code == 401

    # Valid test token returns 9 S3 projects, or 10 when S2 >= 50k enabled
    crm = HttpCRMProvider(BASE_URL, test_keys["crm"]["bearer_token"])
    s3_only = crm.fetch_opportunities(include_s2_min_amount=None)
    assert len(s3_only) == 9
    assert all(p.stage == "S3" for p in s3_only)
    assert len(s3_only[0].followups) == 3

    with_s2 = crm.fetch_opportunities(include_s2_min_amount=50000)
    assert len(with_s2) == 10
    assert any(p.crm_project_id == "CRM-2026-S2-101" for p in with_s2)


def test_commercial_tender_providers_jianyu_and_qianlima(test_keys):
    # Jianyu schema
    jy = CommercialHttpTenderProvider(
        provider_name="jianyu",
        base_url=f"{BASE_URL}/jianyu",
        api_key=test_keys["tender_jianyu"]["api_key"],
    )
    jy_rows = jy.query_by_entities(["华东示范大学", "华北省应急管理信息中心"])
    assert len(jy_rows) >= 3
    assert any(r.notice_type == "采购意向公开" for r in jy_rows)
    assert any(r.notice_type == "更正延期" for r in jy_rows)

    # Qianlima different schema (records[] with infoType/projectName/buyer/budgetYuan)
    qlm = CommercialHttpTenderProvider(
        provider_name="qianlima",
        base_url=f"{BASE_URL}/qianlima",
        api_key=test_keys["tender_qianlima"]["api_key"],
    )
    qlm_rows = qlm.query_by_entities(["华东示范大学", "华北省应急管理信息中心"])
    assert len(qlm_rows) == 2
    assert {r.notice_type for r in qlm_rows} == {"采购意向公开", "更正延期"}
    assert all(r.budget_amount and r.budget_amount > 0 for r in qlm_rows)

    # Invalid API key rejected with 403
    bad_jy = CommercialHttpTenderProvider("jianyu", f"{BASE_URL}/jianyu", "BAD_KEY")
    with pytest.raises(httpx.HTTPStatusError) as exc:
        bad_jy.query_by_entities(["华东示范大学"])
    assert exc.value.response.status_code == 403


def test_qcc_openapi_md5_signing_and_five_risk_categories(test_keys):
    # Wrong secret produces invalid MD5 Token -> rejected with 403
    bad_qcc = QccOpenApiProvider(BASE_URL, test_keys["qichacha"]["app_key"], "WRONG_SECRET")
    with pytest.raises(httpx.HTTPStatusError) as exc:
        bad_qcc.fetch_reseller_risk("广州宏业音视频科技有限公司")
    assert exc.value.response.status_code == 403

    # Valid MD5 signature parses 失信被执行 + 欠税公告 + 法人高管变更 + BidWins
    qcc = QccOpenApiProvider(
        BASE_URL,
        test_keys["qichacha"]["app_key"],
        test_keys["qichacha"]["secret_key"],
    )
    prof_red = qcc.fetch_reseller_risk("广州宏业音视频科技有限公司")
    cats_red = {e.category for e in prof_red.risk_events}
    assert {"失信被执行", "欠税公告", "法人高管变更"}.issubset(cats_red)
    assert len(prof_red.recent_bid_wins) == 1
    assert prof_red.crm_reported_count == 94 and prof_red.crm_won_count == 2

    # Yellow reseller parses 司法涉诉 + 经营异常
    prof_yellow = qcc.fetch_reseller_risk("山东瑞达教育装备有限公司")
    cats_yellow = {e.category for e in prof_yellow.risk_events}
    assert {"司法涉诉", "经营异常"}.issubset(cats_yellow)


def test_http_eip_provider_suspected_shipment(test_keys):
    eip = HttpEIPProvider(BASE_URL, test_keys["eip"]["bearer_token"])
    hit = eip.check_suspected_shipment(
        customer_name="江城理工大学",
        reseller_name="武汉科创仪器设备有限公司",
        product_model="TS-1655-8G-CN",
        since_date=None,
    )
    assert hit.matched is True
    assert hit.order_no == "SO-QSH-20261220-0842"
    assert hit.tax_included_amount == 111800.0
