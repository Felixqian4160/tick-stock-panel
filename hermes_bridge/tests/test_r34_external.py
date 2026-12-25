"""R34：外部数据路线的因果对齐与结果结构不变量。

为什么要有这组测试：
  1. 财务 PIT 对齐必须是 `report_date <= date` 的 backward asof，不能取到未来一期
     （取错方向 = 用未来财报选股 = 前视，会凭空造出 alpha）。
  2. PEAD 窗口必须从 report_date 之后第一个交易日算起（`side="right"`），
     从报告日当天算就是「当天用当天才公布的财报」的前视。
  3. 预注册结果必须 10 条、n_trials=10，且最高 OOS Calmar < 10× 基线阈值（13.30）
     —— 验收时「说没达标」要有机器可核对的数字，不能只靠文字。
  4. pct_rank / blend 的 NaN 约定：baseline 为 NaN 的格子，合成后仍为 NaN。

纯逻辑测试（合成小数据），不碰 data/，秒级完成。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parents[1]
SCRIPTS = HERE / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import polars as pl  # noqa: E402

from r34_external_lab import pct_rank  # noqa: E402


def test_pct_rank_ignores_nan_and_handles_all_nan_rows():
    M = np.array([[3.0, 1.0, 2.0, np.nan],
                  [np.nan, np.nan, np.nan, np.nan]])
    r = pct_rank(M)
    assert np.isfinite(r[0, :3]).all()
    assert np.isnan(r[0, 3])
    # 1 < 2 < 3 → 名次 0, 0.5, 1
    assert r[0, 1] == pytest.approx(0.0 + 1e-9)
    assert r[0, 2] == pytest.approx(0.5 + 1e-9)
    assert r[0, 0] == pytest.approx(1.0 + 1e-9)
    # 全 NaN 的行仍全 NaN
    assert np.isnan(r[1]).all()


def test_pct_rank_ties_are_stable_not_crash():
    M = np.array([[1.0, 1.0, 2.0]])
    r = pct_rank(M)
    assert np.isfinite(r).all()
    assert r[0, 2] == r[0].max()


def test_asof_backward_is_causal_and_never_leaks_future_report():
    """join_asof(backward) 只能取 report_date <= date 的最近一条。

    合成：一条 report_date=D-1（roe=10），一条 report_date=D+1（roe=99）→
    在 date=D 必须取到 10，绝不能取到 99。
    """
    panel = pl.DataFrame({
        "symbol": ["X"],
        "date": [__import__("datetime").date(2025, 4, 1)],
    }, schema={"symbol": pl.String, "date": pl.Date})
    fin = pl.DataFrame({
        "symbol": ["X", "X"],
        "f_date": [__import__("datetime").date(2025, 3, 31),
                   __import__("datetime").date(2025, 4, 2)],
        "roe": [10.0, 99.0],
    }, schema={"symbol": pl.String, "f_date": pl.Date, "roe": pl.Float64})
    j = panel.sort(["symbol", "date"]).join_asof(
        fin.sort(["symbol", "f_date"]), left_on="date", right_on="f_date",
        by="symbol", strategy="backward")
    assert j["roe"].to_list() == [10.0]


def test_pead_window_starts_strictly_after_report_date():
    """report_date 当天不得起算（那等于当天用当天才公布的财报）。"""
    import datetime as _dt
    dts = np.array([_dt.date(2025, 4, 1), _dt.date(2025, 4, 2), _dt.date(2025, 4, 3)])
    rd = _dt.date(2025, 4, 2)   # 报告日 = 4-2
    i0 = np.searchsorted(dts, rd, side="right")
    assert i0 == 2              # 从 4-3 起算，不是 4-2


def test_r34_results_shape_and_pre_registered_trial_count():
    p = HERE / "out" / "r34_external_results.json"
    if not p.is_file():
        pytest.skip("r34 结果未跑（out/r34_external_results.json 不存在）")
    d = json.loads(p.read_text(encoding="utf-8"))
    assert d["n_trials"] == 10
    names = [r["name"] for r in d["results"]]
    assert len(names) == 10
    assert all(n.startswith("H") for n in names)
    # 预注册判定：一条都没达到 10× 目标（基线 Calmar 1.330 × 10 = 13.30）
    assert d["baseline"]["oos"]["calmar"] == pytest.approx(1.3297, abs=2e-3)
    assert max(r["oos"]["calmar"] for r in d["results"]) < 13.30
    # DSR 全部 < 0.95（扣除选择偏差后不显著）
    for r in d["results"]:
        dsr = r["dsr"]["dsr"] if isinstance(r["dsr"], dict) else r["dsr"]
        assert dsr < 0.95


def test_r34_prereg_sections_frozen_structure():
    t = (HERE / "PREREG_EXTERNAL_DATA_R34.md").read_text(encoding="utf-8")
    assert "## 3. 预注册假设" in t and "## 4. 判定规则" in t
    assert "## 8. 结果" in t
    for i in range(1, 11):
        assert f"H{i:02d}" in t
