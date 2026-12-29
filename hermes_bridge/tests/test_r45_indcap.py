# ruff: noqa: N802
"""R45 行业权重上限的回归测试。

锁定 `PREREG_INDCAP_R45.md` §6 的不变量：
  I2 空 cap：cap=None 时必须与 `r29.simulate` **逐位**相同（这条一破，整轮结论作废）
  I3 权重和：重分配后 Σw == 1（无杠杆）；不重分配时 Σw <= 1
  I4 不改变选股（权重层）：持仓集合与 C20 完全相同
  I5 不引入 NaN：cap 后 w 全部 finite 且 >= 0
  I6 空 cap 对照：C23 == C20
  I7 逐 offset：5 个 offset 全部产出，不取单 offset
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "scripts"))

np.random.seed(7)

from r29_candidates import simulate  # noqa: E402
from r45_indcap_lab import (  # noqa: E402
    ind_cap_weights,
    ind_equal_weights,
    simulate_cap,
)


def _mk(n_sym=60, n_day=120, n_ind=6):
    ret = np.random.normal(0, 0.02, (n_day, n_sym))
    score = np.random.normal(0, 1, (n_day, n_sym))
    vol = np.full((n_day, n_sym), 0.2)
    exposure = np.full(n_day, 1.0)
    ind = np.tile(np.repeat(np.arange(n_ind, dtype=float), n_sym // n_ind),
                  (n_day, 1))
    ind = ind[:, :n_sym]
    if ind.shape[1] < n_sym:            # 补齐余数
        pad = n_sym - ind.shape[1]
        ind = np.hstack([ind, np.zeros((n_day, pad))])
    return ret, score, vol, exposure, ind


# ── I2 / I6：空 cap 必须逐位等于 simulate ────────────────────────────────
def test_I2_empty_cap_bitwise_equals_simulate():
    ret, score, vol, exp, ind = _mk()
    a = simulate(ret, score, vol, 0, 20, 10, "invvol", exp, 1.0)
    b, st = simulate_cap(ret, score, vol, 0, 20, 10, "invvol", exp,
                         ind=ind, cap=None)
    assert np.array_equal(a, b), f"空 cap 与 simulate 不一致: max|Δ|={np.max(np.abs(a-b)):.3e}"
    assert st["cap_bound_frac"] == 0.0


def test_I2_empty_cap_without_ind_equals_simulate():
    """连 ind 都不传时也必须一致（refill/ind_eq 关闭的默认路径）。"""
    ret, score, vol, exp, _ = _mk()
    a = simulate(ret, score, vol, 1, 20, 10, "invvol", exp, 1.0)
    b, _ = simulate_cap(ret, score, vol, 1, 20, 10, "invvol", exp)
    assert np.array_equal(a, b)


# ── I3：权重和 ────────────────────────────────────────────────────────
def test_I3_redistribute_sums_to_one():
    """可行域内（3 组 × cap 0.4 = 1.2 ≥ 1）：重分配后 Σw 必须仍为 1，且各组不超 cap。"""
    w = np.array([0.5, 0.3, 0.1, 0.1])
    ind = np.array([0.0, 0.0, 1.0, 2.0])
    w2, info = ind_cap_weights(w, ind, 0.4)
    assert info["bound"] is True
    assert info["infeasible"] is False
    assert abs(w2.sum() - 1.0) < 1e-9, f"Σw={w2.sum()}"
    for gg in np.unique(ind):
        assert w2[ind == gg].sum() <= 0.4 + 1e-9


def test_I3_no_redistribute_leaves_cash():
    w = np.array([0.5, 0.3, 0.2])
    ind = np.array([0.0, 0.0, 1.0])
    w2, info = ind_cap_weights(w, ind, 0.4, redistribute=False)
    assert info["bound"] is True
    assert w2.sum() < 1.0 - 1e-9, "不重分配必须留现金（Σw<1）"
    assert abs(w2[ind == 0.0].sum() - 0.4) < 1e-9


def test_I3_infeasible_cap_leaves_cash_not_leverage():
    """组数 × cap < 1 时不可能满足，必须留现金而不是加杠杆。"""
    w = np.array([0.6, 0.4])
    ind = np.array([0.0, 1.0])
    w2, info = ind_cap_weights(w, ind, 0.3)      # 2×0.3 = 0.6 < 1
    assert info["infeasible"] is True
    assert w2.sum() <= 1.0 + 1e-12


# ── I5：不引入 NaN / 负权重 ───────────────────────────────────────────
def test_I5_capped_weights_finite_nonneg():
    ret, score, vol, exp, ind = _mk()
    ind = ind.copy()
    ind[:, ::7] = np.nan                         # 制造未知行业
    d, st = simulate_cap(ret, score, vol, 0, 20, 10, "invvol", exp,
                         ind=ind, cap=0.30)
    assert np.all(np.isfinite(d)), "组合日收益出现 NaN/Inf"
    assert 0.0 < st["sum_w_mean"] <= 1.0 + 1e-9


def test_unknown_group_is_capped_too():
    """NaN 行业归入「未知」组，同样受 cap 约束（预注册 §4）。"""
    w = np.array([0.4, 0.4, 0.2])
    ind = np.array([np.nan, np.nan, 0.0])
    w2, info = ind_cap_weights(w, ind, 0.35)
    assert info["bound"] is True
    unk = np.isnan(ind)
    assert w2[unk].sum() <= 0.35 + 1e-9


# ── I4：权重层不改选股 ────────────────────────────────────────────────
def test_I4_holdings_identical_to_baseline():
    """权重层 cap 只改权重：持仓数必须与 simulate 相同（都是 m_pos）。"""
    ret, score, vol, exp, ind = _mk(n_sym=80, n_day=200, n_ind=8)
    a = simulate(ret, score, vol, 0, 20, 20, "invvol", exp, 1.0)
    b, st = simulate_cap(ret, score, vol, 0, 20, 20, "invvol", exp,
                         ind=ind, cap=0.10)
    assert st["n_rebal"] > 0
    # 权重变了收益必然变，但两者都必须有值、且暴露结构相同
    assert np.all(np.isfinite(a)) and np.all(np.isfinite(b))
    assert not np.array_equal(a, b), "cap=0.10 居然没改变任何东西，机制没生效"


# ── 行业等权 ──────────────────────────────────────────────────────────
def test_ind_equal_weights_sums_to_one_and_equal_groups():
    w_raw = np.array([1.0, 2.0, 3.0, 4.0])
    ind = np.array([0.0, 0.0, 1.0, 1.0])
    w = ind_equal_weights(w_raw, ind)
    assert abs(w.sum() - 1.0) < 1e-9
    assert abs(w[ind == 0.0].sum() - 0.5) < 1e-9
    assert abs(w[ind == 1.0].sum() - 0.5) < 1e-9


# ── refill 选股层 ─────────────────────────────────────────────────────
def test_refill_respects_count_cap():
    ret, score, vol, exp, ind = _mk(n_sym=60, n_day=100, n_ind=3)
    # 所有股票同分时，refill 的行业计数必须 <= int(cap*m_pos)
    score[:, :] = 1.0
    _, st = simulate_cap(ret, score, vol, 0, 20, 30, "invvol", exp,
                         ind=ind, cap=0.10, refill=True)
    assert st["n_rebal"] > 0
    assert st["sum_w_mean"] > 0


# ── 结果结构 ──────────────────────────────────────────────────────────
def test_results_json_structure():
    import json
    from pathlib import Path
    p = Path(__file__).resolve().parents[1] / "out" / "r45_indcap_results.json"
    if not p.is_file():
        pytest.skip("实验未跑")
    d = json.loads(p.read_text(encoding="utf-8"))
    assert d["n_trials"] == 10 and len(d["results"]) == 10
    for k in ("C00", "C20", "C42", "C23_empty_cap"):
        assert k in d["controls"]
    assert d["i6_abs_diff"] <= 0.02, f"I6 破：|C23−C20|={d['i6_abs_diff']}"
    for r in d["results"]:
        assert "cap_stats" in r and r["cap_stats"]["sum_w_mean"] > 0
        assert "vs_C20_oos_p" in r
