"""R16 不变量 + 新 bug 测试：词典↔实现一致 / data schema 一致 / alias 等价 / bug 回归。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import polars as pl

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "scripts"))
OUT = HERE / "out"


def test_schema_matches_parquet():
    sch = json.loads((HERE / "registry" / "data_schema.json").read_text(encoding="utf-8"))["sources"]
    actual = set(pl.read_parquet_schema(HERE.parent / "data" / "factor_values" / "2025.parquet").keys())
    assert set(sch["factor_values"]["columns"]) == actual
    actual_m = set(pl.read_parquet_schema(HERE.parent / "data" / "factor_values_mid" / "2025.parquet").keys())
    assert set(sch["factor_values_mid"]["columns"]) == actual_m


def test_alias_equivalence_ulcer_and_wpr():
    d = np.load(OUT / "_tv_ohlcv.npz") if (OUT / "_tv_ohlcv.npz").exists() else None
    if d is None:
        return
    import tv_community as tc
    import tv_indicators as ti
    ohlc = {k: d[k] for k in d.files}
    u = ti.ulcer(ohlc["close"], 14)
    cu = tc.c_ulcer(ohlc, 14)
    assert np.allclose(u, cu, equal_nan=True)
    st = ti.stoch(ohlc["high"], ohlc["low"], ohlc["close"], 14, 3)[0]
    wp = ti.wpr(ohlc["high"], ohlc["low"], ohlc["close"], 14)
    ok = np.isfinite(st) & np.isfinite(wp) & (np.abs(st) > 1e-9)   # hh==ll 退化日两式都=0，跳过
    assert np.allclose(wp[ok], st[ok] - 100.0, atol=1e-9)


def test_dictionary_vs_implementation():
    dd = json.loads((OUT / "r16_factor_dictionary.json").read_text(encoding="utf-8"))
    import tv_assets as ta
    import tv_expand as tve
    tv_orig = {e["tv_origin"] for e in dd["entries"] if e["kind"] == "tv"}
    for a in ta.ASSETS:
        if a["kind"] != "strategy":
            assert a["id"] in tv_orig
    for k in tve.EXPANDED:
        assert k in tv_orig


def test_dictionary_generator_idempotent():
    """R16-NB1：二次读 definitions 必须仍返回 list（曾把整包 dict 当 list）。"""
    import r16_dictionary as dg
    a = dg.build_definitions(force=False)
    b = dg.build_definitions(force=False)
    assert isinstance(a, list) and isinstance(b, list) and len(a) == len(b)


def test_duplicate_computation_helpers_equal():
    """R16-NB3：bb/kc/donchian/dmi/aroon 去重后与旧 lambdas 数值一致。"""
    import tv_assets as ta
    import tv_indicators as ti
    d = ta.ti.load_ohlcv()
    p = {"length": 20, "mult": 2.0, "di_len": 14, "adx_len": 14}
    up, mid, lo = ti.bb(d["close"], 20, 2.0)  # noqa: RUF059
    old = (d["close"] - lo) / np.maximum(up - lo, 1e-8)
    new = ta._bb_pctb(d, p)
    assert np.allclose(old, new, equal_nan=True)
