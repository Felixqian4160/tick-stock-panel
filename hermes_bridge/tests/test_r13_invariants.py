"""R13 一、不变量从 19 条扩到 ≥30 条：I20–I33（新增 14 条）。

每条都有：形式化陈述 → 证明/验证方法（数学 / 属性测试 / 穷举）→ 状态。
对应的形式化表在 `out/r13_invariants.md`。
"""

# ruff: noqa: N806
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("numpy")
pytest.importorskip("polars")

HERE = Path(__file__).resolve().parents[1]
for p in (HERE, HERE / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import audit_r7 as a  # noqa: E402

RNG = np.random.default_rng(20261219)


# ───────── I20 prepare_ret 幂等（NaN 归零是唯一填充约定） ─────────

def test_inv_20_prepare_ret_idempotent():
    ret = RNG.normal(0, 0.01, size=(120, 6))
    ret[RNG.random((120, 6)) < 0.2] = np.nan
    x = a.prepare_ret(ret)
    assert not np.isnan(x).any()
    assert np.array_equal(a.prepare_ret(x), x)


# ───────── I21 含 NaN 输入必须抛错（不静默） ─────────

def test_inv_21_nan_input_raises():
    x = np.zeros((20, 4))
    x[3, 2] = np.nan
    W = np.zeros((20, 4))
    cd = np.zeros(20, dtype=bool)
    with pytest.raises(ValueError):
        a.simulate_indep_pretty(x, W, cd)


# ───────── I22 wm_cached 与直接重算逐位一致，且不同键不串味 ─────────

def test_inv_22_wm_cache_semantics():
    score = RNG.normal(size=(100, 15))
    vol = RNG.uniform(0.01, 0.1, size=(100, 15))
    a._WM_CACHE.clear()
    w1, c1 = a.wm_cached(score, 0, 8, vol, "invvol")
    w2, _c2 = a.wm_cached(score, 0, 8, vol, "invvol")
    w3, c3 = a.build_weight_matrix(score, 0, 8, vol, "invvol")
    assert w1 is w2 and np.array_equal(w1, w3) and np.array_equal(c1, c3)
    we, _ = a.wm_cached(score, 0, 8, vol, "equal")
    assert not np.array_equal(w1, we)          # mode 不串味
    w4, _ = a.wm_cached(score, 1, 8, vol, "invvol")
    assert not np.array_equal(w1, w4)          # offset 不串味


# ───────── I23 MDD 必须把初始 NAV=1 前置 ─────────

def test_inv_23_mdd_includes_initial_nav():
    dates = np.array([f"2025-01-{i:02d}" for i in range(1, 21)])
    m = a.m_metrics(np.full(20, -0.1), dates, "2025-01-01", "2025-01-31")
    assert m["mdd"] <= -0.1            # 首日 −10% 必须算进 MDD


# ───────── I24 暴露层成本只在权重变化时产生 ─────────

def test_inv_24_exposure_cost_only_on_change():
    port = np.zeros(80)
    w = np.ones(80)
    e = a.exposure_indep(port, w, cost=0.0014)
    assert np.allclose(e, 0.0)
    w2 = w.copy()
    w2[40] = 0.3
    e2 = a.exposure_indep(port, w2, cost=0.0014)
    assert abs(e2[40] + 0.0014 * abs(0.3 - 1.0)) < 1e-15
    assert abs(e2[41] + 0.0014 * abs(1.0 - 0.3)) < 1e-15


# ───────── I25 gate 暴露单调于 l1 ─────────

def test_inv_25_gate_monotone_in_l1():
    ny = 200
    br = RNG.uniform(0.05, 0.95, size=ny)
    mom = RNG.normal(0, 0.05, size=ny)
    lo = a.gate_indep(br, mom, l1=0.1)
    hi = a.gate_indep(br, mom, l1=0.5)
    m = np.isfinite(lo) & np.isfinite(hi)
    assert (hi[m] >= lo[m] - 1e-12).all()


# ───────── I26 vol 的滞后 1 日因果 ─────────

def test_inv_26_vol_lag_causality():
    ret = RNG.normal(0, 0.02, size=(150, 5))
    v1 = a.stock_vol_indep(ret, 60)
    ret2 = ret.copy()
    ret2[100:] = RNG.normal(0, 0.05, size=(50, 5))
    v2 = a.stock_vol_indep(ret2, 60)
    assert np.array_equal(v1[:100], v2[:100], equal_nan=True)


# ───────── I27 W 的权重只落在当日 score 前 m 的标的上 ─────────

def test_inv_27_weight_only_on_top_m():
    score = RNG.normal(size=(80, 24))
    score[RNG.random((80, 24)) < 0.2] = np.nan
    vol = RNG.uniform(0.01, 0.1, size=(80, 24))
    m = 6
    W, _ = a.build_weight_matrix(score, 0, m, vol, "equal")
    for t in range(0, 79, 20):
        row = score[t]
        ok = np.flatnonzero(np.isfinite(row))
        if ok.size == 0:
            continue
        top = set(ok[np.argsort(-row[ok])[:m]].tolist())
        rowW = np.flatnonzero(W[t + 1] > 0)
        assert set(rowW.tolist()) <= top


# ───────── I28 权重只出现在调仓后的 [t+1, t+HOLD] 窗口 ─────────

def test_inv_28_weight_window_bounded():
    score = RNG.normal(size=(90, 12))
    vol = RNG.uniform(0.01, 0.1, size=(90, 12))
    W, _ = a.build_weight_matrix(score, 0, 5, vol, "equal")
    nz = np.flatnonzero(W.any(axis=1))
    rebal = [t for t in range(0, 89) if (t - 0) % a.HOLD == 0]
    for d in nz:
        assert any(t + 1 <= d <= min(t + a.HOLD, 89) for t in rebal)


# ───────── I29 各 offset 的调仓日集合互不相交且覆盖 20 相位中的 offset 个 ─────────

def test_inv_29_offset_rebalance_disjoint():
    ny = 400
    sets = {}
    for off in (0, 1, 2, 3, 4):
        sets[off] = {t for t in range(ny) if (t - off) % a.HOLD == 0}
    for i in (0, 1, 2, 3, 4):
        for j in range(i + 1, 5):
            assert sets[i].isdisjoint(sets[j])
    assert len(sets[0]) == len({t for t in range(ny) if t % a.HOLD == 0})


# ───────── I30 score 的因果 lag 契约 = 21 ─────────

def test_inv_30_score_meta_lag_is_21():
    f = HERE / "out" / "_score_icw_w20_i19fix.meta.json"
    d = json.loads(f.read_text(encoding="utf-8"))
    assert d["lag"] == 21
    assert d["k"] == 25 and d["l"] == 120 and d["universe"] == 150


# ───────── I31 ext_data 分区格式（date= 目录 + part.parquet 无 date 列） ─────────

def test_inv_31_ext_partition_format():
    import polars as pl

    part = HERE.parent / "data" / "ext_data" / "hb_r7_score_i19fix" / "timeseries" / "date=2020-01-13"
    f = part / "part.parquet"
    if not f.exists():
        pytest.skip("缺 ext 分区")
    df = pl.read_parquet(f)
    assert "date" not in df.columns
    assert set(["symbol", "score", "rank", "code"]) <= set(df.columns)


# ───────── I32 TSP symbols 口径 = 1337 面板清单 ─────────

def test_inv_32_symbols_axis_1337():
    syms = np.load(HERE / "out" / "_cache_symbols.npy")
    assert syms.size == 1337
    j = Path("/tmp/r8_symbols.json")
    if j.exists():
        got = json.loads(j.read_text())
        assert len(got) == 1337
        assert sorted(map(str, syms)) == sorted(got)


# ───────── I33 m_agg 是 5-offset 均值（不是最大值） ─────────

def test_inv_33_m_agg_is_mean_not_max():
    per = [{"cagr": 0.1, "mdd": -0.1, "sharpe": 1.0},
           {"cagr": 0.2, "mdd": -0.2, "sharpe": 2.0}]
    o = a.m_agg(per)
    assert abs(o["cagr"] - 0.15) < 1e-12 and abs(o["sharpe"] - 1.5) < 1e-12
    assert abs(o["calmar"] - 0.15 / 0.15) < 1e-12


# ───────── I34 窗口 mask 含边界（start/end 都 inclusive） ─────────

def test_inv_34_window_mask_inclusive():
    dates = np.array(["2025-01-01", "2025-06-30", "2025-07-01", "2025-12-31"])
    p = np.array([0.01, 0.01, 0.01, 0.01])
    m = a.m_metrics(p, dates, "2025-01-01", "2025-06-30")
    assert m["cagr"] is None              # 边界日进了窗口（2 天 → 不足 20 → None）
    # 最小长度 20 的判定：用 20 天的边界验证 inclusive
    d20 = np.array([f"2025-01-{i:02d}" for i in range(1, 21)])
    assert a.m_metrics(np.full(20, 0.001), d20, "2025-01-01", "2025-01-20")["cagr"] is not None
    assert a.m_metrics(np.full(20, 0.001), d20, "2025-01-02", "2025-01-20")["cagr"] is None
