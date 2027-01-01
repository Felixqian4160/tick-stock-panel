# ruff: noqa: N802
"""R43 集中度诊断的回归测试。

锁定 PREREG_EVENT_R43.md §11.1：
  K1  `recon_check_ok` 必须为 True —— 重建组合的区间收益必须与 simulate 的 MDD 一致。
      这是「归因口径与 simulate 同构」的唯一证据；为 False 时整份归因不可用。
  K2  `recon_port_span_return` 与预期 −6.3484% 的差 < 0.4pp
  K3  负贡献标的数必须显著多于正贡献（回撤是全池同跌，不是个别标的）
  K4  top5_share_of_loss 必须被记录且落在 [0,1]
  K5  行业集中度必须被记录（ind_* 条目非空）—— 它是下一步唯一未测线索
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
EXPECTED = -0.063484


def _load():
    p = HERE / "out" / "r43_dd_concentration.json"
    if not p.is_file():
        pytest.skip("诊断未生成（跑 scripts/r43_dd_concentration.py）")
    return json.loads(p.read_text(encoding="utf-8"))


def test_K1_reconstruction_matches_simulate():
    """复刻校验必须通过，否则归因不可用（v1 就是在这里失败的）。"""
    d = _load()
    assert d["recon_check_ok"] is True, (
        f"重建区间收益 {d['recon_port_span_return']:.6f} 与 simulate 的 {EXPECTED:.6f} 不一致，"
        "归因口径与 simulate 不同构 → 结论不可用")


def test_K2_reconstruction_value():
    d = _load()
    assert abs(d["recon_port_span_return"] - EXPECTED) < 0.004


def test_K3_loss_is_broad_not_concentrated():
    """全池同跌：负贡献标的必须远多于正贡献。"""
    d = _load()
    assert d["n_negative"] > d["n_positive"] * 3
    assert d["top5_share_of_loss"] < 0.50, (
        "前 5 只占跌幅 ≥50% 说明是集中砸盘，与「分散同跌」判定矛盾，需重新归因")


def test_K4_top5_share_recorded():
    d = _load()
    s = d["top5_share_of_loss"]
    assert s == s and 0.0 <= s <= 1.0


def test_K5_industry_concentration_recorded():
    """行业集中度是下一步唯一未测线索，必须落盘。"""
    d = _load()
    assert d["worst_industries"], "worst_industries 为空 → 行业线索丢失"
    assert d["worst_industries"][0]["contrib_pp"] < 0


def test_K6_prereg_section_11_1():
    t = (HERE / "PREREG_EVENT_R43.md").read_text(encoding="utf-8")
    assert "### 11.1" in t
    assert "recon_check_ok = true" in t
    assert "38.7%" in t
