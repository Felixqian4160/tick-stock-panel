#!/usr/bin/env python3
"""R80 —— 按预注册把未过门槛的 uf_val_size 从面板/字典里撤掉（幂等）。

预注册 PREREG_R80_VALUE_FACTORS.md §2：未过门槛的因子「不入面板（数据留着）」。
size 三窗口 IC 近零/为负 → 撤列 + 撤 registry 条目；其余 4 个保留。
"""
from __future__ import annotations

import json
from pathlib import Path

import polars as pl

HERE = Path(__file__).resolve().parents[1]
PROJECT = HERE.parent
FV = PROJECT / "data" / "factor_values"
REG = HERE / "registry" / "factor_definitions.json"
COL = "uf_val_size"


def main() -> int:
    n = 0
    for f in sorted(FV.glob("*.parquet")):
        df = pl.read_parquet(f)
        if COL in df.columns:
            df.drop(COL).write_parquet(f)
            n += 1
    d = json.loads(REG.read_text(encoding="utf-8"))
    before = len(d["factors"])
    d["factors"] = [x for x in d["factors"] if x["id"] != COL]
    d["n"] = len(d["factors"])
    REG.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"dropped {COL}: files={n}, registry {before}->{d['n']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
