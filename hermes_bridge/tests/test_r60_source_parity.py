"""R60 多源同字段数值对拍：容差与单位自证必须被锁死。

反例来源（2026-12-28 实测）：
  - tushare 的 volume 是「股」，fuyao/tickflow 是「手」（单位自证比率≈100）→
    直接相减会出现 8e7 量级的差，误判成「数据冲突」。
  - 归一到股后，fuyao 差 ≤99 股（floor 手）、tickflow 差 ≤50 股（round 手）。
  - 价格字段 open/high/low/close 三源完全一致（max_abs_diff=0）。
本测试用真实产物 + 合成小样本两条路径锁死，不依赖网络。
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

pl = pytest.importorskip("polars")

HERE = Path(__file__).resolve().parents[1]
OUT = HERE / "out" / "r60_source_parity.json"


def _load():
    spec = importlib.util.spec_from_file_location(
        "r60_parity", HERE / "scripts" / "r60_source_parity.py")
    m = importlib.util.module_from_spec(spec)
    sys.modules["r60_parity"] = m
    spec.loader.exec_module(m)
    return m


def test_unit_factor_detects_share_vs_hand():
    """单位自证：ratio≈1 → 股；ratio≈100 → 手。"""
    m = _load()
    share = pl.DataFrame({"volume": [1000.0], "amount": [1000.0 * 10.0], "close": [10.0]})
    hand = pl.DataFrame({"volume": [10.0], "amount": [1000.0], "close": [10.0]})
    assert m.unit_factor(share) == 1.0
    assert m.unit_factor(hand) == 100.0


def test_unit_factor_on_empty_returns_nan():
    m = _load()
    assert m.unit_factor(pl.DataFrame({"volume": [], "amount": [], "close": []})) != 1.0


def test_real_artifact_price_fields_exactly_equal():
    """真实产物：价格四字段三源必须完全一致（容差 0）。"""
    if not OUT.exists():
        pytest.skip("r60_source_parity.json 未生成")
    d = json.loads(OUT.read_text(encoding="utf-8"))
    for other in ("fuyao", "tickflow"):
        rec = d["diffs_vs_tushare"][other]
        assert rec["ok"], rec
        for f in ("open", "high", "low", "close"):
            m = rec["fields"][f]
            assert m["max_abs_diff"] == 0.0, f"{other}.{f} 价格不一致"
            assert m["max_rel_diff"] == 0.0


def test_real_artifact_volume_after_unit_normalization_within_tolerance():
    """归一到股后：volume 相对差必须在容差内（手取整 → 至多 1 手 = 100 股）。"""
    if not OUT.exists():
        pytest.skip("r60_source_parity.json 未生成")
    d = json.loads(OUT.read_text(encoding="utf-8"))
    for other in ("fuyao", "tickflow"):
        m = d["diffs_vs_tushare"][other]["fields"]["volume"]
        assert m["max_abs_diff"] <= 100.0, f"{other} volume 超出手取整误差"
        # 相对差不是判据（小成交量股差 1 手即 >1e-4），只做宽松参考
        assert m["max_rel_diff"] <= 1e-3


def test_real_artifact_amount_within_tolerance():
    if not OUT.exists():
        pytest.skip("r60_source_parity.json 未生成")
    d = json.loads(OUT.read_text(encoding="utf-8"))
    for other in ("fuyao", "tickflow"):
        m = d["diffs_vs_tushare"][other]["fields"]["amount"]
        assert m["max_abs_diff"] <= 1e4, "amount 差异超过万元取整精度"
        assert m["max_rel_diff"] <= 1e-6


def test_production_matches_tushare_exactly():
    """生产落盘 kline_daily 的 volume 与 tushare 逐值相等（→ 生产 daily 源是 tushare）。"""
    if not OUT.exists():
        pytest.skip("r60_source_parity.json 未生成")
    d = json.loads(OUT.read_text(encoding="utf-8"))
    for key, v in d["production_vs_source"].items():
        if key.endswith("|tushare"):
            assert v["max_abs_diff_volume"] == 0.0, key
            assert v["max_abs_diff_close"] == 0.0, key
            assert v["max_abs_diff_amount"] == 0.0, key
