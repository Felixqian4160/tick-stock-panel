"""R11 提速等价性：`wm_cached` 必须与直接重算**逐位一致**。

这条测试是 R11 提速的正确性契约：任何「缓存让审计变快但数字变了」的回归都会在这里红。
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("numpy")

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import audit_r7 as audit


def _fixture(ny: int = 60, ns: int = 30, seed: int = 11):
    rng = np.random.default_rng(seed)
    score = rng.normal(size=(ny, ns))
    score[score < -0.8] = np.nan          # 制造缺失，覆盖 ok.size==0 与 NaN 分支
    vol = np.abs(rng.normal(0.02, 0.01, size=(ny, ns)))
    vol[vol < 1e-6] = np.nan
    return score, vol


@pytest.mark.parametrize("mode", ["invvol", "equal"])
@pytest.mark.parametrize("offset", [0, 1, 3])
def test_wm_cached_equals_direct(mode, offset):
    """缓存命中值必须与直接调用 build_weight_matrix 完全相同（含 NaN 处理路径）。"""
    score, vol = _fixture()
    audit._WM_CACHE.clear()
    w1, cd1 = audit.wm_cached(score, offset, 10, vol, mode)
    w2, cd2 = audit.build_weight_matrix(score, offset, 10, vol, mode)
    assert np.array_equal(w1, w2, equal_nan=True), f"{mode}/o{offset} W 不一致"
    assert np.array_equal(cd1, cd2), f"{mode}/o{offset} cost_days 不一致"


def test_wm_cached_second_call_is_identical():
    """第二次调用（命中缓存）返回的必须与第一次逐位相同，且是同一个对象引用。"""
    score, vol = _fixture(seed=5)
    audit._WM_CACHE.clear()
    w1, cd1 = audit.wm_cached(score, 0, 8, vol, "invvol")
    w2, cd2 = audit.wm_cached(score, 0, 8, vol, "invvol")
    assert w2 is w1 and cd2 is cd1, "命中缓存应复用同一数组"
    assert np.array_equal(w1, w2, equal_nan=True)


def test_wm_cached_distinguishes_mode_and_offset():
    """不同 mode / offset / m_pos 不得串味（缓存键必须区分）。"""
    score, vol = _fixture(seed=7)
    audit._WM_CACHE.clear()
    a, _ = audit.wm_cached(score, 0, 10, vol, "invvol")
    b, _ = audit.wm_cached(score, 0, 10, vol, "equal")
    c, _ = audit.wm_cached(score, 1, 10, vol, "invvol")
    d, _ = audit.wm_cached(score, 0, 20, vol, "invvol")
    assert not np.array_equal(a, b, equal_nan=True), "mode 未区分"
    assert not np.array_equal(a, c, equal_nan=True), "offset 未区分"
    assert not np.array_equal(a, d, equal_nan=True), "m_pos 未区分"


def test_wm_cached_does_not_alias_mutated_input():
    """若传入的是另一个数组对象（即使 id 复用），必须重算而不是命中旧缓存。"""
    score, vol = _fixture(seed=9)
    audit._WM_CACHE.clear()
    w1, _ = audit.wm_cached(score, 0, 10, vol, "invvol")
    score2 = score.copy()
    score2[:] = 0.0                     # 内容不同
    w2, _ = audit.wm_cached(score2, 0, 10, vol, "invvol")
    assert not np.array_equal(w1, w2, equal_nan=True), "内容不同的数组命中了旧缓存"


def test_wm_cached_row_sums_bounded():
    """不变量：每行权重和 ∈ {0} ∪ [0,1]（纯多头、无杠杆）。"""
    score, vol = _fixture(seed=13)
    audit._WM_CACHE.clear()
    w, _ = audit.wm_cached(score, 0, 10, vol, "invvol")
    s = np.nansum(w, axis=1)
    assert (s >= -1e-12).all(), "出现负权重行和"
    assert (s <= 1.0 + 1e-12).all(), "行和 > 1 = 杠杆"
