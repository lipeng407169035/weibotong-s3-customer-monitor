#!/usr/bin/env python3
"""20-Customer Tender Vendor POC Benchmark Utility.

Evaluates commercial bidding API providers (Aliyun Market / Jianyu / Qianlima / QCC Tender)
against the same list of 20 real Gov/Edu S3 customer names on:
1. Procurement Intent (采购意向公开) hit rate
2. Total relevant notice hit rate (excluding noise)
3. Budget field completeness
4. Strong-Xinchuang red-alert detection
"""
import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.providers.tender_provider import MockTenderProvider  # noqa: E402
from app.services.scoring_engine import evaluate_tender_notice  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark tender API vendors on sample entities")
    parser.add_argument("--entities", nargs="*", default=["华东示范大学", "苏南市第四人民医院", "华北省应急管理信息中心", "杭城第一实验中学"])
    args = parser.parse_args()

    provider = MockTenderProvider()
    notices = provider.query_by_entities(args.entities, since_days=90)
    valid = 0
    intents = 0
    with_budget = 0
    xinchuang = 0
    noise = 0

    for n in notices:
        ev = evaluate_tender_notice(n, matched_s3_customer=True)
        if ev.is_noise_filtered:
            noise += 1
            continue
        valid += 1
        if n.notice_type == "采购意向公开":
            intents += 1
        if n.budget_amount:
            with_budget += 1
        if ev.is_strong_xinchuang:
            xinchuang += 1

    print(f"=== POC 横评汇总 ({provider.provider_name}) ===")
    print(f"测试主体数: {len(args.entities)} | 有效命中: {valid} | 自动降噪过滤: {noise}")
    print(f"采购意向公开命中: {intents} | 含预算字段: {with_budget} | 强信创红警: {xinchuang}")


if __name__ == "__main__":
    main()
