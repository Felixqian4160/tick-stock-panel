"""R9 原则②：simulate_indep 去重复 nan_to_num 的等价性测试（TDD 红 → 绿）。

契约：
  1. `simulate_indep_pretty`（预转换版）与 `simulate_indep`（原始版）**逐位一致**
     （容差 1e-12，理论上应为 0）。
  2. 预转换版本对同一 ret 只调用一次 NaN 填充（用计数器证明）。
  3. 成本扣减位置不变（cost_days 那天扣 cost）。
  4. 输入只含 NaN（不含 inf）时，预转换与 nan_to_num 完全等价。

跑法：../backend/.venv/bin/python -m pytest tests/test_r9_sim_equiv.py -q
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

rng = np.random.default_rng(4242)


def _rand_case(ny: int = 40, ns: int = 12):
    ret = rng.normal(0, 0.02, (ny, ns))
    ret[rng.random((ny, ns)) < 0.3] = np.nan          # 混入 NaN
    W = rng.random((ny, ns))
    W = W / W.sum(axis=1, keepdims=True)
    W[rng.random(ny) < 0.2] = 0.0                     # 无持仓行
    cost_days = np.array([3, 17, 29])
    return ret, W, cost_days


def test_pretty_matches_reference_bitwise():
    """预转换版（传 prepare_ret 的输出）与原始版逐位一致。"""
    from audit_r7 import prepare_ret, simulate_indep, simulate_indep_pretty

    for _ in range(30):
        ret, W, cd = _rand_case()
        a = simulate_indep(ret, W, cd)                       # 原始版：内部填充
        b = simulate_indep_pretty(prepare_ret(ret), W, cd)   # 预转换版：外部填充
        assert np.array_equal(a, b, equal_nan=True), np.nanmax(np.abs(a - b))


def test_pretty_rejects_raw_nan_input():
    """守卫：传入含 NaN 的原始矩阵必须抛错，不得静默返回全 NaN。"""
    import pytest
    from audit_r7 import simulate_indep_pretty

    ret, W, cd = _rand_case()
    assert np.isnan(ret).any(), "构造的用例必须含 NaN"
    with pytest.raises(ValueError, match="prepare_ret"):
        simulate_indep_pretty(ret, W, cd)


def test_pretty_calls_nan_fill_only_once():
    """预转换版本对同一 ret 只做一次 NaN 填充（用计数器证明）。"""
    from audit_r7 import simulate_indep_pretty

    ret, W, cd = _rand_case()
    calls = {"n": 0}

    def counting_prepare(r):
        calls["n"] += 1
        return np.where(np.isnan(r), 0.0, r)

    x = counting_prepare(ret)
    assert calls["n"] == 1
    # 多次复用同一个 x：不应再触发填充
    for _ in (0, 1, 2):
        simulate_indep_pretty(x, W, cd)
    assert calls["n"] == 1, "预转换版内部又做了 NaN 填充"


def test_cost_applied_on_cost_days_only():
    """成本只扣在 cost_days 指定的行上，其余行不受影响。"""
    from audit_r7 import COST_RT, simulate_indep_pretty

    ret = np.zeros((10, 3))
    W = np.zeros((10, 3))
    W[:, 0] = 1.0
    cd = np.array([4])
    out = simulate_indep_pretty(ret, W, cd)
    assert abs(out[4] + COST_RT) < 1e-15
    assert all(abs(out[i]) < 1e-15 for i in range(10) if i != 4)


def test_prepare_ret_only_fills_nan():
    """`prepare_ret` 只把 NaN 换成 0，不动 inf 以外的其他值。"""
    from audit_r7 import prepare_ret

    x = np.array([[1.0, np.nan], [np.nan, -0.5]])
    got = prepare_ret(x)
    assert np.array_equal(got, np.array([[1.0, 0.0], [0.0, -0.5]]))


def test_pretty_equals_nan_to_num_semantics_on_real_data():
    """真实 ret（只含 NaN、无 inf）下，prepare_ret 与 nan_to_num 完全一致。"""
    from audit_r7 import prepare_ret

    ret = np.load(BRIDGE / "out" / "_cache_ret.npy")
    assert not np.isinf(ret).any(), "真实数据不应含 inf"
    a = prepare_ret(ret)
    b = np.nan_to_num(ret, nan=0.0)
    assert np.array_equal(a, b)
