# ruff: noqa: N806, N812, RUF059
"""R41 方向 A（全宇宙 + 规模中性前置变换）回归测试。

锁定的不变量（PREREG_FULLU_R41.md §6）：
  I1  口径权威：规模必须用 `factor_values.log_float_mv`，**不得**用 `r35_daily_basic.total_mv`
      （尺度/覆盖不同，59.75% vs 92.53%，阈值不可比 → C11 对照曾因此失效）
  I2  size_universe 语义：u150 应产出与 C00 同量级（每日 ~40 只），不是 0
  I3  成本倍数必须恢复：run_with_cost 结束不得污染模块级 COST_RATE
  I4  换手计量：相邻 top-m 重叠率 → turnover；sticky=1.0 时 held ≡ top(m)
  I5  宇宙一致性：中性化不得把 NaN 变成有值
  I6  size_gate：剔除市值最大的 frac 比例
  I7  结果结构：10 条 + 三个对照（C10/C11/C12）+ 成本三档 + 换手 + diag
  I8  未达 10×：最高 Calmar < 13.30（不得把未达标写成达标）
  I9  基线不得被覆盖：C00 仍用 `_score_icw_w20.npy`（u150），不是 u0
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "scripts"))

import r29_candidates as R29  # noqa: E402
from r41_fullu_lab import (  # noqa: E402
    load_log_float_mv,
    run_with_cost,
    size_gate,
    size_universe,
    turnover,
)

DATES = np.array([f"2024-01-{d:02d}" for d in range(1, 11)])
SYMS = np.array(["A.SZ", "B.SZ", "C.SZ", "D.SZ", "E.SZ"])


# ---------- I3 成本倍数恢复 ----------

def test_run_with_cost_restores_module_cost_rate():
    """跑完任意倍数后，模块级 COST_RATE 必须回到原值（否则污染后续调用）。"""
    before = R29.COST_RATE
    ret = np.zeros((12, 5))
    score = np.tile(np.arange(5.0), (12, 1))
    vol = np.full((12, 5), 0.2)
    exposure = np.ones(12)
    run_with_cost({"name": "t", "desc": "t", "score": score, "exposure": exposure},
                  {"ret": ret, "dates": np.arange(12).astype(str)}, vol, 4.0)
    assert before == R29.COST_RATE, f"COST_RATE 被污染: {R29.COST_RATE} != {before}"


# ---------- I4 换手 ----------

def test_turnover_zero_when_score_constant():
    """分数恒定 → top-m 每期相同 → 换手 0。"""
    score = np.tile(np.arange(5.0)[::-1], (40, 1))   # 每天同样的排序
    tno, annual = turnover(score, 0, 20, 3)
    assert tno == pytest.approx(0.0), f"恒定分数换手应为 0，得到 {tno}"
    assert annual == pytest.approx(0.0)


def test_turnover_full_when_score_flips():
    """分数每期反转 → top-m 完全换掉 → 换手 1。"""
    T = 60
    score = np.zeros((T, 4))
    for t in range(T):
        # 偶数期取前两，奇数期取后两
        score[t] = np.array([2.0, 1.0, 0.0, -1.0]) if (t // 20) % 2 == 0 else np.array([-1.0, 0.0, 1.0, 2.0])
    tno, annual = turnover(score, 0, 20, 2)
    assert tno > 0.99, f"完全换仓换手应≈1，得到 {tno}"
    assert annual > 0.99


def test_turnover_nan_when_no_score():
    score = np.full((30, 4), np.nan)
    tno, annual = turnover(score, 0, 20, 2)
    assert not np.isfinite(tno)


# ---------- I6 size_gate ----------

def test_size_gate_drops_largest_half():
    """剔除市值最大 50%：保留的 log_mv 应 ≤ 中位数。"""
    logmv = np.tile(np.arange(10.0), (6, 1))
    score = np.ones((6, 10))
    out = size_gate(score, logmv, 0.5)
    kept = np.isfinite(out[0])
    assert kept.sum() <= 5, f"应最多保留一半，实际 {kept.sum()}"
    assert np.all(logmv[0][kept] <= np.median(np.arange(10.0)))


def test_size_gate_keeps_all_when_frac_zero():
    logmv = np.tile(np.arange(10.0), (6, 1))
    score = np.ones((6, 10))
    out = size_gate(score, logmv, 0.0)
    assert np.isfinite(out[0]).sum() == 10


# ---------- I2 size_universe 语义（本轮 bug 的直接回归） ----------

def test_size_universe_uses_log_float_mv_scale():
    """u=3 时，在**同尺度**的 log_mv 上应恰好保留 3 只。

    这是 C11 失效的直接回归：用不同尺度的市值序列会把阈值打偏到交集为 0。
    """
    logmv = np.tile(np.array([10.0, 11.0, 12.0, 13.0, 14.0]), (5, 1))
    score = np.tile(np.array([0.5, 0.4, 0.3, 0.2, 0.1]), (5, 1))
    out = size_universe(score, logmv, 3)
    kept = np.isfinite(out[0])
    assert kept.sum() == 3, f"u=3 应保留 3 只，得到 {kept.sum()}"
    assert np.all(logmv[0][kept] <= 12.0)


def test_size_universe_excludes_unscored():
    """没有分数的格子必须保持 NaN（不得因为市值小就凭空有分）。"""
    logmv = np.tile(np.array([10.0, 11.0, 12.0]), (4, 1))
    score = np.full((4, 3), np.nan)
    score[:, 0] = 0.5
    out = size_universe(score, logmv, 3)
    assert np.isfinite(out).sum() == 4, "只有第 0 只有分"


# ---------- I1 口径权威（真实数据） ----------

def test_caliber_log_float_mv_differs_from_total_mv():
    """真实数据：log_float_mv 与 log(total_mv) 覆盖/尺度不同 → 不得混用。"""
    dates = np.load(HERE / "out" / "_cache_dates.npy").astype(str)[:400]
    syms = np.load(HERE / "out" / "_cache_symbols.npy").astype(str)[:80]
    a = load_log_float_mv(dates, syms)
    assert a.shape == (len(dates), len(syms))
    cov = float(np.isfinite(a).mean())
    assert 0.0 < cov < 1.0
    # 覆盖必须明显低于 total_mv（后者 92.53%）——若两者相等，说明又被混用了
    assert cov < 0.85, f"log_float_mv 覆盖 {cov:.3f} 异常，疑似混用 total_mv"


def test_prereg_documents_caliber_bug():
    t = (HERE / "PREREG_FULLU_R41.md").read_text(encoding="utf-8")
    assert "log_float_mv" in t and "口径权威" in t
    assert "92.53" in t and "59.75" in t, "必须留痕两条序列的覆盖差异"
    assert "交集 0" in t or "交集 **0**" in t, "必须留痕 C11 失效证据"


def test_prereg_sections_frozen_structure():
    t = (HERE / "PREREG_FULLU_R41.md").read_text(encoding="utf-8")
    for sec in ["## 1. 本轮要解决的结构性问题", "## 2. 数据与口径", "## 3. 成本口径",
                "## 4. 基线 / 对照 / 十条假设", "## 5. 判定规则", "## 6. 宇宙与不变量",
                "## 8. 结果"]:
        assert sec in t, f"预注册缺章节 {sec}"
    for h in [f"H{i:02d}" for i in range(1, 11)]:
        assert h in t, f"缺假设 {h}"
    assert "13.30" in t and "−6.0210%" in t


# ---------- I7/I8/I9 结果结构 ----------

def test_r41_results_structure():
    p = HERE / "out" / "r41_fullu_results.json"
    if not p.is_file():
        pytest.skip("等待 r41_fullu_lab.py 产物")
    d = json.loads(p.read_text(encoding="utf-8"))
    assert d["n_trials"] == 10 and len(d["results"]) == 10
    for k in ("C00", "C10", "C11", "C12"):
        assert k in d["controls"], f"缺对照 {k}"
    for r in d["results"]:
        assert "cost_calmar" in r and set(r["cost_calmar"]) == {"x1", "x2", "x4"}
        assert "turnover_pct" in r and np.isfinite(r["turnover_pct"])
        assert "diag" in r and "cand_per_day_median" in r["diag"]
        assert "attrib_size_beta" in r and "cost_viable" in r
        assert np.isfinite(r["oos"]["calmar"])


def test_r41_target_not_met():
    p = HERE / "out" / "r41_fullu_results.json"
    if not p.is_file():
        pytest.skip("等待 r41_fullu_lab.py 产物")
    d = json.loads(p.read_text(encoding="utf-8"))
    best = max(r["oos"]["calmar"] for r in d["results"])
    assert best < 13.30, "若真达标，须先补可成交性审计再改判据"


def test_r41_baseline_still_u150():
    """I9：C00 必须仍是 u150 分（覆盖率 3.94%），不得被 u0 分数覆盖。"""
    p = HERE / "out" / "r41_fullu_results.json"
    if not p.is_file():
        pytest.skip("等待 r41_fullu_lab.py 产物")
    d = json.loads(p.read_text(encoding="utf-8"))
    cov = d["controls"]["C00"]["diag"]["score_coverage_pct"]
    assert 3.0 < cov < 5.0, f"C00 覆盖率 {cov}% 不是 u150 口径（应≈3.94%）"
    assert d["controls"]["C00"]["diag"]["cand_per_day_median"] < 50


def test_r41_c11_control_is_valid():
    """I2 回归：C11（全宇宙分 × u150）必须接近 C00，不得是 0 / nan。"""
    p = HERE / "out" / "r41_fullu_results.json"
    if not p.is_file():
        pytest.skip("等待 r41_fullu_lab.py 产物")
    d = json.loads(p.read_text(encoding="utf-8"))
    c11 = d["controls"]["C11"]["oos"]["calmar"]
    assert np.isfinite(c11), "C11 又失效了（nan）"
    assert abs(c11 - 1.330) < 0.30, f"C11 Calmar {c11} 偏离 C00 太远，对照不可信"
