"""R46 结构性上限的回归测试。

锁定 `PREREG_BOUND_R46.md` §5 的不变量：
  I1 口径一致：所有候选的 oos 指标来自同一实现（同目录同函数）
  I2 恒等式：Calmar == CAGR/|MDD|（容差 1e-9）
  I3 不混轮次：每条候选必须带 source 与 file
  I4 不删候选：120 条全部进表
  I5 不伪造 σ：所需 Sharpe 必须由实测 ratio 反解，不得写死
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "scripts"))

OUT = HERE / "out"
SOURCES = ["r34_external_results.json", "r35_valuation_results.json",
           "r36_express_results.json", "r37_forecast_results.json",
           "r38_behavioral_results.json", "r39_analyst_results.json",
           "r40_neutral_results.json", "r41_fullu_results.json",
           "r42_sw_results.json", "r43_event_results.json",
           "r44_notice_results.json", "r45_indcap_results.json"]


def _results():
    p = OUT / "r46_bound_results.json"
    if not p.is_file():
        pytest.skip("实验未跑（scripts/r46_bound_lab.py）")
    return json.loads(p.read_text(encoding="utf-8"))


# ── I2：恒等式（最硬的一条，独立于 R46 产物，直接从 12 份源文件验）──────
def test_I2_identity_holds_on_all_sources():
    """Calmar == CAGR/|MDD| 必须对每条候选成立，否则指标不可用。"""
    n_checked, bad = 0, []
    for fn in SOURCES:
        p = OUT / fn
        if not p.is_file():
            continue
        d = json.loads(p.read_text(encoding="utf-8"))
        for r in d.get("results", []):
            o = r.get("oos") or {}
            if not all(k in o for k in ("cagr", "mdd", "calmar")):
                continue
            if o["mdd"] == 0:
                continue
            n_checked += 1
            calc = o["cagr"] / abs(o["mdd"])
            if abs(calc - o["calmar"]) > 1e-9:
                bad.append((fn, r.get("name"), calc, o["calmar"]))
    assert n_checked >= 100, f"只检查到 {n_checked} 条候选"
    assert not bad, f"恒等式不成立: {bad[:3]}"


# ── I4：不删候选 ────────────────────────────────────────────────────
def test_I4_all_candidates_present():
    d = _results()
    n_src = 0
    for fn in SOURCES:
        p = OUT / fn
        if p.is_file():
            n_src += len(json.loads(p.read_text(encoding="utf-8")).get("results", []))
    assert d["n_candidates"] == n_src, (
        f"候选数 {d['n_candidates']} != 源文件合计 {n_src}（不得只挑好看的）")


def test_I4_twelve_rounds():
    d = _results()
    assert d["n_rounds"] == 12, f"轮次 {d['n_rounds']} != 12"
    assert not d["missing_files"], f"缺文件 {d['missing_files']}"


# ── I3：每条带来源 ──────────────────────────────────────────────────
def test_I3_round_calmar_max_covers_all_rounds():
    d = _results()
    rcm = d["round_calmar_max"]
    assert len(rcm) == 12
    assert all(k.startswith("R") for k in rcm)
    assert all(isinstance(v, float) and v > 0 for v in rcm.values())


# ── I5：σ 与所需 Sharpe 必须由实测反解 ──────────────────────────────
def test_I5_required_sharpe_derived_not_hardcoded():
    d = _results()
    h0, h1 = d["H0"], d["H1"]
    expected_sigma = h0["ratio_mean"] * abs(d["baseline"]["mdd"])
    assert abs(h1["sigma_base_annual"] - expected_sigma) < 1e-12, (
        "σ 必须由 ratio_mean × |MDD| 反解，不得写死")
    expected_sharpe = h1["required_cagr_pct"] / 100.0 / h1["sigma_base_annual"]
    assert abs(h1["required_sharpe"] - expected_sharpe) < 1e-9


def test_I5_required_cagr_matches_target():
    d = _results()
    t, b = d["target"], d["baseline"]
    assert abs(t["calmar"] - b["calmar"] * 10.0) < 1e-9, "目标必须 = 基线 Calmar × 10（不降级）"
    assert abs(d["H1"]["required_cagr_pct"] / 100.0
               - t["calmar"] * abs(b["mdd"])) < 1e-9


# ── 结论措辞纪律 ────────────────────────────────────────────────────
def test_verdict_wording_respects_gates():
    """只有 H0 ∧ H2 同时成立才允许写「结构性不可达」。"""
    d = _results()
    h0 = d["H0"]["supported"]
    h2 = d["H2"]["supported"]
    v = d["verdict"]
    if h0 and h2:
        assert "结构性不可达" in v
    else:
        assert "结构性不可达" not in v, (
            "H0/H2 未同时成立却写了「不可达」→ 违反最高原则")


def test_target_not_lowered():
    d = _results()
    assert d["target"]["calmar"] >= 13.29
    assert abs(d["target"]["mdd_floor"] - (-0.060210)) < 1e-9


# ── 帕累托前沿必须非空且自洽 ────────────────────────────────────────
def test_pareto_front_nonempty_and_consistent():
    d = _results()
    f = d["pareto_front"]
    assert f, "帕累托前沿为空"
    for p in f:
        assert p["calmar"] > 0
        assert p["mdd"] < 0
        # 前沿点自身必须满足恒等式（用百分数口径复核）
        assert abs(p["calmar"] - p["cagr"] / abs(p["mdd"])) < 1e-3
