#!/usr/bin/env python3
"""Local Mock External API Gateway (port 8099).

Serves customizable JSON fixtures from ../samples/*.json over real HTTP with
authentication checks (Bearer Token, APPCODE/X-API-Key, and real Qichacha MD5 signing)
so the S3 Monitoring System runs 100% through its production HTTP adapters during testing.
"""
import hashlib
import json
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, Header, HTTPException, Query

SAMPLES_DIR = Path(__file__).resolve().parents[1] / "samples"
gateway = FastAPI(title="威博通外部接口本地联调模拟网关", version="1.0.0")


def _load_json(filename: str) -> dict:
    with (SAMPLES_DIR / filename).open("r", encoding="utf-8") as fh:
        return json.load(fh)


def _keys() -> dict:
    return _load_json("test_keys.json")


@gateway.get("/health")
def gateway_health():
    return {"status": "ok", "gateway": "mock-external-api-gateway", "samples_dir": str(SAMPLES_DIR)}


# 1. Self-built Intranet CRM Read-Only API
@gateway.get("/api/v1/opportunities")
def crm_opportunities(
    stage: str = Query("S3"),
    s2_min_amount: Optional[float] = Query(None),
    authorization: Optional[str] = Header(None),
):
    expected = f"Bearer {_keys()['crm']['bearer_token']}"
    if authorization != expected:
        raise HTTPException(status_code=401, detail="Invalid CRM Bearer token")

    payload = _load_json("crm_opportunities_sample.json")
    wanted_stages = {s.strip().upper() for s in stage.split(",") if s.strip()}
    filtered = []
    for row in payload.get("data", []):
        st = row.get("stage", "S3").upper()
        if st not in wanted_stages:
            continue
        if st == "S2" and s2_min_amount is not None and float(row.get("estimated_amount", 0)) < s2_min_amount:
            continue
        filtered.append(row)
    return {"code": 0, "message": "ok", "total": len(filtered), "data": filtered}


# 2. Jianyu Commercial Tender API
@gateway.get("/jianyu/tenders/search")
def jianyu_search(
    purchaser: str = Query(""),
    since: Optional[str] = Query(None),
    authorization: Optional[str] = Header(None),
    x_api_key: Optional[str] = Header(None),
):
    expected_key = _keys()["tender_jianyu"]["api_key"]
    if x_api_key != expected_key and authorization != f"APPCODE {expected_key}":
        raise HTTPException(status_code=403, detail="Invalid Jianyu API key / APPCODE")

    payload = _load_json("tender_jianyu_sample.json")
    rows = payload.get("data", [])
    if purchaser:
        rows = [
            r
            for r in rows
            if purchaser in r.get("purchaser_name", "") or r.get("purchaser_name", "") in purchaser
        ]
    return {"code": 200, "provider": "jianyu", "data": rows}


# 3. Qianlima Commercial Tender API (different schema: records[])
@gateway.get("/qianlima/tenders/search")
def qianlima_search(
    purchaser: str = Query(""),
    since: Optional[str] = Query(None),
    authorization: Optional[str] = Header(None),
    x_api_key: Optional[str] = Header(None),
):
    expected_key = _keys()["tender_qianlima"]["api_key"]
    if x_api_key != expected_key and authorization != f"APPCODE {expected_key}":
        raise HTTPException(status_code=403, detail="Invalid Qianlima API key")

    payload = _load_json("tender_qianlima_sample.json")
    rows = payload.get("records", [])
    if purchaser:
        rows = [
            r
            for r in rows
            if purchaser in r.get("buyer", "") or r.get("buyer", "") in purchaser
        ]
    return {"status": "success", "provider": "qianlima", "records": rows}


# 4. Qichacha OpenAPI ECIInfoOverview (verifies real MD5 Token = MD5(AppKey + Timespan + SecretKey).upper())
@gateway.get("/ECIInfoOverview/GetInfo")
def qcc_info_overview(
    key: str = Query(...),
    searchKey: str = Query(...),
    token: Optional[str] = Header(None, alias="Token"),
    timespan: Optional[str] = Header(None, alias="Timespan"),
):
    qcc_cfg = _keys()["qichacha"]
    if key != qcc_cfg["app_key"] or not token or not timespan:
        raise HTTPException(status_code=401, detail="Missing or invalid Qichacha AppKey/Token/Timespan")

    expected_md5 = hashlib.md5(f"{qcc_cfg['app_key']}{timespan}{qcc_cfg['secret_key']}".encode("utf-8")).hexdigest().upper()
    if token.upper() != expected_md5:
        raise HTTPException(status_code=403, detail="Invalid Qichacha MD5 signature Token")

    profiles = _load_json("qcc_risk_sample.json")
    if searchKey in profiles:
        return profiles[searchKey]
    return {
        "Status": "200",
        "Message": "查询成功",
        "Result": {
            "Name": searchKey,
            "CreditCode": "91310000MA1FL0000X",
            "OperName": "渠道负责人",
            "Status": "存续",
            "RegistCapi": "1000万元人民币",
            "CrmReportedCount": 12,
            "CrmWonCount": 4,
            "BidWins": [],
            "ShiXinItems": [],
            "ZhiXingItems": [],
            "ExceptionCheck": [],
            "TaxOweItems": [],
            "ChangeRecords": [],
        },
    }


# 5. Intranet EIP Read-Only Shipment Verification API
@gateway.get("/dc/order/dc_order_head.list")
def eip_shipments(
    customer_name: str = Query(""),
    product_model: str = Query(""),
    since: Optional[str] = Query(None),
    authorization: Optional[str] = Header(None),
):
    expected = f"Bearer {_keys()['eip']['bearer_token']}"
    if authorization != expected:
        raise HTTPException(status_code=401, detail="Invalid EIP Bearer token")

    payload = _load_json("eip_shipment_sample.json")
    matched = [
        row
        for row in payload.get("data", [])
        if (not product_model or product_model in row.get("product_model", ""))
        and (
            not customer_name
            or customer_name in row.get("customer_name", "")
            or customer_name in row.get("end_user_hint", "")
        )
    ]
    return {"code": 0, "data": matched}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(gateway, host="127.0.0.1", port=8099)
