"""R9 原则⑤：把历史 bug 变成属性测试（数值部分，需 numpy/polars，跑在 `backend/.venv`）。

覆盖 PLAN_R9 §1.5 里依赖数值计算的条目：#10 整手、#14 全现金日、#15 槽位、
#16 闸门单向性、#17 成本不双算、#18 ext 分区 schema、#21 整手达成率、#24 ext config。

跑法：
    ../backend/.venv/bin/python -m pytest tests/test_properties_numeric.py -q
"""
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

rng = np.random.default_rng(20261218)


def _rand_prices(n: int) -> np.ndarray:
    return np.round(rng.uniform(2.0, 300.0, size=n), 2)


# ───────────── #10 碎仓：整手股数必须是 100 的整数倍或 0 ─────────────

def test_10_lot_shares_always_multiple_of_100():
    """任意资金/价格组合下，股数 ∈ {0} ∪ {100k}。"""
    from r8_lot_audit import lot_shares

    for _ in range(3000):
        cap = float(rng.uniform(1e3, 1e9))
        px = float(rng.uniform(0.5, 5000))
        q = lot_shares(cap, px)
        assert q >= 0
        assert q % 100 == 0, f"cap={cap} px={px} -> {q}"


def test_10b_lot_shares_degenerate_inputs_return_zero():
    """价格/金额非有限或非正 ⇒ 0 股（买不起），绝不返回负数或抛异常。"""
    from r8_lot_audit import lot_shares

    for px in (0.0, -1.0, float("nan"), float("inf")):
        assert lot_shares(1e6, px) == 0
    for cap in (0.0, -1.0, float("nan")):
        assert lot_shares(cap, 10.0) == 0


# ───────────── #14 全现金日不得被算成「全部买不起」 ─────────────

def test_14_zero_exposure_returns_zero_not_all_unaffordable():
    """w<=0（全现金）是合法状态，不能产出「买不起」的伪指标。"""
    from r8_lot_audit import effective_exposure

    px = _rand_prices(30)
    for w in (0.0, -0.5):
        got = effective_exposure(1_000_000.0, w, 50, px)
        assert got["achieved_w"] == 0.0, got


# ───────────── #15 / #21 槽位与达成率 ─────────────

def test_15_slots_capped_by_available_names():
    """可用标的少于 m_pos 时，预算按可用数分摊（不能死按 m_pos 摊）。"""
    from r8_lot_audit import effective_exposure

    px = _rand_prices(7)
    got = effective_exposure(10_000_000.0, 1.0, 50, px)
    # 只有 7 只可用，预算全分给 7 只 ⇒ 暴露应接近 1.0（而非 7/50=0.14）
    assert got["achieved_w"] > 0.5, got


def test_21_achieved_exposure_never_exceeds_target():
    """整手向下取整只会少买不会多买 ⇒ achieved_w <= target_w（+1e-12）。"""
    from r8_lot_audit import effective_exposure

    for _ in range(300):
        cap = float(rng.uniform(5e4, 2e8))
        w = float(rng.uniform(0.0, 1.0))
        px = _rand_prices(int(rng.integers(1, 60)))
        got = effective_exposure(cap, w, 50, px)
        assert got["achieved_w"] <= w + 1e-12, f"cap={cap} w={w} got={got}"
        assert 0.0 <= got["achieved_w"] <= 1.0


def test_21b_achieved_exposure_monotone_in_capital():
    """资金越多，整手损耗越小 ⇒ 达成率单调不减（固定价格与目标）。"""
    from r8_lot_audit import effective_exposure

    px = _rand_prices(40)
    prev = -1.0
    for cap in (1e5, 3e5, 1e6, 3e6, 1e7, 3e7, 1e8):
        got = effective_exposure(cap, 0.9, 50, px)["achieved_w"]
        assert got >= prev - 1e-12, f"cap={cap} 达成率 {got} 低于更小资金 {prev}"
        prev = got


# ───────────── #17 成本公式绝不双算 ─────────────

def test_17_cost_not_double_counted():
    """COST_RT 已是往返成本：年化拖累 = (252/hold)·τ·c，不得再 ×2。"""
    from r8_turnover import annual_cost_drag

    got = annual_cost_drag(1.0, 20, 0.0014)
    assert abs(got - 0.01764) < 1e-12, got
    assert abs(got - 0.03528) > 1e-6, "看起来把往返成本又乘了 2"


def test_17b_cost_drag_linear_and_nonneg():
    """拖累对 τ 与 c 线性、对 hold 反比，且恒非负。"""
    from r8_turnover import annual_cost_drag

    base = annual_cost_drag(0.5, 20, 0.0014)
    assert abs(annual_cost_drag(1.0, 20, 0.0014) - 2 * base) < 1e-12
    assert abs(annual_cost_drag(0.5, 10, 0.0014) - 2 * base) < 1e-12
    assert annual_cost_drag(0.0, 20, 0.0014) == 0.0
    for t in (0.1, 0.3, 0.9):
        assert annual_cost_drag(t, 20, 0.0014) >= 0


# ───────────── 单次换手的语义 ─────────────

def test_turnover_one_way_semantics():
    """空仓→有仓 = 100% 换手；同仓 = 0；换一半 = 0.5。"""
    from r8_turnover import one_way_turnover

    assert one_way_turnover([], ["A"]) == 1.0
    assert one_way_turnover(["A"], ["A"]) == 0.0
    assert one_way_turnover(["A", "B"], ["A", "C"]) == 0.5
    assert one_way_turnover(["A"], []) == 0.0


# ───────────── #18 ext 分区 schema 与 #24 config ─────────────

def test_18_market_partition_has_no_date_column(tmp_path):
    """market 级分区列集恒为 {gate, allow}；日期只在分区名里，不得写进文件。"""
    import polars as pl
    from r8_gate_ext import write_partition

    p = write_partition(tmp_path, "2026-12-11", 1.0)
    df = pl.read_parquet(p)
    assert set(df.columns) == {"gate", "allow"}, df.columns
    assert df["gate"][0] == 1.0
    assert df["allow"][0] == "y"
    assert p.parent.name == "date=2026-12-11"


def test_18b_allow_encoding_is_monotone():
    """allow='y' 当且仅当 gate>=0.999（0.3 档不允许开新仓，这是 R8 的设计）。"""
    import tempfile

    import polars as pl
    from r8_gate_ext import write_partition

    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        for g, expect in ((0.0, "n"), (0.3, "n"), (0.999, "y"), (1.0, "y")):
            p = write_partition(root / f"g{g}", "2026-12-11", g)
            assert pl.read_parquet(p)["allow"][0] == expect, g


def test_24_ext_config_declares_all_fields():
    """market 级 ext 表缺 config.json 时 TSP 会静默忽略该列。"""
    from r8_gate_ext import gate_config

    cfg = gate_config()
    assert cfg["market_level"] is True
    assert cfg["mode"] == "timeseries"
    assert {f["name"] for f in cfg["fields"]} == {"gate", "allow"}
    assert all(f["dtype"] in {"float", "string"} for f in cfg["fields"])


# ───────────── 权重归一（#15 的伴生契约） ─────────────

def test_weights_always_normalized():
    """逆波动权重之和恒为 1（非空时），且非负、有限。"""
    from r8_orders import _norm_weights

    for _ in range(200):
        n = int(rng.integers(1, 60))
        v = rng.uniform(0.1, 5.0, size=n)
        w = _norm_weights(v, n)
        assert w.shape == (n,)
        assert np.all(w >= 0) and np.all(np.isfinite(w))
        assert abs(w.sum() - 1.0) < 1e-12, w.sum()


def test_weights_fallback_on_degenerate_input():
    """非有限 / 全零 / 长度不符 ⇒ 退回等权，绝不产出 NaN。"""
    from r8_orders import _norm_weights

    assert abs(_norm_weights([np.nan] * 4, 4).sum() - 1.0) < 1e-12
    assert abs(_norm_weights([0.0] * 5, 5).sum() - 1.0) < 1e-12
    w = _norm_weights([1.0, 2.0], 7)
    assert abs(w.sum() - 1.0) < 1e-12
    assert np.allclose(w, 1.0 / 7)


def test_weights_with_partial_nan_still_finite():
    """部分 NaN 用中位数填补后仍必须归一化到 1。"""
    from r8_orders import _norm_weights

    v = np.array([1.0, np.nan, 3.0, np.inf, 2.0])
    w = _norm_weights(v, 5)
    assert np.all(np.isfinite(w))
    assert abs(w.sum() - 1.0) < 1e-12
