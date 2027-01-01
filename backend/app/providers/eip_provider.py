"""Optional pluggable EIP read-only shipment checker (prevents chasing already-shipped deals)."""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Optional

import httpx

from app.core.config import get_settings


@dataclass
class EIPShipmentMatch:
    matched: bool
    order_no: Optional[str] = None
    shipped_date: Optional[date] = None
    tax_included_amount: Optional[float] = None
    note: str = ""


class EIPShipmentChecker(ABC):
    @abstractmethod
    def check_suspected_shipment(
        self,
        customer_name: str,
        reseller_name: Optional[str],
        product_model: str,
        since_date: Optional[date],
    ) -> EIPShipmentMatch:
        """Check whether matching customer/reseller + exact model has shipped in EIP."""


class MockEIPProvider(EIPShipmentChecker):
    """Demonstrates backtest finding: stagnant S3 deal already shipped via channel in EIP."""

    def check_suspected_shipment(
        self,
        customer_name: str,
        reseller_name: Optional[str],
        product_model: str,
        since_date: Optional[date],
    ) -> EIPShipmentMatch:
        if "TS-1655" in product_model and (
            "江城理工大学" in customer_name or (reseller_name and "武汉科创" in reseller_name)
        ):
            ship_day = date.today() - timedelta(days=11)
            return EIPShipmentMatch(
                matched=True,
                order_no="SO-QSH-20261220-0842",
                shipped_date=ship_day,
                tax_included_amount=111800.0,
                note=(
                    f"疑似已出货，请先核单再催单：EIP 于 {ship_day.isoformat()} 对渠道「{reseller_name}」"
                    f"发出同型号 {product_model}（订单 SO-QSH-20261220-0842，含税 ¥111,800，较 CRM 预计偏高 16.5%）。"
                ),
            )
        return EIPShipmentMatch(matched=False)


class HttpEIPProvider(EIPShipmentChecker):
    """Production read-only adapter for intranet EIP /dc/order/dc_order_head.list."""

    def __init__(self, base_url: str, token: str):
        self.base_url = base_url.rstrip("/")
        self.token = token

    def check_suspected_shipment(
        self,
        customer_name: str,
        reseller_name: Optional[str],
        product_model: str,
        since_date: Optional[date],
    ) -> EIPShipmentMatch:
        params = {
            "customer_name": reseller_name or customer_name,
            "product_model": product_model,
            "since": since_date.isoformat() if since_date else "",
        }
        headers = {"Authorization": f"Bearer {self.token}"}
        with httpx.Client(timeout=10.0) as client:
            resp = client.get(f"{self.base_url}/dc/order/dc_order_head.list", params=params, headers=headers)
            resp.raise_for_status()
            rows = resp.json().get("data", [])
        if not rows:
            return EIPShipmentMatch(matched=False)
        first = rows[0]
        return EIPShipmentMatch(
            matched=True,
            order_no=first.get("order_no"),
            shipped_date=date.fromisoformat(first["shipped_date"]) if first.get("shipped_date") else None,
            tax_included_amount=float(first.get("tax_included_amount", 0)),
            note=f"疑似已出货，请先核单再催单：EIP 订单 {first.get('order_no')} 命中同型号出货记录。",
        )


def get_eip_checker() -> EIPShipmentChecker:
    settings = get_settings()
    if settings.eip_provider == "http" and settings.eip_api_base_url:
        return HttpEIPProvider(settings.eip_api_base_url, settings.eip_api_token)
    return MockEIPProvider()
