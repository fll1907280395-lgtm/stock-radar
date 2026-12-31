#!/usr/bin/env python3
"""A股牛股雷达 V2.2.1 - 免费行情初筛
说明：使用 AKShare 东方财富公开行情接口；仅生成候选数据，不构成投资建议。
"""
from __future__ import annotations

import json
import os
import sys
import traceback
from datetime import datetime, timezone, timedelta
from pathlib import Path

import akshare as ak
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "latest.json"
TZ_CN = timezone(timedelta(hours=8))


def clean_num(value):
    try:
        if pd.isna(value):
            return None
        return float(value)
    except Exception:
        return None


def find_col(df, candidates):
    for name in candidates:
        if name in df.columns:
            return name
    return None


def main():
    now = datetime.now(TZ_CN)
    result = {
        "system": "A股牛股雷达 V2.2.1",
        "generated_at": now.isoformat(timespec="seconds"),
        "timezone": "Asia/Shanghai",
        "source": "AKShare stock_zh_a_spot_em (东方财富公开行情)",
        "data_status": "failed",
        "data_note": "初筛数据；尚未完成财务质量、PE(TTM)和历史K线二次核验。",
        "total_count": 0,
        "candidate_count": 0,
        "candidates": [],
        "error": None,
    }

    try:
        df = ak.stock_zh_a_spot_em()
        if df is None or df.empty:
            raise RuntimeError("行情接口返回空数据")
        code_col = find_col(df, ["代码"])
        name_col = find_col(df, ["名称"])
        price_col = find_col(df, ["最新价"])
        change_col = find_col(df, ["涨跌幅"])
        turnover_col = find_col(df, ["成交额"])
        volume_ratio_col = find_col(df, ["量比"])
        pe_col = find_col(df, ["市盈率-动态", "市盈率"])
        market_cap_col = find_col(df, ["总市值"])
        if not all([code_col, name_col, price_col]):
            raise RuntimeError(f"行情字段不完整，实际字段：{list(df.columns)}")

        rows = []
        for _, row in df.iterrows():
            code = str(row.get(code_col, "")).strip().zfill(6)
            name = str(row.get(name_col, "")).strip()
            if not code or code == "000000" or not name:
                continue
            # 排除风险警示名称；不凭行情接口判断重大财务问题
            if "ST" in name.upper() or "退" in name:
                continue
            price = clean_num(row.get(price_col))
            if price is None or price <= 0:
                continue
            rows.append({
                "code": code,
                "name": name,
                "price": price,
                "change_pct": clean_num(row.get(change_col)) if change_col else None,
                "turnover": clean_num(row.get(turnover_col)) if turnover_col else None,
                "volume_ratio": clean_num(row.get(volume_ratio_col)) if volume_ratio_col else None,
                # 注意：东方财富该字段通常为动态市盈率，不等同于 PE(TTM)
                "pe_dynamic": clean_num(row.get(pe_col)) if pe_col else None,
                "market_cap": clean_num(row.get(market_cap_col)) if market_cap_col else None,
                "signal": "待技术面确认",
                "category": "待分类",
                "score": None,
                "risk_note": "尚未核验PE(TTM)、财务质量及历史趋势；禁止仅凭本结果买入。",
            })

        # 目前只做真实行情的基础候选池，不伪造突破/回踩信号
        result.update({
            "data_status": "success",
            "total_count": int(len(df)),
            "candidate_count": int(len(rows)),
            "candidates": rows,
            "data_note": (
                "真实行情初筛成功。当前版本只排除名称含ST/退的股票并检查有效价格；"
                "动态市盈率不等同于PE(TTM)，尚未完成财务与历史K线核验。"
            ),
        })
    except Exception as exc:
        result["error"] = f"{type(exc).__name__}: {exc}"
        print(result["error"], file=sys.stderr)
        traceback.print_exc()

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    if result["data_status"] != "success":
        sys.exit(1)


if __name__ == "__main__":
    main()
