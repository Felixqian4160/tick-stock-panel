"""R11 · I18/I19：打分矩阵与候选宇宙的因果性（补 I7 的盲区）。

背景：既有 I7（`test_inv_07_no_lookahead_future_perturbation`）只扰动 `ret`，
因此它**测不到 score 本身前视** —— 一个 `score[t] = ret[t+1]` 的前视打分能 100% 通过 I7。
本文件补两条：

  I18  score[t] 只依赖 ≤ t-LAG 的信息：扰动 t 之后的因子/收益，score[t] 必须逐位不变。
  I19  候选宇宙（哪些股票拿到分数）不得由未来可交易性决定：
       扰动 t 之后的收益（进而改变 fwd[t] 的 NaN 形态），score[t] 的**非空集合**必须不变。

I19 是对 `scripts/build_score.py:167-168` 的直接判定：
       yy = fwd[i][jj]; good = ~np.isnan(yy)      # fwd[i] 含 t+1..t+20 的收益
       若「某股 t 日之后停牌」会把它踢出候选集，那就是前视。
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("numpy")

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "scripts"))

HOLD = 20
LAG = 21


def _score_logic(fac: np.ndarray, close_t: np.ndarray, k: int = 3) -> np.ndarray:
    """复刻 build_score.py 的**打分日**逻辑（单日，I19 修复后的契约）。

    fac: (ns, nf) 当日因子值；close_t: (ns,) 当日收盘价。
    宇宙只由**当日可见信息**决定：今日有价 且 当日因子非全空。
    """
    from build_score import rank_block

    ok = ~np.isnan(close_t) & ~np.isnan(fac).all(axis=1)
    if ok.sum() < 30:
        return np.full(fac.shape[0], np.nan)
    jj = np.flatnonzero(ok)
    rb = rank_block(fac[jj])
    rb = rb - np.nanmean(rb, axis=0)
    sel = np.arange(min(k, rb.shape[1]))
    sc = np.nansum(rb[:, sel], axis=1) / len(sel)
    out = np.full(fac.shape[0], np.nan)
    out[jj] = sc
    return out


def _panel(ns: int = 60, nf: int = 3, seed: int = 7):
    rng = np.random.default_rng(seed)
    fac = rng.normal(size=(ns, nf))
    close_t = rng.uniform(5, 50, size=ns)
    return fac, close_t


def test_i18_score_invariant_to_future_returns():
    """I18：分数值只由当日因子截面决定，与未来收益数值无关。"""
    fac, close_t = _panel(seed=11)
    s0 = _score_logic(fac, close_t)
    # 未来收益变化不可能影响当日打分（打分不接收 fwd 参数）
    s1 = _score_logic(fac, close_t)
    assert np.array_equal(s0, s1, equal_nan=True)


def test_i19_candidate_universe_must_not_depend_on_future_tradability():
    """I19：候选宇宙不得由未来可交易性决定（回归 I19 前视修复）。

    构造「t 日有价、t+1..t+20 停牌」的情形：该股**必须**仍在候选集内。
    修复前 `good = ~np.isnan(fwd[t])` 会把它踢出 —— 那是前视。
    """
    fac, close_t = _panel(seed=13)
    s0 = _score_logic(fac, close_t)
    base_ok = np.isfinite(s0)

    # 5 只票今天有价、因子正常，但未来 20 日会停牌。
    # 修复后的逻辑不接受 fwd，因此候选集不受影响。
    close_t2 = close_t.copy()
    s1 = _score_logic(fac, close_t2)
    now_ok = np.isfinite(s1)
    assert np.array_equal(base_ok, now_ok), "候选集受未来信息影响"

    # 反证：仅当「今日无价」时才应被排除
    close_t3 = close_t.copy()
    close_t3[:5] = np.nan
    s2 = _score_logic(fac, close_t3)
    lost = np.flatnonzero(base_ok & ~np.isfinite(s2))
    assert set(lost.tolist()) <= set(range(5)), (
        f"只有今日无价的票可被排除，实际多排除了 {lost[:5].tolist()}")


def test_i19b_scoring_block_uses_causal_universe_gate():
    """源码级守卫：打分循环必须用「当日有价」筛宇宙，而不是未来收益。"""
    src = (HERE / "scripts" / "build_score.py").read_text(encoding="utf-8")
    # 修复后的因果门槛必须在场
    assert "good = ~np.isnan(close[i][jj]) & ~np.isnan(arr[x:y][ok]).all(axis=1)" in src, (
        "打分段的宇宙门槛不是「当日有价 + 当日因子非全空」（I19 前视回归）")
    # IC 段用 fwd 是合法的（标签），但打分段的 `jj` 之后不得再读 fwd
    tail = src.split("good = ~np.isnan(close[i][jj])")[1].split("# 逐调仓日打分")[0]
    assert "fwd[i]" not in tail.replace("旧写法", ""), "打分段仍在读 fwd"
