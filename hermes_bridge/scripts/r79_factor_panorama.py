#!/usr/bin/env python3
"""R79 —— 《量化因子 12 类全景图》对照：把 762 条因子定义归到 12 类，标出覆盖与缺口。

只读：registry/factor_definitions.json（762 条）+ out/factor_eval_v1.parquet（2286×27，三窗）。
产出：out/r79_factor_panorama.json（每类：条数 / 面板内条数 / 最佳因子与 IC / 缺口）

用法：../backend/.venv/bin/python scripts/r79_factor_panorama.py
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import polars as pl

HERE = Path(__file__).resolve().parents[1]
OUT = HERE / "out"

# 12 类（用户文档的 12 大类）→ (关键词, 说明)
RULES: list[tuple[str, list[str], str]] = [
    ("价值", [r"pb_latest", r"_bm$", r"\bpe_ttm", r"\bpb_", r"ps_ttm", r"pcf"], "PE/PB/PS/PCF 及分位"),
    ("动量", [r"momentum", r"resmom", r"mom12", r"mom_", r"_mom\b"], "12-1 动量 / 近月动量"),
    ("质量", [r"roe", r"gross_margin", r"net_margin", r"debt_ratio", r"cash_conv"], "ROE/毛利/净利率/杜邦"),
    ("成长", [r"yoy", r"growth"], "营收/净利增速"),
    ("规模", [r"log_float_mv", r"total_shares", r"float_shares", r"market_cap", r"\bmv\d+", r"size"], "市值"),
    ("波动风险", [r"volatility", r"vola", r"\bbeta", r"idio", r"downside", r"amplitude", r"波动"],
     "波动率 / 市场风险"),
    ("流动性", [r"turnover", r"amihud", r"\bamount", r"volume", r"\bliq"], "换手 / Amihud"),
    ("技术", [r"macd", r"kdj", r"boll", r"\brsi", r"\bema", r"\bma\d", r"\bma_", r"\batr",
              r"cci", r"williams", r"psy", r"talib", r"技术"], "均线 / 量价 / 指标"),
    ("情绪", [r"\bsent", r"north", r"moneyflow", r"\bflow", r"情绪"], "情绪 / 资金"),
    ("红利", [r"\bdiv", r"dividend", r"股息"], "股息率 / 分红"),
    ("另类", [r"event", r"\balt", r"\blhb", r"notice", r"announce"], "事件 / 另类"),
]
OTHER = "其他(扩展/未归类)"


def classify(f: dict) -> str:
    # 先按 id/name 关键词（base 的 std_* 因子 family 一律标成「技术」，先看关键词才准），
    # 再看 family/group 兜底
    blob = " ".join([str(f.get("id", "")), str(f.get("name", ""))]).lower()
    for cat, kws, _ in RULES:
        if any(re.search(k, blob) for k in kws):
            return cat
    fam = str(f.get("family") or "")
    grp = str(f.get("group") or "")
    if fam in ("技术", "TA-Lib") or "技术" in grp:
        return "技术"
    if fam == "动量":
        return "动量"
    if fam == "波动":
        return "波动风险"
    if fam == "量价":
        return "技术"
    if fam == "市值":
        return "规模"
    if fam == "市场状态":
        return "情绪"
    return OTHER


def main() -> int:
    reg = json.loads((HERE / "registry" / "factor_definitions.json").read_text(encoding="utf-8"))
    fs = reg["factors"]
    ev = pl.read_parquet(OUT / "factor_eval_v1.parquet")

    cat_of = {f["id"]: classify(f) for f in fs}
    cats = [c for c, _, _ in RULES] + [OTHER]

    out: dict = {"n_definitions": len(fs), "n_eval_rows": ev.height,
                 "categories": {}, "missing_in_library": []}

    for cat in cats:
        ids = [i for i, c in cat_of.items() if c == cat]
        sub = ev.filter(pl.col("factor").is_in(ids)) if ids else ev.head(0)
        best = None
        if sub.height:
            v = sub.filter(pl.col("ic_ir").is_not_null() & pl.col("ic_ir").is_finite())
            b = v.sort(pl.col("ic_ir").abs(), descending=True).head(1).to_dicts()
            best = b[0] if b else None
        out["categories"][cat] = {
            "n_definitions": len(ids),
            "n_in_panel": int(sub.filter(pl.col("in_panel")).select(pl.col("factor").unique()).height) if sub.height else 0,
            "examples": ids[:6],
            "best": (None if best is None else {
                "factor": best["factor"], "window": best["window"],
                "ic_mean": best["ic_mean"], "ic_ir": best["ic_ir"],
                "rank_ic_mean": best["rank_ic_mean"]}),
            "description": next((d for c, _, d in RULES if c == cat), ""),
        }
        # 缺口：该类没有任何定义
        if not ids:
            out["missing_in_library"].append(cat)

    # 面板 546 列的实际非 uf_ 基底列（看有没有 PE/PB/PS/PCF/股息）
    cols = pl.read_parquet(HERE.parent / "data" / "factor_values" / "2025.parquet",
                           n_rows=1).columns
    base = [c for c in cols if not c.startswith("uf_")]
    out["panel_base_columns"] = len(base)
    out["panel_has"] = {
        "pb": [c for c in base if "pb" in c],
        "pe": [c for c in base if c == "pe" or c.startswith("pe_")],
        "ps": [c for c in base if c.startswith("ps_")],
        "pcf": [c for c in base if "pcf" in c or "cf_" in c],
        "dividend": [c for c in base if "div" in c or "股息" in c],
        "roe": [c for c in base if "roe" in c],
        "growth": [c for c in base if "yoy" in c],
        "sentiment": [c for c in base if "sent" in c or "north" in c or "flow" in c],
    }

    (OUT / "r79_factor_panorama.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    for cat in cats:
        c = out["categories"][cat]
        b = c["best"]
        btxt = "" if not b else (f" | best {b['factor']} IC {b['ic_mean']:+.4f} "
                                 f"ICIR {b['ic_ir']:+.3f} ({b['window']})")
        print(f"{cat:20s} n={c['n_definitions']:4d} panel={c['n_in_panel']:4d}{btxt}")
    print("missing:", out["missing_in_library"])
    print("panel has:", {k: v[:4] for k, v in out["panel_has"].items()})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
