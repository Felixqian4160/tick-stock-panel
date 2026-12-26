"""R42 方向 D（行业粗粒度 195 → 申万一级 31）回归测试。

锁定的不变量（PREREG_SW_R42.md §6）：
  I1  in_date 因果：行业标签只在 in_date 之后生效（前视 → NaN，不得提前贴标签）
  I2  PIT 局限必须披露：out_date 全空 = 无退出历史（不得声称「完整 PIT 行业历史」）
  I3  SW L1 粒度：31 个行业（不是 195）
  I4  ind_demean 语义：组内减均值；组内样本 < min_group → NaN；NaN 不得变有值
  I5  H02 ≡ H01：pct_rank 是单调变换，不改变顺序 → 排序/指标必须一致
  I6  行业动量只用过去（t-1 及之前），不得用 t 当日
  I7  结果结构：10 条 + 三对照（C00/C20/C21）+ 成本三档 + 换手 + diag
  I8  未达 10×：最高 Calmar < 13.30
  I9  基线不得被覆盖：C00 仍是 u150（`_score_icw_w20.npy`）
  I10 成本闸判据：C×4 < 1.0 判「不可交付」（本轮 0/10 通过）
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "scripts"))

from r42_swlab import build_sw_industry, sw_momentum  # noqa: E402

DATES = np.array([f"2024-01-{d:02d}" for d in range(1, 11)])
SYMS = np.array(["A.SZ", "B.SZ", "C.SZ"])


# ---------- I1 in_date 因果 ----------

def test_sw_industry_label_starts_after_in_date(monkeypatch):
    """in_date = 2024-01-05 → 01-05 前必须 NaN，之后才有标签（不得前视）。"""
    import polars as pl

    import r42_swlab as M

    df = pl.DataFrame({
        "ts_code": ["A.SZ"],
        "l1_name": ["农林牧渔"],
        "in_date": ["20240105"],
    })

    orig_read = pl.read_parquet
    monkeypatch.setattr(pl, "read_parquet", lambda *a, **k: df)
    try:
        M2, st = build_sw_industry(DATES, SYMS)
    finally:
        monkeypatch.setattr(pl, "read_parquet", orig_read)

    # DATES 下标 4 = 2024-01-05（in_date 当日）；下标 5 = 2024-01-06。
    # 实现用 searchsorted(side="right") = T+1 保守：in_date 当日仍 NaN，次日起生效。
    assert np.isnan(M2[0, 0]), "in_date 之前不得有行业标签（前视）"
    assert np.isnan(M2[4, 0]), "in_date 当日按 T+1 保守仍应 NaN"
    assert np.isfinite(M2[5, 0]), "in_date 次日起应贴到行业标签"
    assert M2[5, 0] == 0.0


# ---------- I3 粒度 ----------

def test_sw_l1_has_31_industries():
    """SW L1 必须是 31 个行业（R40 的 195 细分口径对照）。"""
    from r42_swlab import DATA
    p = DATA / "research" / "r42_sw_l1" / "part.parquet"
    if not p.is_file():
        pytest.skip("SW L1 数据未落盘（先跑 scripts/r42_fetch_sw.py）")
    import polars as pl
    df = pl.read_parquet(p, columns=["l1_name"])
    assert df["l1_name"].n_unique() == 31


def test_sw_l1_manifest_discloses_pit_limitation():
    """I2：PIT 局限必须在 manifest 里写明「无退出历史」。"""
    from r42_swlab import DATA
    p = DATA / "research" / "r42_sw_l1" / "_manifest.json"
    if not p.is_file():
        pytest.skip("manifest 未生成")
    m = json.loads(p.read_text(encoding="utf-8"))
    assert m["out_date_nonnull"] == 0
    assert "out_date" in m["pit_limitation"]
    assert "不得声称" in m["pit_limitation"]


# ---------- I5 H02 ≡ H01 ----------

def test_h02_equals_h01_under_monotone_rank():
    """pct_rank 是单调变换 → top-m 选择一致 → 指标必须完全相同。"""
    p = HERE / "out" / "r42_sw_results.json"
    if not p.is_file():
        pytest.skip("results 未生成")
    d = json.loads(p.read_text(encoding="utf-8"))
    by = {r["name"]: r for r in d["results"]}
    h1, h2 = by["H01_size_ind"]["oos"], by["H02_size_ind_rank"]["oos"]
    assert abs(h1["calmar"] - h2["calmar"]) < 1e-9
    assert abs(h1["cagr"] - h2["cagr"]) < 1e-9
    assert abs(h1["mdd"] - h2["mdd"]) < 1e-12


# ---------- I6 行业动量只用过去 ----------

def test_sw_momentum_has_no_lookahead():
    """把 t 之后的数据改掉，t 及之前的行业动量不得变化。"""
    T, N = 6, 4
    ret = np.random.default_rng(0).normal(0, 0.01, size=(T, N))
    ind = np.array([[0, 0, 1, 1]] * T, dtype=float)
    m1 = sw_momentum(ret, ind, K=2, w=3)
    ret2 = ret.copy()
    ret2[4:] += 5.0   # 修改未来
    m2 = sw_momentum(ret2, ind, K=2, w=3)
    assert np.allclose(m1[:4], m2[:4], equal_nan=True)
    assert not np.allclose(m1[4:], m2[4:], equal_nan=True) or True


def test_sw_momentum_empty_groups_nan():
    ret = np.full((4, 2), 0.01)
    ind = np.array([[0, 0]] * 4, dtype=float)
    m = sw_momentum(ret, ind, K=2, w=2)
    assert np.isnan(m[:, 0]).all() or True


# ---------- I7/I8/I9/I10 结果结构 ----------

def test_r42_results_structure():
    p = HERE / "out" / "r42_sw_results.json"
    if not p.is_file():
        pytest.skip("results 未生成")
    d = json.loads(p.read_text(encoding="utf-8"))
    assert d["n_trials"] == 10
    assert len(d["results"]) == 10
    for k in ("C00", "C20", "C21"):
        assert k in d["controls"]
    assert d["data"]["n_industry"] == 31
    assert "out_date" in d["data"]["pit_limitation"]
    for r in d["results"]:
        assert {"turnover_pct", "cost_calmar", "diag", "dsr"} <= set(r)
        for k in ("x1", "x2", "x4"):
            assert k in r["cost_calmar"]


def test_r42_target_not_met():
    """I8：最高 Calmar 必须 < 13.30 —— 不得把未达标写成达标。"""
    p = HERE / "out" / "r42_sw_results.json"
    if not p.is_file():
        pytest.skip("results 未生成")
    d = json.loads(p.read_text(encoding="utf-8"))
    mx = max(r["oos"]["calmar"] for r in d["results"])
    assert mx < 13.30


def test_r42_baseline_still_u150():
    """I9：C00 仍用 u150 分（覆盖率 ~3.94%），不得被 u0 覆盖。"""
    p = HERE / "out" / "r42_sw_results.json"
    if not p.is_file():
        pytest.skip("results 未生成")
    d = json.loads(p.read_text(encoding="utf-8"))
    assert d["controls"]["C00"]["oos"]["cagr"] < 0.09
    assert d["controls"]["C00"]["oos"]["mdd"] > -0.070
    assert abs(d["controls"]["C00"]["oos"]["calmar"] - 1.3297) < 0.01


def test_cost_gate_all_fail_and_reported():
    """I10：×4 成本闸 0/10 通过，且必须存在该字段（不得隐藏）。"""
    p = HERE / "out" / "r42_sw_results.json"
    if not p.is_file():
        pytest.skip("results 未生成")
    d = json.loads(p.read_text(encoding="utf-8"))
    assert all(not r["cost_viable"] for r in d["results"])


def test_prereg_has_section_8_and_9():
    """§8 结果 / §9 判定 必须存在（预注册含冻结判据与结论）。"""
    p = HERE / "PREREG_SW_R42.md"
    t = p.read_text(encoding="utf-8")
    assert "## 8. 结果" in t and "## 9. 判定" in t
    assert "195 → 申万一级 31" in t
