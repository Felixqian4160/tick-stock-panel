# ruff: noqa: B905, N802, N806, RUF007
"""R39 分析师研报路线回归测试。

锁定的不变量（预注册 §6）：
  I1  评级序数映射只认已知取值，空串/未知 → NaN（不得凭名字猜测）
  I2  研报 T+1 生效：报告日当天不可见（防同日盘中泄漏）
  I3  评级均值/机构数/条数窗口内计算正确
  I4  评级上调事件：首份研报不算上调；事件窗口恰好 window 个交易日
  I5  两个「绝对年份 / 快照」字段被排除，且预注册有留痕
  I6  抓取脚本把 KeyError('infoCode') 判为「无研报」而非失败
  I7  结果结构 + 未达 10× 目标（禁止把未达标写成达标）
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np
import polars as pl
import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "scripts"))

from r39_analyst_lab import (  # noqa: E402
    RATING_SCORE,
    rating_ordinal,
    upgrade_event_mat,
    window_features,
)

DATES = np.array([f"2024-01-{d:02d}" for d in range(1, 11)])  # 10 个「交易日」
SYMS = np.array(["A.SZ"])


def _df(rows):
    """rows: [(symbol, 'YYYY-MM-DD', rating_str, inst)]"""
    return pl.DataFrame({
        "symbol": [r[0] for r in rows],
        "d": [r[1] for r in rows],
        "rating": [r[2] for r in rows],
        "inst": [r[3] for r in rows],
    }).with_columns(pl.col("rating").map_elements(rating_ordinal, return_dtype=pl.Float64).alias("r_score"))


# ---------- I1 评级序数 ----------

def test_rating_ordinal_known_values():
    assert RATING_SCORE["买入"] == 2.0
    assert RATING_SCORE["增持"] == 1.0
    assert RATING_SCORE["持有"] == 0.0
    assert RATING_SCORE["中性"] == 0.0
    assert RATING_SCORE["减持"] == -1.0
    assert RATING_SCORE["卖出"] == -2.0


def test_rating_ordinal_unknown_is_nan():
    for bad in ("", None, "强烈推荐", "回避", "   "):
        assert not np.isfinite(rating_ordinal(bad)), f"{bad!r} 必须 NaN"


def test_rating_ordinal_monotone():
    """买入 > 增持 > 持有/中性 > 减持 > 卖出（序数单调）。"""
    seq = [RATING_SCORE[k] for k in ("买入", "增持", "持有", "减持", "卖出")]
    assert all(a > b for a, b in zip(seq, seq[1:]))


# ---------- I2 T+1 生效（防同日泄漏） ----------

def test_report_not_visible_on_its_own_day():
    """2024-01-03 的研报在 index 2 当天不可见，在 index 3 才可见。"""
    df = _df([("A.SZ", "2024-01-03", "买入", "券商甲")])
    f = window_features(df, DATES, SYMS, windows=(60,))
    m = f["rating_mean_60"][:, 0]
    assert not np.isfinite(m[2]), "报告日当天可见 → 同日盘中泄漏"
    assert m[3] == pytest.approx(2.0), "T+1 必须生效"
    assert np.isfinite(m[9]), "T+1 之后持续有效（60 日窗口内）"


def test_report_before_first_date_is_dropped_not_shifted():
    """生效索引超出网格（报告晚于最后一个交易日）→ 全部 NaN，不得回填。"""
    df = _df([("A.SZ", "2024-12-31", "买入", "券商甲")])
    f = window_features(df, DATES, SYMS, windows=(60,))
    assert not np.isfinite(f["rating_mean_60"]).any()


# ---------- I3 窗口计算 ----------

def test_rating_mean_window_value():
    """两份研报：买入(2) + 增持(1)。

    生效索引：01-02 → index 2；01-03 → index 3（均为 T+1）。
    故 index 2 只有第一份（2.0），index 3 起两份都生效（均值 1.5）。
    """
    df = _df([("A.SZ", "2024-01-02", "买入", "甲"),
              ("A.SZ", "2024-01-03", "增持", "乙")])
    f = window_features(df, DATES, SYMS, windows=(60,))
    m = f["rating_mean_60"][:, 0]
    assert not np.isfinite(m[1]), "index 1（01-02 当天）尚未生效 → 必须 NaN"
    assert m[2] == pytest.approx(2.0)          # 只有第一份生效
    assert m[3] == pytest.approx(1.5)          # 两份都生效
    assert f["n_rep_60"][3, 0] == pytest.approx(2.0)
    assert f["n_inst_60"][3, 0] == pytest.approx(2.0)


def test_rating_mean_ignores_unknown_rating():
    """空评级的研报不计入评级均值，但计入条数。"""
    df = _df([("A.SZ", "2024-01-02", "买入", "甲"),
              ("A.SZ", "2024-01-02", "", "乙")])
    f = window_features(df, DATES, SYMS, windows=(60,))
    assert f["rating_mean_60"][3, 0] == pytest.approx(2.0)
    assert f["n_rep_60"][3, 0] == pytest.approx(2.0)
    assert f["n_inst_60"][3, 0] == pytest.approx(2.0)


def test_rating_rev_sign():
    """评级下调（早期 2.0 → 近期 0.0）→ rating_rev 为负。

    窗口取 w1=4 / w2=10，且两份研报分别落在两个窗口内，
    避免稀疏研报下 [w1,w2) 窗口为空导致 NaN（那是算术结果，不是 bug）。
    01-03 买入(ei=3) 落在 [0,5]；01-08 中性(ei=8) 落在 [6,9]。
    """
    df = _df([("A.SZ", "2024-01-03", "买入", "甲"),
              ("A.SZ", "2024-01-08", "中性", "乙")])
    f = window_features(df, DATES, SYMS, windows=(60,), rev_pair=(4, 10))
    rev = f["rating_rev"][:, 0]
    assert np.isfinite(rev[-1]), "两个窗口都必须有样本"
    assert rev[-1] == pytest.approx(0.0 - 2.0), "近期中性(0) − 早期买入(2) = −2"
    assert rev[-1] < 0, "下调后的修正值必须为负"


def test_rating_rev_is_nan_when_sparse():
    """稀疏研报使 [w1,w2) 窗口为空时，修正值必须是 NaN，不得用 0 填充。"""
    df = _df([("A.SZ", "2024-01-09", "买入", "甲")])
    f = window_features(df, DATES, SYMS, windows=(60,), rev_pair=(2, 8))
    assert not np.isfinite(f["rating_rev"][-1, 0])


# ---------- I4 上调事件 ----------

def test_upgrade_event_first_report_is_not_upgrade():
    """首份研报没有「上一份」，不算上调事件。"""
    df = _df([("A.SZ", "2024-01-02", "买入", "甲")])
    M = upgrade_event_mat(df, DATES, SYMS, window=20)
    assert not np.isfinite(M).any()


def test_upgrade_event_fires_exactly_window_days():
    """中性(0) → 买入(2) 为上调；事件窗口恰好 window 个交易日。"""
    df = _df([("A.SZ", "2024-01-01", "中性", "甲"),
              ("A.SZ", "2024-01-03", "买入", "乙")])
    M = upgrade_event_mat(df, DATES, SYMS, window=3)
    col = M[:, 0]
    # 2024-01-03 生效索引 = 3
    assert np.isfinite(col[3]) and col[3] == 1.0
    assert np.isfinite(col[5]) and col[5] == 1.0
    assert not np.isfinite(col[6]), "窗口必须严格结束"
    assert not np.isfinite(col[2]), "事件前不得出现"


def test_downgrade_is_not_upgrade():
    df = _df([("A.SZ", "2024-01-01", "买入", "甲"),
              ("A.SZ", "2024-01-03", "中性", "乙")])
    M = upgrade_event_mat(df, DATES, SYMS, window=5)
    assert not np.isfinite(M).any()


# ---------- I5 排除字段留痕 ----------

def test_prereg_documents_excluded_columns():
    p = HERE / "PREREG_ANALYST_R39.md"
    assert p.is_file()
    t = p.read_text(encoding="utf-8")
    assert "不可用（排除）" in t
    assert "8.3%" in t and "nunique=1" in t


def test_prereg_sections_frozen_structure():
    t = (HERE / "PREREG_ANALYST_R39.md").read_text(encoding="utf-8")
    for sec in ["## 1. 路线假设", "## 2. 数据可得性", "## 3. 派生量",
                "## 4. 十条假设", "## 5. 判定规则", "## 6. 宇宙与一致性不变量",
                "## 7. 产物"]:
        assert sec in t, f"预注册缺章节 {sec}"


def test_prereg_declares_n10_and_target():
    t = (HERE / "PREREG_ANALYST_R39.md").read_text(encoding="utf-8")
    assert "13.30" in t and "−6.02%" in t
    for h in [f"H{i:02d}" for i in range(1, 11)]:
        assert h in t, f"缺假设 {h}"


# ---------- I6 抓取脚本的 infoCode 语义 ----------

def test_fetch_script_treats_infoCode_as_empty_not_failure():
    src = (HERE / "scripts" / "r39_fetch_analyst.py").read_text(encoding="utf-8")
    assert "infoCode" in src
    # 必须返回 empty=True 而不是 err
    blk = src.split("except KeyError")[1].split("except Exception")[0]
    assert "return None, True, None" in blk, "infoCode 必须判为无数据，否则抓取永久无法落盘"


def test_fetch_script_failures_do_not_persist():
    src = (HERE / "scripts" / "r39_fetch_analyst.py").read_text(encoding="utf-8")
    assert re.search(r"if fails:\s*\n\s*print\(f?\"?\[incomplete\]", src), \
        "失败分块必须不落盘（R37 教训）"


# ---------- I7 结果结构 ----------

def test_r39_results_shape_and_target_not_met():
    p = HERE / "out" / "r39_analyst_results.json"
    if not p.is_file():
        pytest.skip("等待 r39_analyst_lab.py 产物")
    d = json.loads(p.read_text(encoding="utf-8"))
    assert d["n_trials"] == 10 and len(d["results"]) == 10
    for r in d["results"]:
        assert r["oos"]["calmar"] > 0 or r["oos"]["calmar"] <= 0  # 有限
        assert np.isfinite(r["oos"]["calmar"])
    best = max(r["oos"]["calmar"] for r in d["results"])
    assert best < 13.30, "若真达标，须先补可成交性审计再改判据"
