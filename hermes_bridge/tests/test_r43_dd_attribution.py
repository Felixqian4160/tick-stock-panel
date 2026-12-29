# ruff: noqa: N802
"""R43 回撤归因诊断的回归测试。

锁定 PREREG_EVENT_R43.md §11 的更正：
  J1  诊断产物必须存在且字段齐全（beta / r2 / mdd / decomposition）
  J2  **beta 占比 < 70%** —— 即「系统性 beta 主导」这个旧判断必须保持被推翻状态；
      若某次重跑得出 ≥70%，测试变红，强制重新审视 §9 结论 4 的表述
  J3  分解必须闭合：beta_part + resid_part ≈ total_seg_return（容差 1e-9）
  J4  MDD 区间天数必须被记录（<10 天时提示分解方差大，属未验证项）
  J5  预注册 §11 必须存在，且 §9 结论 4 的旧断言被删除线标记
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]


def _load():
    p = HERE / "out" / "r43_dd_attribution.json"
    if not p.is_file():
        pytest.skip("诊断未生成（跑 scripts/r43_dd_attribution.py）")
    return json.loads(p.read_text(encoding="utf-8"))


def test_J1_fields_present():
    d = _load()
    assert {"ols", "mdd", "decomposition", "verdict"} <= set(d)
    assert {"beta", "r2"} <= set(d["ols"])
    assert {"beta_share_of_loss", "total_seg_return"} <= set(d["decomposition"])


def test_J2_beta_share_below_threshold():
    """旧结论「系统性 beta 主导」必须保持被推翻：beta 占比 < 70%。"""
    d = _load()
    share = d["decomposition"]["beta_share_of_loss"]
    assert share == share, "beta_share_of_loss 不得为 NaN"
    assert share < 0.70, (
        f"beta 占比 {share:.1%} ≥ 70% → 「个股层面主导」的更正不成立，"
        "必须重新审视 PREREG_EVENT_R43.md §9 结论 4 与 §11")
    assert d["verdict"] == "个股/alpha 层面主导"


def test_J3_decomposition_closes():
    d = _load()
    dc = d["decomposition"]
    total = dc["beta_part"] + dc["resid_part"]
    assert abs(total - dc["total_seg_return"]) < 1e-9


def test_J4_mdd_span_recorded():
    d = _load()
    assert d["mdd"]["n_days_in_span"] >= 1
    assert d["mdd"]["peak_date"] is not None and d["mdd"]["trough_date"] is not None


def test_J5_prereg_corrected():
    t = (HERE / "PREREG_EVENT_R43.md").read_text(encoding="utf-8")
    assert "## 11. 追加诊断与更正" in t
    assert "~~当前 MDD 缺口来自系统性 beta" in t, "旧断言必须带删除线留痕"
    assert "26.1%" in t
