#!/usr/bin/env python
"""R21 — 给字段字典真相源补登记新增列（幂等：只加缺的，不动已有定义）。

背景（R21 verify 实测）：
  r16_field_dictionary.py --check 报 FAIL 3 张表列集不一致：
    adj_factor       缺 allot / allot_price / bonus / dividend / prev_close
    kline_daily      缺 quote_ts
    kline_index_daily 缺 quote_ts

成因：
  - adj_factor 的 5 列来自 fuyao 除权因子（R21 把 adj provider 切到 fuyao 后，
    provider 输出的完整 schema 被原样落盘，此前只有 adj_factor/ex_factor 两列）。
    其中 dividend/bonus/allot/allot_price/prev_close 在 TSP 侧**无消费者**，
    属预留死列（R20 字段审计已记录），必须如实标注为「预留/未消费」而不是假装在用。
  - quote_ts 是 2026-12 分区开始出现的报价时间戳列（memory 已记录
    「kline_daily 最新分区多出 quote_ts 列触发 SchemaError」）。

用法（在 hermes_bridge 目录）:
  ../backend/.venv/bin/python scripts/r21_field_dict_addcols.py --dry-run
  ../backend/.venv/bin/python scripts/r21_field_dict_addcols.py --apply
"""
from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
REG = HERE / "registry" / "field_definitions.json"
VERSION = "r21.1"

# 每列的元数据：unit / adjust_basis / definition / formula / lookback / causal / missing / aliases / audit
NEW_COLS: dict[str, dict[str, dict]] = {
    "adj_factor": {
        "dividend": {
            "unit": "元/股", "adjust_basis": "-",
            "definition": "每股现金分红（源站原样；TSP 侧无消费者，预留列）",
            "formula_if_derived": "", "lookback": 0, "causal": True,
            "missing_semantics": "该日无除权事件时为 null",
            "aliases": [], "audit_status": "已审计（无消费者，预留）",
        },
        "bonus": {
            "unit": "股/股", "adjust_basis": "-",
            "definition": "每股送股数（源站原样；TSP 侧无消费者，预留列）",
            "formula_if_derived": "", "lookback": 0, "causal": True,
            "missing_semantics": "该日无除权事件时为 null",
            "aliases": [], "audit_status": "已审计（无消费者，预留）",
        },
        "allot": {
            "unit": "股/股", "adjust_basis": "-",
            "definition": "每股配股数（源站原样；TSP 侧无消费者，预留列）",
            "formula_if_derived": "", "lookback": 0, "causal": True,
            "missing_semantics": "该日无配股事件时为 null",
            "aliases": [], "audit_status": "已审计（无消费者，预留）",
        },
        "allot_price": {
            "unit": "元/股", "adjust_basis": "-",
            "definition": "配股价（源站原样；TSP 侧无消费者，预留列）",
            "formula_if_derived": "", "lookback": 0, "causal": True,
            "missing_semantics": "该日无配股事件时为 null",
            "aliases": [], "audit_status": "已审计（无消费者，预留）",
        },
        "prev_close": {
            "unit": "元", "adjust_basis": "未复权",
            "definition": "除权日前收盘价（源站原样；TSP 侧无消费者，预留列）",
            "formula_if_derived": "", "lookback": 0, "causal": True,
            "missing_semantics": "该日无除权事件时为 null",
            "aliases": [], "audit_status": "已审计（无消费者，预留）",
        },
    },
    "kline_daily": {
        "quote_ts": {
            "unit": "-", "adjust_basis": "-",
            "definition": "报价时间戳（2026-12 起分区新增列；个股日K消费者不读取）",
            "formula_if_derived": "", "lookback": 0, "causal": True,
            "missing_semantics": "旧分区无此列（读取需 extra_columns='ignore'）",
            "aliases": [], "audit_status": "已审计（新列，无消费者）",
        },
    },
    "kline_index_daily": {
        "quote_ts": {
            "unit": "-", "adjust_basis": "-",
            "definition": "报价时间戳（与 kline_daily.quote_ts 同源同义；指数消费者不读取）",
            "formula_if_derived": "", "lookback": 0, "causal": True,
            "missing_semantics": "旧分区无此列（读取需 extra_columns='ignore'）",
            "aliases": [], "audit_status": "已审计（新列，无消费者）",
        },
    },
}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    if not (a.apply or a.dry_run):
        ap.error("需要 --apply 或 --dry-run")

    src = json.loads(REG.read_text(encoding="utf-8"))
    added: list[tuple[str, str]] = []
    for table, cols in NEW_COLS.items():
        if table not in src["tables"]:
            print(f"[skip] 表不存在: {table}")
            continue
        have = src["tables"][table]["columns"]
        for col, meta in cols.items():
            if col in have:
                continue
            rec = dict(meta)
            rec["version"] = VERSION
            have[col] = rec
            added.append((table, col))

    print(f"[plan] 待补 {len(added)} 列: {added}")
    # 真相源自带 n_fields / n_tables 计数，--check 会拿它和 codegen JSON 的 counts 比，
    # 所以补列后必须同步刷新，否则 check 报 counts 不一致。
    actual = sum(len(t["columns"]) for t in src["tables"].values())
    stale_counts = []
    if src.get("n_fields") != actual:
        stale_counts.append(("n_fields", src.get("n_fields"), actual))
        src["n_fields"] = actual
    if src.get("n_tables") != len(src["tables"]):
        stale_counts.append(("n_tables", src.get("n_tables"), len(src["tables"])))
        src["n_tables"] = len(src["tables"])
    print(f"[plan] 计数同步: {stale_counts or '已一致'}")

    if a.dry_run:
        print("[dry-run] 未写入")
        return 0
    if not added and not stale_counts:
        print("[noop] 无需补登记")
        return 0

    bak = REG.with_suffix(".json.r21bak")
    if not bak.is_file():
        shutil.copy2(REG, bak)
        print(f"[backup] {bak}")
    REG.write_text(json.dumps(src, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[apply] 已写入 {REG}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
