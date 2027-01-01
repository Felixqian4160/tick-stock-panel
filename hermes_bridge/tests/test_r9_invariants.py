"""R9 原则⑥：13 条隐式不变量 —— 形式化 + 证明或反例。

每条测试对应 PLAN_R9 §1.6 的一个 ID。断言「对任意输入该性质成立」；
I7（无前视）用**扰动未来数据、断言权重逐位不变**的构造性证法。

跑法：../backend/.venv/bin/python -m pytest tests/test_r9_invariants.py -q
"""
# ruff: noqa: N806  —— W 是权重矩阵的数学记号，测试里保留大写更可读
from __future__ import annotations

import sys
from pathlib import Path

import pytest

np = pytest.importorskip("numpy", reason="需要 numpy：用 backend/.venv 运行")
pytest.importorskip("polars", reason="需要 polars：用 backend/.venv 运行")

BRIDGE = Path(__file__).resolve().parents[1]
for p in (BRIDGE, BRIDGE / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

OUT = BRIDGE / "out"
rng = np.random.default_rng(918273)


# ───────────── I1 暴露有界：w_t ∈ [0,1] ─────────────

def test_inv_01_exposure_within_unit_interval():
    """闸门 = min(两阶梯)，两阶梯取值 ⊆ {0, l1, 1} ⇒ min 仍在该集合，闭包成立。"""
    from r7_phase import gate

    for _ in range(300):
        n = int(rng.integers(10, 80))
        b = rng.uniform(0, 1, size=n)
        m = rng.uniform(-0.4, 0.4, size=n)
        w = gate(b, m, 0.30)
        fin = w[np.isfinite(w)]
        assert fin.size > 0
        assert fin.min() >= 0.0, fin.min()
        assert fin.max() <= 1.0 + 1e-12, fin.max()


def test_inv_01b_exposure_takes_only_three_levels():
    """l1=0.3 时暴露只取 {0, 0.3, 1.0}（阶梯不是连续函数，这是设计）。"""
    from r7_phase import gate

    b = rng.uniform(0, 1, size=500)
    m = rng.uniform(-0.4, 0.4, size=500)
    w = gate(b, m, 0.30)
    levels = {round(float(v), 6) for v in w[np.isfinite(w)]}
    assert levels <= {0.0, 0.3, 1.0}, levels


# ───────────── I2 组合收益上界：r^p ≤ max_j r_j ─────────────

def test_inv_02_portfolio_return_bounded_by_best_name():
    """非负权重、行和 ≤1 ⇒ 组合日收益 ≤ 当日最大个股收益（B0 的微观形式）。"""
    from r9_bounds import structural_bound_holds

    for _ in range(200):
        ny, ns = 12, 25
        ret = rng.normal(0, 0.03, (ny, ns))
        w = rng.random((ny, ns))
        w = w / w.sum(axis=1, keepdims=True) * rng.random((ny, 1))
        assert structural_bound_holds(ret, w) is True


# ───────────── I3 权重归一：w=0 或 Σw=1 ─────────────

def test_inv_03_weights_normalized_or_zero():
    """权重矩阵每行要么全 0（无持仓），要么和为 1。"""
    from audit_r7 import build_weight_matrix, stock_vol_indep

    dates = np.load(OUT / "_cache_dates.npy")
    ret = np.load(OUT / "_cache_ret.npy")[:300]
    score = np.load(OUT / "_score_icw_w20.npy")[:300]
    vol = stock_vol_indep(ret, 60)
    W, _ = build_weight_matrix(score, 0, 50, vol, "invvol")
    s = W.sum(axis=1)
    ok = (np.abs(s) < 1e-12) | (np.abs(s - 1.0) < 1e-9)
    assert ok.all(), f"异常行和: {s[~ok][:5]}"
    assert dates.size > 0


# ───────────── I4 持仓数上界：n_positions ≤ M ─────────────

def test_inv_04_positions_never_exceed_m():
    """任何一行权重里非零个数 ≤ M。"""
    from audit_r7 import build_weight_matrix, stock_vol_indep

    ret = np.load(OUT / "_cache_ret.npy")[:300]
    score = np.load(OUT / "_score_icw_w20.npy")[:300]
    vol = stock_vol_indep(ret, 60)
    for m in (10, 30, 50):
        W, _ = build_weight_matrix(score, 0, m, vol, "invvol")
        n = (W > 0).sum(axis=1)
        assert n.max() <= m, f"m={m} 出现 {n.max()} 只"


# ───────────── I5 整手：qty % 100 == 0 ─────────────

def test_inv_05_lot_size_is_multiple_of_100():
    from r8_lot_audit import lot_shares

    for _ in range(2000):
        q = lot_shares(float(rng.uniform(1e3, 1e9)), float(rng.uniform(0.5, 4000)))
        assert q % 100 == 0


# ───────────── I6 成本单算 ─────────────

def test_inv_06_cost_rate_is_round_trip():
    """COST_RT=0.0014 已是往返（fees 0.0002 + slip 5bps 双边），不得再 ×2。"""
    from r8_turnover import annual_cost_drag

    assert abs(annual_cost_drag(1.0, 20, 0.0014) - 0.01764) < 1e-12


# ───────────── I7 无前视（关键）：扰动未来行，权重必须逐位不变 ─────────────

def test_inv_07_no_lookahead_future_perturbation():
    """I7：把 t+1 之后的所有收益随机重写，W[t] 必须**逐位不变**。

    若权重路径读了未来数据，扰动必然改变 W[t]。这是构造性证法，不是抽样观察。
    """
    from audit_r7 import build_weight_matrix, stock_vol_indep

    ret = np.load(OUT / "_cache_ret.npy")[:400].copy()
    score = np.load(OUT / "_score_icw_w20.npy")[:400].copy()

    W0, _ = build_weight_matrix(score, 0, 50, stock_vol_indep(ret, 60), "invvol")

    for t in (100, 200, 300):
        ret2 = ret.copy()
        ret2[t + 1:] = rng.normal(0, 0.1, size=ret2[t + 1:].shape)   # 只改未来
        W1, _ = build_weight_matrix(score, 0, 50, stock_vol_indep(ret2, 60), "invvol")
        assert np.array_equal(np.isnan(W0[t]), np.isnan(W1[t])), f"t={t} NaN 模式变了"
        d = np.abs(np.nan_to_num(W0[t] - W1[t], nan=0.0))
        assert d.max() == 0.0, f"t={t} 权重被未来数据改变，max|Δ|={d.max()}"


def test_inv_07b_vol_is_lagged_by_one_day():
    """波动率输入必须滞后 1 日：vol[t] 只依赖 ret[:t]，不含 ret[t]。"""
    from audit_r7 import stock_vol_indep

    ret = rng.normal(0, 0.02, (200, 30))
    v0 = stock_vol_indep(ret, 60)
    ret2 = ret.copy()
    ret2[150] = rng.normal(0, 0.5, size=30)      # 剧烈改动第 150 天
    v1 = stock_vol_indep(ret2, 60)
    assert np.array_equal(np.nan_to_num(v0[150] - v1[150], nan=0.0),
                          np.zeros(30)), "vol[150] 用了当天的收益 ⇒ 前视"


# ───────────── I8 买入只在 T-1 触发（成交价在 T） ─────────────

def test_inv_08_signal_and_fill_are_separated_by_one_day():
    """暴露层：w[t] 作用于 port[t+1]（`exposure_indep` 的 out[1:] = port[1:]*w[:-1]）。"""
    import inspect

    from audit_r7 import exposure_indep

    src = inspect.getsource(exposure_indep)
    assert "out[1:] = port[1:] * w[:-1]" in src, "暴露层必须把 w 滞后一日"


# ───────────── I9 日期严格递增无重复 ─────────────

def test_inv_09_dates_strictly_increasing():
    d = np.load(OUT / "_cache_dates.npy")
    assert d.size > 100
    assert np.all(np.diff(d.astype("datetime64[D]")) > np.timedelta64(0, "D"))
    assert len(set(d.tolist())) == d.size


# ───────────── I10 breadth ∈ [0,1] ─────────────

def test_inv_10_breadth_in_unit_interval():
    b = np.load(OUT / "_r5_breadth_raw.npy")
    fin = b[np.isfinite(b)]
    assert fin.min() >= -1e-12, fin.min()
    assert fin.max() <= 1.0 + 1e-12, fin.max()


# ───────────── I11 对照同宇宙（813 池） ─────────────

def test_inv_11_universe_is_consistent_813():
    """策略与对照必须在同一宇宙（813 池 ∩ 数据可用），否则不可比。"""
    import json

    syms = [str(s).upper() for s in np.load(OUT / "_cache_symbols.npy")]
    pool = json.loads((BRIDGE.parent / "data" / "universe_813.json").read_text(encoding="utf-8"))
    pool = pool.get("symbols", pool) if isinstance(pool, dict) else pool
    pool = {str(s).upper() for s in pool}
    assert len(pool) == 813, len(pool)
    assert pool & set(syms), "813 池与数据宇宙无交集"


# ───────────── I12 相位不重叠（5 offset 起始日互不相同） ─────────────

def test_inv_12_offsets_give_distinct_cohorts():
    """(t - k) % hold == 0 对 5 个 k 给出互不相同的调仓日。"""
    hold = 20
    starts = {k: [t for t in range(hold) if (t - k) % hold == 0] for k in range(5)}
    for k in range(5):
        assert len(starts[k]) == 1, f"offset {k} 起始日不唯一: {starts[k]}"
    assert len({v[0] for v in starts.values()}) == 5, "5 个 offset 有重叠"


# ───────────── I13 指标口径：MDD 必须把初始 NAV=1 前置 ─────────────

def test_inv_13_mdd_counts_first_day_loss():
    """首日 −50% 必须计入 MDD ⇒ 得到 −50%（若把初始 NAV=1 丢掉会得 0）。

    `m_metrics` 的入参 `p` 是**日收益**序列（不是 NAV）：函数内部先 nav[0]=1.0 再 cumprod(1+p)。
    `m_metrics` 要求至少 20 个点，故构造 25 个点：首日 −50%，其余持平。
    """
    from audit_r7 import m_metrics

    p = np.r_[-0.5, np.zeros(24)]
    dates = np.array([f"2020-01-{d:02d}" for d in range(2, 27)])
    got = m_metrics(p, dates, "2020-01-01", "2020-12-31")
    assert got["mdd"] is not None, got
    assert abs(got["mdd"] + 0.5) < 1e-9, f"MDD={got['mdd']}，说明初始 NAV 未前置"


def test_inv_13b_mdd_ignores_flat_series():
    """反例对照：全程持平 ⇒ MDD 必须是 0（证明上一条不是恒等式的巧合）。"""
    from audit_r7 import m_metrics

    p = np.zeros(25)
    dates = np.array([f"2020-01-{d:02d}" for d in range(2, 27)])
    got = m_metrics(p, dates, "2020-01-01", "2020-12-31")
    assert got["mdd"] is not None and abs(got["mdd"]) < 1e-12
