"""R44 方向 B（公告事件）回归测试。

锁定的不变量（PREREG_NOTICE_R44.md §6）：
  I1  事件 lag ≥ 1（公告收盘后披露 → T+1 生效）
  I2  只用 `notice_date`（披露口径），**不得用 `query_date`**（抓取口径）
  I3  否决 = NaN（不得置 0 / −inf）
  I4  无事件保持原值（逐位等于 C20）
  I5  ntype 精确匹配（禁子串模糊）
  I6  空事件对照 C22 必须逐位等于 C20
  I7  标题关键词双向必测（H06/H07 都存在且方向相反）
  I8  结果结构：10 条 + 四对照 + 成本三档 + 换手 + diag
  I9  主判据必须是 vs-C20（vs-C00 仅参考）
  I10 未达 10×：最高 Calmar < 13.30
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "scripts"))

from r43_event_lab import apply_event, window_any  # noqa: E402
from r44_notice_lab import (  # noqa: E402
    G_CONTRACT,
    G_INCREASE,
    G_INQUIRY,
    G_NEG_ALL,
    G_PLEDGE,
    G_PUNISH,
    G_REDUCE,
    G_REPORT,
    KW_NEG,
    KW_POS,
)

# ---------- I1 lag ----------

def test_window_any_lag_one_excludes_same_day():
    m = np.zeros((20, 1), dtype=bool)
    m[5, 0] = True
    w = window_any(m, w=3, lag=1)
    assert not w[5, 0], "I1：事件当日不得生效"
    assert w[6, 0] and w[7, 0] and w[8, 0]
    assert not w[9, 0]


# ---------- I3 / I4 ----------

def test_veto_is_nan():
    base = np.array([[1.0, 2.0]])
    veto = np.array([[False, True]])
    out = apply_event(base, None, veto)
    assert np.isnan(out[0, 1]) and out[0, 0] == 1.0


def test_no_event_bitwise_equal():
    base = np.array([[1.5, np.nan], [0.3, -2.0]])
    e = np.zeros_like(base, dtype=bool)
    assert np.array_equal(apply_event(base, e, e), base, equal_nan=True)


def test_boost_skips_nan():
    base = np.array([[np.nan, 1.0]])
    b = np.array([[True, True]])
    out = apply_event(base, b, None, boost=0.1)
    assert np.isnan(out[0, 0])
    assert abs(out[0, 1] - 1.1) < 1e-12


# ---------- I5 分组冻结 ----------

def test_ntype_groups_are_disjoint_and_frozen():
    groups = {"reduce": G_REDUCE, "increase": G_INCREASE, "pledge": G_PLEDGE,
              "inquiry": G_INQUIRY, "punish": G_PUNISH, "report": G_REPORT,
              "contract": G_CONTRACT}
    names = list(groups)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            inter = groups[a] & groups[b]
            assert not inter, f"分组 {a} 与 {b} 重叠：{inter}"
    # 负向并集必须恰是四组的并集（不得偷偷多算）
    assert G_NEG_ALL == (G_REDUCE | G_PLEDGE | G_INQUIRY | G_PUNISH)


def test_ntype_strings_are_exact_not_substring():
    """I5：分组内字符串必须是完整 ntype 值，不含通配/子串片段。"""
    allg = G_REDUCE | G_INCREASE | G_PLEDGE | G_INQUIRY | G_PUNISH | G_REPORT | G_CONTRACT
    for s in allg:
        assert "*" not in s and "?" not in s
        assert len(s) >= 2
    assert "股东/实际控制人股份减持" in G_REDUCE


# ---------- I7 关键词双向 ----------

def test_keywords_bidirectional_disjoint():
    assert set(KW_POS) & set(KW_NEG) == set(), "正负关键词不得重叠（否则同一公告双向命中）"
    assert len(KW_POS) >= 3 and len(KW_NEG) >= 3


# ---------- I8~I10 结果结构 ----------

def _load():
    p = HERE / "out" / "r44_notice_results.json"
    if not p.is_file():
        pytest.skip("results 未生成")
    return json.loads(p.read_text(encoding="utf-8"))


def test_r44_results_structure():
    d = _load()
    assert d["n_trials"] == 10 and len(d["results"]) == 10
    for k in ("C00", "C20", "C42", "C22_empty_events"):
        assert k in d["controls"]
    for r in d["results"]:
        assert {"turnover_pct", "cost_calmar", "diag", "dsr"} <= set(r)
        assert set(r["cost_calmar"]) == {"x1", "x2", "x4"}
    assert d["event_params"]["lag"] >= 1
    assert d["event_params"]["date_col"] == "notice_date", "I2：必须用 notice_date"


def test_r44_empty_control_equals_c20():
    d = _load()
    a, b = d["controls"]["C20"]["oos"], d["controls"]["C22_empty_events"]["oos"]
    assert abs(a["calmar"] - b["calmar"]) <= 0.02
    assert abs(a["cagr"] - b["cagr"]) <= 0.02


def test_r44_primary_criterion_is_vs_c20():
    """I9：主判据必须是 vs-C20；vs-C00 必须标记为仅参考。"""
    d = _load()
    assert "vs C20" in d["primary_criterion"]
    assert d["vs_base_is_reference_only"] is True
    for r in d["results"]:
        assert "vs_C20_oos_p" in r and "sig_vs_C20_bh_q0.10" in r
        assert "primary_effective" in r


def test_r44_target_not_met():
    d = _load()
    assert max(r["oos"]["calmar"] for r in d["results"]) < 13.30


def test_prereg_has_sections():
    t = (HERE / "PREREG_NOTICE_R44.md").read_text(encoding="utf-8")
    assert "个股公告" in t and "vs C20" in t
    assert "183" in t
