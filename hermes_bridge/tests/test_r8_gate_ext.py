"""R8：market 级 gate ext 表的落盘契约。

锁定语义：
- config.json 必须 market_level=true，字段只有 gate(float) + allow(string)；
- 写出的分区 parquet **不能带 date 列**（market 级表靠分区名表达日期）；
- allow 只在 gate>=0.999 时为 "y"（0.3 档不开新仓，保守口径）。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

pl = pytest.importorskip("polars")

BRIDGE = Path(__file__).resolve().parents[1]
if str(BRIDGE / "scripts") not in sys.path:
    sys.path.insert(0, str(BRIDGE / "scripts"))


def test_config_is_market_level_with_two_fields():
    from r8_gate_ext import gate_config

    cfg = gate_config()
    assert cfg["market_level"] is True
    assert [f["name"] for f in cfg["fields"]] == ["gate", "allow"]
    assert cfg["mode"] == "timeseries"


def test_written_partition_has_no_date_column(tmp_path):
    from r8_gate_ext import write_partition

    p = write_partition(tmp_path, "2026-12-11", 1.0)
    df = pl.read_parquet(p)
    assert set(df.columns) == {"gate", "allow"}
    assert df.height == 1
    assert df["allow"][0] == "y"


def test_allow_three_levels(tmp_path):
    from r8_gate_ext import write_partition

    for value, expect in ((0.0, "n"), (0.3, "n"), (1.0, "y")):
        df = pl.read_parquet(write_partition(tmp_path, "2026-12-11", value))
        assert df["allow"][0] == expect
        assert abs(float(df["gate"][0]) - value) < 1e-12


def test_config_roundtrip_written_by_build(tmp_path):
    """build_all 必须把 config.json 写到根目录。"""
    from r8_gate_ext import build_all

    build_all(tmp_path, {"2026-12-10": 0.3, "2026-12-11": 1.0})
    cfg = json.loads((tmp_path / "config.json").read_text(encoding="utf-8"))
    assert cfg["market_level"] is True
    assert (tmp_path / "timeseries" / "date=2026-12-10" / "part.parquet").is_file()
    assert (tmp_path / "timeseries" / "date=2026-12-11" / "part.parquet").is_file()
