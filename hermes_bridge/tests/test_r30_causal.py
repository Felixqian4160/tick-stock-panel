# ruff: noqa: E741, N812, RUF059
"""R30 因果性（purge / embargo）回归测试。

背景
----
扩大回测范围把轴从 1927 天扩到 4122 天（2010-2026）。轴一长，最容易出的错是
「窗口边界的未来信息」——比如 trailing IC 的窗口右端多取一天，就等于用到了
t 之后才实现的 20 日前瞻收益。

因此这里锁三条不变量：
1. `trail_abs_ic` 的 trail[t] 只依赖 ic 的 [t-lag-l, t-lag) 行；
   **把 t-lag 之后的行任意污染，trail[:t] 必须逐位不变**。
2. n_valid 只数「真正算出 IC」的天数，NaN 不计入 —— 否则「没有 IC 历史」
   会被当成 IC=0 的因子参与平均（暖机期会被等权兜底污染）。
3. 暖机门槛必须真的拦住早期打分：产出文件的第一个有分数日不得早于 l+lag。
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "scripts"))

import r30_build_score_ext as B  # noqa: E402

OUT = HERE / "out"


def test_trail_abs_ic_ignores_future_rows():
    """核心因果不变量：污染 t-lag 及以后的行，trail[:t] 必须完全不变。"""
    rng = np.random.default_rng(42)
    ny, nf, lag, l = 80, 5, 21, 20
    ic = rng.normal(0, 0.05, size=(ny, nf))
    trail_a, nv_a = B.trail_abs_ic(ic, l, lag)

    poisoned = ic.copy()
    t = 60
    poisoned[t - lag:] = 99.0          # 把 t-lag 之后全部污染
    trail_b, nv_b = B.trail_abs_ic(poisoned, l, lag)

    assert np.allclose(trail_a[:t], trail_b[:t], equal_nan=True), \
        "trail[:t] 依赖了 t-lag 之后的数据 = 前视"
    assert not np.allclose(trail_a[t:], trail_b[t:], equal_nan=True), \
        "污染没生效，用例无效"


def test_trail_abs_ic_counts_only_valid_ic_days():
    """nv 按因子只数有限值；全 NaN 的一天不得算作有效 IC。"""
    ny, nf, lag, l = 40, 3, 5, 10
    ic = np.ones((ny, nf), dtype="float64")
    ic[::3] = np.nan                  # 每 3 天有一天全空
    trail, nv = B.trail_abs_ic(ic, l, lag)
    assert nv.shape == (ny, nf), "nv 必须是 (交易日 × 因子)"
    assert nv[20].max() < l, "NaN 天被算进了有效 IC"
    assert nv[20].min() > 0
    # 分母应为有效天数而不是窗口长度：IC 全为 1，所以 trail 应为 1（不是 0.67）
    assert np.allclose(trail[20][nv[20] > 0], 1.0, atol=1e-6)


def test_trail_abs_ic_zero_when_no_history():
    """t <= lag 时不得产出 trail（没有可用历史）。"""
    ic = np.ones((30, 2))
    trail, nv = B.trail_abs_ic(ic, 10, 21)
    assert np.all(np.isnan(trail[:22]))
    assert nv[:22].max() == 0


def test_produced_score_respects_warmup():
    """产出文件的第一个有分数日不得早于 l+lag（否则暖机门槛没生效）。"""
    p = OUT / "_score_icw_ext.npy"
    m = OUT / "_score_icw_ext.meta.json"
    if not (p.is_file() and m.is_file()):
        pytest.skip("扩展分数尚未生成")
    import json

    meta = json.loads(m.read_text(encoding="utf-8"))
    score = np.load(p, mmap_mode="r")
    fin = np.isfinite(score).sum(axis=1)
    first = int(np.flatnonzero(fin > 0)[0])
    need = int(meta.get("min_ic_days") or meta["l"]) + int(meta["lag"])
    assert first >= need, f"首个有分数日在第 {first} 天，早于暖机门槛 {need} 天"


def test_produced_score_covers_multiple_market_states():
    """扩展轴必须真的覆盖更多市场状态：至少包含 2010-2018 的年份。"""
    p = OUT / "_score_icw_ext.npy"
    if not p.is_file():
        pytest.skip("扩展分数尚未生成")
    dates = np.load(OUT / "_cache_dates_ext.npy", allow_pickle=True)
    years = {str(d)[:4] for d in dates}
    for y in ("2010", "2015", "2018", "2019", "2026"):
        assert y in years, f"扩展轴缺 {y}"


def test_warmup_gate_must_be_per_factor_not_min():
    """已确认 bug 的回归：门槛若对全体因子取 `.min()`，一个永远算不出 IC 的
    因子会把整条轴拦死（实测 score_finite_frac=0.0）。

    这里用一个「第 0 列永远 NaN」的矩阵复现：按因子的合格数为 >0，而取最小值 = 0。
    """
    ny, nf, lag, l = 60, 4, 5, 10
    ic = np.full((ny, nf), 0.05)
    ic[:, 0] = np.nan            # 永远算不出 IC 的因子
    _, nv = B.trail_abs_ic(ic, l, lag)
    per_factor_ok = int((nv[30] >= 5).sum())
    assert per_factor_ok == nf - 1, "按因子判应剩 3 个合格"
    assert int(nv[30].min()) == 0, "取最小会得到 0 → 整条轴被拦死（旧 bug）"


def test_ladder_must_be_lagged():
    """已确认 bug 的回归：闸门信号必须滞后 1 日，否则是「看当天收盘决定当天仓位」。

    构造完美预知信号 v[i] = (ret[i] > 0)，即「今天的涨跌」。
      - 不滞后：等于事后知道当天涨跌再决定持仓 → 回测会给出荒谬的高收益
      - 滞后后：用的是昨天的涨跌，与今天的收益无因果关系 → 收益回到噪声水平
    """
    import numpy as np
    import r29_candidates as R

    rng = np.random.default_rng(7)
    ny = 500
    ret = rng.normal(0, 0.02, size=(ny, 5))
    vol = np.full((ny, 5), 0.02)
    score = rng.normal(size=(ny, 5))

    peek = (ret.mean(axis=1) > 0).astype(float)   # 完美预知当天涨跌

    leak = R.exposure_from_ladder(peek, 0.5, 0.5)   # 不滞后（bug 版）
    causal = R.causal_ladder(peek, 0.5, 0.5)        # 滞后 1 日

    def cagr(e):
        d = R.simulate(ret, score, vol, 0, 20, 3, "equal", e, 1.0)
        return R.metrics_from_daily(d)["cagr"]

    assert cagr(leak) > 3 * max(cagr(causal), 1e-9) or cagr(leak) > 1.0, \
        "前视版本应显著更高；用例没复现出前视效应"
    assert causal[0] == 0.0, "滞后版首日必须为空仓"
    assert np.array_equal(causal[1:], R.exposure_from_ladder(peek, 0.5, 0.5)[:-1]), \
        "causal_ladder 必须是逐位右移 1 日"


def test_exposure_change_costs_are_charged():
    """暴露每天变化必须收费，否则闸门等于免费调仓（高估收益）。"""
    import r29_candidates as R

    rng = np.random.default_rng(11)
    ny, ns = 200, 6
    ret = rng.normal(0.001, 0.01, size=(ny, ns))
    vol = np.full((ny, ns), 0.01)
    score = rng.normal(size=(ny, ns))

    flat = np.ones(ny)
    d_flat = R.simulate(ret, score, vol, 0, 20, 3, "equal", flat, 1.0)
    # 同样的满仓，但用「隔天 0/1 切换」的暴露：收益应更低（被收调仓费）
    flip = np.where(np.arange(ny) % 2 == 0, 1.0, 0.0)
    d_flip = R.simulate(ret, score, vol, 0, 20, 3, "equal", flip, 1.0)
    assert d_flip.sum() < d_flat.sum(), "暴露变动没有收费"


def test_exposure_cost_not_charged_when_flat():
    """已确认 bug 的回归：空仓日不得收暴露变动成本。

    分数全 NaN 时策略全程空仓，收益序列必须恒为 0；
    若成本按 |Δe| 无条件扣，会在「没有仓位可交易」的日子里凭空造出负收益
    （实测：分数尚未生成的年份出现 −0.5%/年的成本噪声）。
    """
    import numpy as np
    import r29_candidates as R

    ny, ns = 200, 5
    ret = np.random.default_rng(3).normal(0.0005, 0.01, size=(ny, ns))
    vol = np.full((ny, ns), 0.01)
    score = np.full((ny, ns), np.nan)          # 全程无信号 → 全程空仓
    expo = np.where(np.arange(ny) % 3 == 0, 1.0, 0.0)   # 闸门来回跳

    d = R.simulate(ret, score, vol, 0, 20, 3, "equal", expo, 1.0)
    assert np.allclose(d, 0.0), f"空仓日被收了调仓费：min={d.min()}"
