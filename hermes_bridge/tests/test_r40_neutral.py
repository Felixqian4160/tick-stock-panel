# ruff: noqa: N803, N806
"""R40 行业中性化与结构风险变换 —— 回归测试。

锁定的不变量（PREREG_NEUTRAL_R40.md §7）：
  I1  行业 PIT：报告日 T+1 生效，报告日当天不可见（防前视）
  I2  行业标签随时间变化 → 用最新快照回填是前视（反例）
  I3  组内样本 < MIN_GROUP → NaN，不得用组均值/0 填充
  I4  std = 0（组内全同分或单只）→ zscore 必须 NaN，不得除零得 inf
  I5  ind_rank 落在 (0,1]，且组内单调
  I6  行业动量只用 t-1 及之前（当日收益不得进入当日动量）
  I7  结果结构：10 条 + C01 对照必须存在（否则归因闸失效）
  I8  必须报「候选中位数」诊断，否则无法区分信号无效与候选池塌缩
  I9  未达 10×：任何候选 Calmar < 13.30（不得把未达标写成达标）
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import polars as pl
import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "scripts"))

from r40_neutral_lab import (  # noqa: E402
    MIN_GROUP,
    broadcast_industry,
    ind_demean,
    ind_mean_series,
    ind_rank,
    ind_zscore,
    industry_momentum,
)

DATES = np.array([f"2024-01-{d:02d}" for d in range(1, 11)])
SYMS = np.array(["A.SZ", "B.SZ", "C.SZ", "D.SZ"])


def _mat(cols: dict[str, list[float]], T: int = len(DATES)) -> np.ndarray:
    M = np.full((T, len(SYMS)), np.nan)
    for j, s in enumerate(SYMS):
        if s in cols:
            M[:, j] = cols[s]
    return M


# ---------- I3 组内样本 < MIN_GROUP → NaN ----------

def test_group_below_min_is_nan():
    """A/B 同行业（2 只 < MIN_GROUP=3）→ demean 必须 NaN，不得用组均值填充。"""
    score = _mat({"A.SZ": [1.0] * 10, "B.SZ": [3.0] * 10})
    ind = np.tile(np.array([0.0, 0.0, np.nan, np.nan]), (10, 1))
    out = ind_demean(score, ind, K=2)
    assert np.isnan(out).all(), "组内只有 2 只（< MIN_GROUP）必须全 NaN"


def test_group_at_min_works():
    """恰好 MIN_GROUP 只 → 允许计算，且均值为 0。"""
    cols = {"A.SZ": [1.0] * 10, "B.SZ": [2.0] * 10, "C.SZ": [3.0] * 10}
    score = _mat(cols)
    ind = np.tile(np.array([0.0, 0.0, 0.0, np.nan]), (10, 1))
    out = ind_demean(score, ind, K=1)
    assert np.isfinite(out[:, :3]).all()
    assert np.allclose(out[:, :3], [[-1.0, 0.0, 1.0]] * 10)


def test_demean_does_not_create_values_outside_universe():
    """宇宙一致性：原分 NaN 处，demean 结果必须仍是 NaN。"""
    cols = {"A.SZ": [1.0] * 10, "B.SZ": [2.0] * 10, "C.SZ": [3.0] * 10}
    score = _mat(cols)
    ind = np.tile(np.array([0.0, 0.0, 0.0, 0.0]), (10, 1))
    out = ind_demean(score, ind, K=1)
    assert np.isnan(out[:, 3]).all(), "原分 NaN 不得被补值"


# ---------- I4 std=0 → NaN ----------

def test_zscore_zero_std_is_nan_not_inf():
    """组内全同分 → std=0 → zscore 必须 NaN，不得 inf。"""
    cols = {"A.SZ": [2.0] * 10, "B.SZ": [2.0] * 10, "C.SZ": [2.0] * 10}
    score = _mat(cols)
    ind = np.tile(np.array([0.0, 0.0, 0.0, np.nan]), (10, 1))
    out = ind_zscore(score, ind, K=1)
    assert not np.isinf(out).any(), "std=0 不得产生 inf"
    assert np.isnan(out[:, :3]).all()


def test_zscore_normal_case():
    cols = {"A.SZ": [0.0] * 10, "B.SZ": [1.0] * 10, "C.SZ": [2.0] * 10}
    score = _mat(cols)
    ind = np.tile(np.array([0.0, 0.0, 0.0, np.nan]), (10, 1))
    out = ind_zscore(score, ind, K=1)
    m, s = 1.0, np.std([0.0, 1.0, 2.0])
    assert np.allclose(out[0, :3], [(0 - m) / s, 0.0, (2 - m) / s])


# ---------- I5 ind_rank ----------

def test_ind_rank_in_unit_interval_and_monotone():
    cols = {"A.SZ": [1.0] * 10, "B.SZ": [2.0] * 10, "C.SZ": [3.0] * 10}
    score = _mat(cols)
    ind = np.tile(np.array([0.0, 0.0, 0.0, np.nan]), (10, 1))
    out = ind_rank(score, ind)
    r = out[0, :3]
    assert np.all(np.isfinite(r))
    assert (r > 0).all() and (r <= 1).all(), "rank 必须落在 (0,1]"
    assert r[0] < r[1] < r[2], "组内必须随分数单调"
    assert np.isnan(out[:, 3]).all()


def test_ind_rank_single_stock_group_is_nan():
    """单只成组（< MIN_GROUP）→ NaN，避免「自己排第一」的假信号。"""
    score = _mat({"A.SZ": [1.0] * 10, "B.SZ": [2.0] * 10})
    ind = np.tile(np.array([0.0, 1.0, np.nan, np.nan]), (10, 1))
    out = ind_rank(score, ind)
    assert np.isnan(out[:, 0]).all() and np.isnan(out[:, 1]).all()


# ---------- I6 行业动量只用 t-1 及之前 ----------

def test_industry_momentum_excludes_same_day():
    """t 日收益不得进入 t 日动量：构造 t=5 的巨大收益，动量在 t=5 不应跳变。"""
    T = 12
    ret = np.zeros((T, 3))
    ind = np.tile(np.array([0.0, 0.0, 0.0]), (T, 1))
    ret[5, :] = 10.0          # t=5 当日暴涨
    mom = industry_momentum(ret, ind, K=1, w=5)
    assert abs(mom[5, 0]) < 1e-12, "当日收益进入了当日动量 → 前视"
    assert abs(mom[6, 0] - 10.0 / 5) < 1e-9, "t=6 应包含 t=5 的收益（除以窗口）"


def test_industry_momentum_leading_window_is_nan():
    ret = np.zeros((12, 3))
    ind = np.tile(np.array([0.0, 0.0, 0.0]), (12, 1))
    mom = industry_momentum(ret, ind, K=1, w=5)
    assert np.isnan(mom[0, 0]), "t=0 无历史 → NaN"


# ---------- broadcast ----------

def test_broadcast_uses_current_day_labels():
    """广播必须用当日行业标签：同一 panel 值在不同日的标签下应映射到不同列。"""
    panel = np.array([[1.0, 7.0], [2.0, 8.0]])
    ind = np.array([[0.0, np.nan], [1.0, 0.0]])
    out = broadcast_industry(panel, ind)
    assert out[0, 0] == 1.0 and np.isnan(out[0, 1])
    assert out[1, 0] == 8.0 and out[1, 1] == 2.0, "第 2 天必须用第 2 天的标签（行业 1 / 行业 0）"


def test_ind_mean_series_basic():
    mat = np.array([[1.0, 3.0, np.nan], [2.0, 4.0, 6.0]])
    ind = np.array([[0.0, 0.0, np.nan], [0.0, 0.0, 0.0]])
    out = ind_mean_series(mat, ind, K=1)
    assert out[0, 0] == pytest.approx(2.0)
    assert out[1, 0] == pytest.approx(4.0)


# ---------- I1/I2 PIT 反例（用真实数据） ----------

def test_pit_industry_matrix_no_lookahead():
    """真实数据：独立重算校验——t 日的行业必须等于「发布日 < dates[t] 的最近一份研报」的行业。

    注意：不能断言「第一天无标签」——研报从 2017 年起，2019 年首日已有历史研报，
    有标签是**正确**的（那才是 PIT）。必须逐格与独立重算对拍。
    """
    p = HERE.parent / "data" / "research" / "r39_analyst" / "part.parquet"
    if not p.is_file():
        pytest.skip("缺 r39_analyst 数据")
    from r40_neutral_lab import build_industry_matrix
    dates = np.load(HERE / "out" / "_cache_dates.npy").astype(str)[:300]
    syms = np.load(HERE / "out" / "_cache_symbols.npy").astype(str)[:60]
    M, stats = build_industry_matrix(dates, syms)
    assert M.shape == (len(dates), len(syms))
    assert stats["n_industry"] > 0

    df = pl.read_parquet(p).filter(pl.col("industry") != "")
    names = sorted(df["industry"].unique().to_list())
    code = {v: k for k, v in enumerate(names)}
    dstr = dates.tolist()
    checked = 0
    for j, s in enumerate(syms.tolist()):
        sub = df.filter(pl.col("symbol") == s).sort("date")
        if sub.height == 0:
            continue
        rep_d = [x[:10] for x in sub["date"].to_list()]
        rep_c = [code[v] for v in sub["industry"].to_list()]
        for t in range(len(dstr)):
            # 独立口径：发布日严格早于 dates[t] 的最近一份
            k = -1
            for q in range(len(rep_d)):
                if rep_d[q] < dstr[t]:
                    k = q
                else:
                    break
            want = rep_c[k] if k >= 0 else np.nan
            got = M[t, j]
            if np.isnan(want):
                assert np.isnan(got), f"{s} t={t}: 无历史研报却给了标签"
            else:
                assert got == want, f"{s} t={t}: 期望 {want} 得到 {got}（PIT 不符）"
            checked += 1
    assert checked > 0


def test_prereg_documents_pit_and_multi_industry():
    t = (HERE / "PREREG_NEUTRAL_R40.md").read_text(encoding="utf-8")
    assert "520/1284" in t, "必须留痕「520 只股票行业标签随时间变化」"
    assert "未验证（候选池塌缩）" in t
    assert "帕累托一致" in t


def test_prereg_sections_frozen_structure():
    t = (HERE / "PREREG_NEUTRAL_R40.md").read_text(encoding="utf-8")
    for sec in ["## 1. 路线假设", "## 2. 数据可得性", "## 3. 宇宙口径",
                "## 4. 派生量", "## 5. 十条假设", "## 6. 判定规则",
                "## 7. 一致性不变量", "## 8. 结果"]:
        assert sec in t, f"预注册缺章节 {sec}"
    for h in [f"H{i:02d}" for i in range(1, 11)]:
        assert h in t, f"缺假设 {h}"
    assert "13.30" in t and "−6.0210%" in t


# ---------- I7/I8/I9 结果结构 ----------

def test_r40_results_structure_and_controls():
    p = HERE / "out" / "r40_neutral_results.json"
    if not p.is_file():
        pytest.skip("等待 r40_neutral_lab.py 产物")
    d = json.loads(p.read_text(encoding="utf-8"))
    assert d["n_trials"] == 10 and len(d["results"]) == 10
    assert "control_C01_universe_only" in d, "缺归因对照 → 归因闸失效"
    assert "oos_calmar_min" in d["baseline"], "基线缺最差 offset → 相位稳健性无法判断"
    assert "oos_calmar_min" in d["control_C01_universe_only"]
    for r in d["results"]:
        assert "diag" in r and "cand_per_day_median" in r["diag"], \
            "缺候选中位诊断 → 无法区分信号无效与候选池塌缩"
        assert "pareto" in r and "pure_diversification" in r["pareto"]
        assert np.isfinite(r["oos"]["calmar"])
        assert np.isfinite(r["attrib_delta_calmar_vs_C01"])


def test_r40_target_not_met():
    p = HERE / "out" / "r40_neutral_results.json"
    if not p.is_file():
        pytest.skip("等待 r40_neutral_lab.py 产物")
    d = json.loads(p.read_text(encoding="utf-8"))
    best = max(r["oos"]["calmar"] for r in d["results"])
    assert best < 13.30, "若真达标，须先补可成交性审计再改判据"


def test_r40_baseline_sparse_pool_documented():
    """基线候选池稀疏（中位 43 < m_pos 50）必须被记录，否则结论会被误读。"""
    p = HERE / "out" / "r40_neutral_results.json"
    if not p.is_file():
        pytest.skip("等待 r40_neutral_lab.py 产物")
    d = json.loads(p.read_text(encoding="utf-8"))
    diag = d["baseline"]["diag"]
    assert diag["cand_per_day_median"] < 50, \
        "基线候选中位 < m_pos 是本轮核心事实；若变了需重写 §8 的解读"
    assert diag["days_below_m_pos"] > 0
    assert MIN_GROUP == 3
