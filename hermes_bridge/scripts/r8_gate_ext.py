"""R8 扩展①：把双闸门暴露落成 TSP market 级 ext 表（不改 TSP 源码）。

TSP 侧用法：回测请求 entry_filters.market 指向 hb_r7_gate.allow == "y"；
market_pass 用 calendar().previous_date 取 T-1 的值 → 因果正确（已由 T2.0 探针验证通路）。

产物：data/ext_data/hb_r7_gate/{config.json, timeseries/date=YYYY-MM-DD/part.parquet}
用法：../backend/.venv/bin/python scripts/r8_gate_ext.py
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import numpy as np
import polars as pl

BRIDGE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BRIDGE / "scripts"))

OUT = BRIDGE / "out"
PROJECT = BRIDGE.parent
EXT_ID = "hb_r7_gate"
EXT_DIR = PROJECT / "data" / "ext_data" / EXT_ID


def gate_config() -> dict:
    return {
        "id": EXT_ID,
        "label": "R7 双闸门暴露（market 级，T-1 语义）",
        "mode": "timeseries",
        "fields": [
            {"name": "gate", "dtype": "float", "label": "暴露档位 0/0.3/1.0"},
            {"name": "allow", "dtype": "string", "label": "是否允许开新仓 y/n"},
        ],
        "description": "hermes_bridge R7 双闸门（breadth20 阶梯 ∩ mom60 阶梯，l1=0.30）",
        "symbol_map": {},
        "code_map": {},
        "market_level": True,
    }


def write_partition(root: Path, date_str: str, gate_value: float) -> Path:
    """写一个 market 级分区；返回文件路径。**不含 date 列**（分区名即日期）。"""
    d = root / "timeseries" / f"date={date_str}"
    d.mkdir(parents=True, exist_ok=True)
    df = pl.DataFrame({
        "gate": [float(gate_value)],
        "allow": ["y" if float(gate_value) >= 0.999 else "n"],
    })
    p = d / "part.parquet"
    df.write_parquet(p)
    return p


def build_all(root: Path, mapping: dict[str, float]) -> None:
    """清空后全量写：config.json + 每个日期的分区。"""
    if root.exists():
        shutil.rmtree(root)
    root.mkdir(parents=True, exist_ok=True)
    (root / "config.json").write_text(
        json.dumps(gate_config(), ensure_ascii=False, indent=2), encoding="utf-8")
    for date_str, value in mapping.items():
        write_partition(root, str(date_str), float(value))


def main() -> int:
    from r7_phase import gate, smooth

    dates = np.load(OUT / "_cache_dates.npy")
    raw_b = np.load(OUT / "_r5_breadth_raw.npy")
    b20 = np.r_[np.nan, smooth(raw_b, 20)[:-1]]
    mom = np.r_[np.nan, np.load(OUT / "_r5_mom60.npy")[:-1]]
    w = gate(b20, mom, 0.30)

    mapping = {str(d): float(x) for d, x in zip(dates, w, strict=False) if np.isfinite(x)}
    build_all(EXT_DIR, mapping)
    print(f"[ext] {EXT_ID}: {len(mapping)} 分区")
    print(f"[ext] {EXT_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
