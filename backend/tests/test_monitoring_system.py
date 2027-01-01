"""Automated test suite verifying RBAC isolation, scoring/Xinchuang rules, AI outbound anonymization,
multi-SI conflict detection, EIP suspected-shipment verification, and WeCom alerts.
"""
from datetime import date, timedelta
import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

# Use isolated test SQLite database & mock unit providers
os.environ["DATABASE_URL"] = "sqlite:///./test_s3_monitor.db"
os.environ["SCHEDULER_ENABLED"] = "false"
os.environ["WECOM_DRY_RUN"] = "true"
os.environ["CRM_PROVIDER"] = "mock"
os.environ["TENDER_PROVIDER"] = "mock"
os.environ["QCC_PROVIDER"] = "mock"
os.environ["EIP_PROVIDER"] = "mock"

from app.core.database import Base, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.providers.tender_provider import RawTenderNotice  # noqa: E402
from app.services.ai_engine import OutboundSanitizer  # noqa: E402
from app.services.scoring_engine import evaluate_tender_notice  # noqa: E402


@pytest.fixture(scope="module")
def client():
    db_file = Path("./test_s3_monitor.db")
    if db_file.exists():
        db_file.unlink()
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    with TestClient(app) as c:
        yield c
    if db_file.exists():
        db_file.unlink()


def _login(client: TestClient, username: str) -> dict[str, str]:
    resp = client.post("/api/auth/login", json={"username": username, "password": "Weibotong@2027"})
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_outbound_sanitizer_zero_leak():
    sanitizer = OutboundSanitizer()
    raw = (
        "客户华东示范大学，代理上海恒通信息系统集成有限公司，负责人林明，"
        "单号CRM-2026-S3-001，报价185000元，联系人电话13812345678，邮箱linming@weibotong.cn。"
    )
    res = sanitizer.sanitize(
        raw_text=raw,
        customer_name="华东示范大学",
        reseller_name="上海恒通信息系统集成有限公司",
        owner_name="林明",
        estimated_amount=185000.0,
    )
    assert res.leak_check_passed is True
    assert "华东示范大学" not in res.sanitized_text
    assert "上海恒通" not in res.sanitized_text
    assert "林明" not in res.sanitized_text
    assert "185000" not in res.sanitized_text
    assert "13812345678" not in res.sanitized_text
    assert "linming@weibotong.cn" not in res.sanitized_text
    assert "CRM-2026-S3-001" not in res.sanitized_text
    assert "[金额区间:15~30万]" in res.sanitized_text


def test_strong_xinchuang_red_alert_and_noise_filter():
    today = date.today()
    xc_notice = RawTenderNotice(
        source_provider="mock",
        external_notice_id="T-XC-1",
        notice_type="更正延期",
        title="某政务中心存储扩容更正公告",
        purchaser_name="华北省应急管理信息中心",
        winner_name=None,
        province="北京",
        budget_amount=750000.0,
        publish_date=today,
        deadline_date=today + timedelta(days=5),
        source_url="https://example.com",
        content_snippet="依据国办发〔2025〕34号要求，强信创国产化替代限定鲲鹏芯片与麒麟系统。",
    )
    ev = evaluate_tender_notice(xc_notice, matched_s3_customer=True)
    assert ev.is_strong_xinchuang is True
    assert ev.is_noise_filtered is False

    noise_notice = RawTenderNotice(
        source_provider="mock",
        external_notice_id="T-NOISE-1",
        notice_type="招标公告",
        title="某高校教务软件纯软件年维保及物业保洁服务",
        purchaser_name="华东示范大学",
        winner_name=None,
        province="上海",
        budget_amount=95000.0,
        publish_date=today,
        deadline_date=today + timedelta(days=10),
        source_url="https://example.com",
        content_snippet="纯软件维保，不含硬件设备采购。",
    )
    ev_noise = evaluate_tender_notice(noise_notice, matched_s3_customer=True)
    assert ev_noise.is_noise_filtered is True
    assert ev_noise.match_score == 0


def test_three_tier_rbac_isolation(client: TestClient):
    h_l1 = _login(client, "admin")
    h_l2 = _login(client, "mgr_east")
    h_l3 = _login(client, "linming")

    p_l1 = client.get("/api/projects", headers=h_l1).json()["items"]
    p_l2 = client.get("/api/projects", headers=h_l2).json()["items"]
    p_l3 = client.get("/api/projects", headers=h_l3).json()["items"]

    # L1 sees all 9 S3 projects; L2 East sees East team (Linming + Chenxue); L3 Linming sees only his own
    assert len(p_l1) == 9
    assert len(p_l2) == 4
    assert all(p["department_code"] == "EAST" for p in p_l2)
    assert len(p_l3) == 2
    assert all(p["owner_crm_id"] == "SALES_EAST_01" for p in p_l3)

    # L3 cannot access North project detail or L1 admin settings
    north_proj = next(p for p in p_l1 if p["department_code"] == "NORTH")
    assert client.get(f"/api/projects/{north_proj['id']}", headers=h_l3).status_code == 404
    assert client.get("/api/admin/settings", headers=h_l3).status_code == 403
    assert client.get("/api/admin/settings", headers=h_l2).status_code == 403
    assert client.get("/api/admin/settings", headers=h_l1).status_code == 200


def test_multi_si_conflict_and_eip_verification(client: TestClient):
    h_l1 = _login(client, "admin")
    projects = client.get("/api/projects", headers=h_l1).json()["items"]

    # S3-004 and S3-005 share customer 济南科技职业学院 + TS-1273AU-RP-8G-CN + different SIs
    conflict_projs = [p for p in projects if p["has_multi_si_conflict"]]
    assert len(conflict_projs) == 2
    assert {p["crm_project_id"] for p in conflict_projs} == {"CRM-2026-S3-004", "CRM-2026-S3-005"}

    # S3-007 (TS-1655, stagnant 34 days) triggers EIP suspected-shipped verification
    eip_projs = [p for p in projects if p["eip_suspected_shipped"]]
    assert len(eip_projs) == 1
    assert eip_projs[0]["crm_project_id"] == "CRM-2026-S3-007"


def test_hot_toggle_s2_scope_and_monday_heartbeat(client: TestClient):
    h_l1 = _login(client, "admin")

    # Initially S3 only (9 projects)
    assert client.get("/api/projects", headers=h_l1).json()["total"] == 9

    # Hot-enable S2 >= 50,000 -> should add CRM-2026-S2-101 (380k) and exclude S2-102 (32k)
    res = client.put(
        "/api/admin/settings/include_s2_min_amount",
        headers=h_l1,
        json={"value_json": {"enabled": True, "min_amount": 50000}},
    )
    assert res.status_code == 200
    items_with_s2 = client.get("/api/projects", headers=h_l1).json()["items"]
    assert len(items_with_s2) == 10
    assert any(p["crm_project_id"] == "CRM-2026-S2-101" for p in items_with_s2)
    assert not any(p["crm_project_id"] == "CRM-2026-S2-102" for p in items_with_s2)

    # Toggle back to S3-only
    client.put(
        "/api/admin/settings/include_s2_min_amount",
        headers=h_l1,
        json={"value_json": {"enabled": False, "min_amount": 50000}},
    )
    assert client.get("/api/projects", headers=h_l1).json()["total"] == 9

    # Trigger Monday heartbeat test
    hb = client.post("/api/admin/test-heartbeat", headers=h_l1)
    assert hb.status_code == 200
    assert hb.json()["ok"] is True


def test_dashboard_detail_tenders_resellers_and_spa(client: TestClient):
    h_l1 = _login(client, "admin")

    # Dashboard overview
    ov = client.get("/api/dashboard/overview", headers=h_l1)
    assert ov.status_code == 200
    ov_data = ov.json()
    assert ov_data["kpis"]["total_projects"] == 9
    assert ov_data["kpis"]["xinchuang_count"] >= 1
    assert ov_data["kpis"]["red_reseller_count"] >= 1

    # Dual-track detail + AI anonymization audit + sales feedback + customer alias
    first_proj = ov_data["priority_alerts"][0]
    det = client.get(f"/api/projects/{first_proj['id']}", headers=h_l1)
    assert det.status_code == 200
    det_data = det.json()
    assert det_data["ai_audit"]["raw_leak_check_passed"] is True
    assert det_data["ai_audit"]["replaced_token_count"] >= 1

    fb = client.post(
        f"/api/projects/{first_proj['id']}/feedback",
        headers=h_l1,
        json={"status": "等待挂网招标", "note": "已与售前核实"},
    )
    assert fb.status_code == 200 and fb.json()["ok"] is True

    al = client.post(
        f"/api/customers/{first_proj['customer_id']}/aliases",
        headers=h_l1,
        json={"alias": "测试院系信息中心"},
    )
    assert al.status_code == 200 and "测试院系信息中心" in al.json()["aliases"]

    # Tenders + noise transparency + review action
    tn = client.get("/api/tenders?include_noise=true", headers=h_l1)
    assert tn.status_code == 200
    tn_items = tn.json()["items"]
    assert any(t["is_strong_xinchuang"] for t in tn_items)
    assert any(t["is_noise_filtered"] for t in tn_items)
    reviewable = next(t for t in tn_items if t["link_id"] is not None)
    rv = client.patch(
        f"/api/tender-links/{reviewable['link_id']}/review",
        headers=h_l1,
        json={"review_status": "confirmed"},
    )
    assert rv.status_code == 200 and rv.json()["review_status"] == "confirmed"

    # Reseller risk center
    rs = client.get("/api/resellers", headers=h_l1)
    assert rs.status_code == 200
    assert any(r["risk_level"] == "red" for r in rs.json()["items"])

    # Built React SPA root page served at /
    root_resp = client.get("/")
    assert root_resp.status_code == 200
    assert "威博通" in root_resp.text

