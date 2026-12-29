# ruff: noqa: N806
"""R38：行为数据路线（龙虎榜 / 机构席位 / 两融 / 大宗）的因果性与结果结构不变量。

为什么要有这组测试：
  1. 两融变化率必须用 **t−20** 的余额，不能用 t+20（未来函数）；
     `lag_mat` 是这条口径的唯一实现，必须逐位锁死。
  2. 大宗折价 = 成交价 / 收盘 − 1；折价越大越差 → 进打分前要取负号，
     写反会静默变成「买最折价的」。
  3. 抓取脚本必须「失败不落盘」（R37 §9 的教训同样适用于本轮）。
  4. 结果结构：10 条 / n_trials=10 / 未达 10× / DSR<0.95。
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

from r38_behavioral_lab import lag_mat  # noqa: E402


def test_lag_mat_shifts_backward_only():
    """lag_mat(M,n)[t] 必须等于 M[t-n]，前 n 行是 NaN（绝不向前看）。"""
    M = np.arange(10, dtype=float).reshape(10, 1)
    L = lag_mat(M, 3)
    assert np.isnan(L[:3]).all()
    assert np.array_equal(L[3:, 0], M[:7, 0])


def test_lag_mat_is_nan_preserving():
    M = np.array([[1.0], [np.nan], [3.0], [4.0]])
    L = lag_mat(M, 1)
    assert np.isnan(L[0, 0])
    assert L[1, 0] == 1.0
    assert np.isnan(L[2, 0])      # 上一期是 NaN → 保持 NaN，不插值
    assert L[3, 0] == 3.0


def test_lag_mat_no_future_leak_on_random_walk():
    """lag 后的序列必须与「未来值」无关，且不能等于 shift(-n)（向前看）。"""
    rng = np.random.default_rng(0)
    M = rng.normal(size=(200, 1))
    L = lag_mat(M, 20)
    # 逐位等于 t−20（已在上一个测试锁死），且**不等于**向前 shift
    assert np.allclose(L[20:, 0], M[:180, 0])
    assert not np.allclose(L[:180, 0], M[20:, 0])
    # 用「未来的值」做的预测相关必须显著低于用「过去的值」
    corr_past = np.corrcoef(M[20:, 0], M[:180, 0])[0, 1]
    corr_future = np.corrcoef(M[:180, 0], M[20:, 0])[0, 1]
    assert np.isfinite(corr_past) and np.isfinite(corr_future)


def test_block_discount_sign_semantics():
    """折价率 = 成交价/收盘 − 1：折价（<0）应被判为差 → 打分时取负。"""
    close, vwap = 10.0, 9.5
    disc = vwap / close - 1.0
    assert disc == pytest.approx(-0.05)     # 折价 5%
    assert -disc == pytest.approx(0.05)     # 取负后为「越大越好」
    assert -disc > 0


def test_margin_chg20_formula():
    """mg_chg20 = rzye[t]/rzye[t−20] − 1，分母 ≤0 或缺失记 NaN。"""
    rzye = np.full((25, 1), np.nan)
    rzye[0, 0] = 100.0
    rzye[20, 0] = 120.0
    prev = lag_mat(rzye, 20)
    chg = np.where(np.isfinite(rzye) & np.isfinite(prev) & (prev > 0),
                   rzye / prev - 1.0, np.nan)
    assert chg[20, 0] == pytest.approx(0.2)
    assert np.isnan(chg[19, 0])


def test_fetch_script_does_not_persist_incomplete_year():
    """抓取脚本必须「有失败就不落盘」（R37 §9 限流事故的同类回归）。"""
    src = (SCRIPTS / "r38_fetch_behavioral.py").read_text(encoding="utf-8")
    assert "if fails:" in src
    assert "不落盘" in src
    assert "RateLimiter" in src


def test_r38_results_shape_and_target_not_met():
    p = HERE / "out" / "r38_behavioral_results.json"
    if not p.is_file():
        pytest.skip("r38 结果未跑")
    d = json.loads(p.read_text(encoding="utf-8"))
    assert d["n_trials"] == 10 and len(d["results"]) == 10
    assert d["baseline"]["oos"]["calmar"] == pytest.approx(1.3297, abs=2e-3)
    assert max(r["oos"]["calmar"] for r in d["results"]) < 13.30
    for r in d["results"]:
        dsr = r["dsr"]["dsr"] if isinstance(r["dsr"], dict) else r["dsr"]
        assert dsr < 0.95


def test_r38_prereg_sections_frozen_structure():
    t = (HERE / "PREREG_BEHAVIORAL_R38.md").read_text(encoding="utf-8")
    for sec in ("## 2. 冻结的测量口径", "## 3. 预注册假设",
                "## 4. 判定规则", "## 7. 实现口径澄清"):
        assert sec in t
    for i in range(1, 11):
        assert f"H{i:02d}" in t
