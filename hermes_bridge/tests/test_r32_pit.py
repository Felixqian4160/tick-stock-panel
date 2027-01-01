"""R32：PIT 因果审计的配对口径与网格写盘不变量。

为什么要有这组测试：
  这两条不变量都曾经**只存在于脑子或说明文字里**，改一次脚本就可能破：
  1. 网格配对必须「同一 (year, cut_frac) 同时有对照组和扰动组、且都 n_changed==0」
     —— 只查扰动组会放过「暖机不一致」造成的 54/109 假阳性。
  2. 默认配置必须继续写既有文件名（pit_input_control/perturb.json），
     否则 r32_acceptance_check 与报告引用的证据路径会断。
  3. 同键重复运行必须**替换**而非追加堆叠（否则网格计数虚高）。

全部是纯逻辑测试，不碰 data/，秒级完成。
"""
from __future__ import annotations

import importlib
import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
SCRIPTS = HERE / "scripts"

if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

audit = importlib.import_module("r32_pit_causality_audit")
perturb = importlib.import_module("r32_pit_input_perturb")


def _run(mode: str, year: int, cut_frac: float, n_changed: int = 0,
         n_factors: int = 109) -> dict:
    return {
        "mode": mode, "year": year, "cut_frac": cut_frac,
        "cut": f"{year}-08-08", "n_changed": n_changed,
        "n_factors": n_factors, "n_ok": n_factors - 1, "n_insufficient": 0,
    }


def test_pair_grid_runs_pairs_and_clean():
    runs = [_run("control(no perturb)", 2025, 0.6), _run("perturbed", 2025, 0.6)]
    pairs, bad = audit.pair_grid_runs(runs)
    assert len(pairs) == 1
    assert bad == []
    (year, frac), d = pairs[0]
    assert (year, frac) == (2025, 0.6)
    assert "ctl" in d and "prt" in d


def test_pair_grid_runs_missing_control_is_bad():
    """只有扰动组、没有对照组 → 不达标（这正是 54/109 假阳性的情形）。"""
    pairs, bad = audit.pair_grid_runs([_run("perturbed", 2025, 0.6)])
    assert len(pairs) == 1 and bad == ["2025@0.6"]


def test_pair_grid_runs_missing_perturbed_is_bad():
    _, bad = audit.pair_grid_runs([_run("control(no perturb)", 2024, 0.6)])
    assert bad == ["2024@0.6"]


def test_pair_grid_runs_nonzero_changed_is_bad():
    runs = [_run("control(no perturb)", 2025, 0.3),
            _run("perturbed", 2025, 0.3, n_changed=54)]
    _, bad = audit.pair_grid_runs(runs)
    assert bad == ["2025@0.3"]


def test_pair_grid_runs_sorted_and_multi():
    runs = [
        _run("perturbed", 2025, 0.6), _run("control(no perturb)", 2025, 0.6),
        _run("perturbed", 2020, 0.6), _run("control(no perturb)", 2020, 0.6),
    ]
    pairs, bad = audit.pair_grid_runs(runs)
    assert bad == []
    assert [(y, f) for (y, f), _ in pairs] == [(2020, 0.6), (2025, 0.6)]


def test_write_result_default_keeps_legacy_names(tmp_path, monkeypatch):
    """默认 (2025, 0.6) 必须仍写 pit_input_control.json / pit_input_perturb.json。"""
    monkeypatch.setattr(perturb, "HERE", tmp_path)
    monkeypatch.setattr(perturb, "GRID", tmp_path / "out" / "pit_input_grid.json")
    (tmp_path / "out").mkdir()
    p_ctl = perturb._write_result(_run("control(no perturb)", 2025, 0.6), True, 2025, 0.6)
    p_prt = perturb._write_result(_run("perturbed", 2025, 0.6), False, 2025, 0.6)
    assert p_ctl.name == "pit_input_control.json"
    assert p_prt.name == "pit_input_perturb.json"


def test_write_result_non_default_uses_tagged_name(tmp_path, monkeypatch):
    monkeypatch.setattr(perturb, "HERE", tmp_path)
    monkeypatch.setattr(perturb, "GRID", tmp_path / "out" / "pit_input_grid.json")
    (tmp_path / "out").mkdir()
    p = perturb._write_result(_run("perturbed", 2024, 0.3), False, 2024, 0.3)
    assert p.name == "pit_input_perturb_2024_c30.json"
    # 不能顺手写掉默认文件名
    assert not (tmp_path / "out" / "pit_input_perturb.json").exists()


def test_write_result_grid_replaces_same_key(tmp_path, monkeypatch):
    """同键重跑必须替换，不能堆叠 —— 否则网格组合数虚高。"""
    monkeypatch.setattr(perturb, "HERE", tmp_path)
    monkeypatch.setattr(perturb, "GRID", tmp_path / "out" / "pit_input_grid.json")
    (tmp_path / "out").mkdir()
    perturb._write_result(_run("perturbed", 2025, 0.6), False, 2025, 0.6)
    perturb._write_result(_run("perturbed", 2025, 0.6), False, 2025, 0.6)
    grid = json.loads((tmp_path / "out" / "pit_input_grid.json").read_text(encoding="utf-8"))
    assert len(grid["runs"]) == 1

    # changed 明细不进网格（只留计数），避免网格臃肿
    payload = {**_run("perturbed", 2025, 0.3), "changed": [{"factor": "x"}]}
    perturb._write_result(payload, False, 2025, 0.3)
    grid = json.loads((tmp_path / "out" / "pit_input_grid.json").read_text(encoding="utf-8"))
    assert len(grid["runs"]) == 2
    assert all("changed" not in r for r in grid["runs"])


@pytest.mark.parametrize("frac", [0.3, 0.6, 0.9])
def test_pair_grid_runs_accepts_real_frac_floats(frac):
    runs = [_run("control(no perturb)", 2025, frac), _run("perturbed", 2025, frac)]
    pairs, bad = audit.pair_grid_runs(runs)
    assert bad == [] and pairs[0][0][1] == frac


def test_perturb_must_mirror_deps_and_register_factors():
    """回归（2026-12-28）：扰动脚本曾只产出 109 列 base 指标，uf_* 从未被覆盖。

    根因两条：临时 data_dir 没有 user_data/financials 软链（读不到因子定义），
    且 `_build_factor_values` 自己不注册自定义因子（生产是 rebuild_* 里先调
    `_ensure_factors_registered`）。两条都得挡住，否则 PIT 覆盖会静默退回 109 列。
    """
    src = (SCRIPTS / "r32_pit_input_perturb.py").read_text(encoding="utf-8")
    assert "user_data" in src and "financials" in src, "只读依赖没镜像"
    i_reg = src.index("_ensure_factors_registered")
    i_build = src.index("_build_factor_values(tmp, year)")
    assert i_reg < i_build, "必须在校建之前注册自定义因子"


def test_recorded_pit_evidence_covers_custom_factors():
    """磁盘上的 PIT 证据必须覆盖到自定义因子（n_factors 远大于 109 的 base 列数）。"""
    p = HERE / "out" / "pit_input_perturb.json"
    if not p.is_file():
        pytest.skip("out/pit_input_perturb.json 未生成")
    d = json.loads(p.read_text(encoding="utf-8"))
    assert d["n_factors"] >= 500, f"覆盖退回 {d['n_factors']} 列（应为面板全量 ~531）"
    assert d["n_changed"] == 0


def test_audit_report_has_no_clock_field():
    """审计报告必须逐位可复现：不能含时间戳（否则每次 sha256 都变，manifest 无法核对）。

    实测过一次：报告第 3 行写了 `生成时间：...`，导致 PIT_ARTIFACT_MANIFEST.json
    登记的 sha256 立刻失效。
    """
    src = (SCRIPTS / "r32_pit_causality_audit.py").read_text(encoding="utf-8")
    assert "datetime.now" not in src
    assert "生成时间" not in src
    # 两次生成逐位一致：报告正文只依赖输入文件，不依赖时钟
    md = (HERE / "PIT_CAUSALITY_AUDIT.md")
    if md.is_file():
        txt = md.read_text(encoding="utf-8")
        assert "生成时间" not in txt


def test_perturb_financials_only_after_cut(tmp_path):
    """R77：财务扰动只动 announce_date > cut 的行，之前的不动。"""
    import polars as pl

    sub = tmp_path / "metrics"
    sub.mkdir()
    pl.DataFrame({
        "symbol": ["A", "A", "A"],
        "period_end": ["2025-03-31", "2025-06-30", "2025-09-30"],
        "announce_date": ["2025-04-25", "2025-08-20", "2025-10-25"],
        "roe": [10.0, 11.0, 12.0],
    }).write_parquet(sub / "part.parquet")
    stats = perturb._perturb_financials(tmp_path, "2025-08-08")
    out = pl.read_parquet(sub / "part.parquet").sort("announce_date")
    assert out["roe"][0] == 10.0
    assert out["roe"][1] != 11.0 and out["roe"][2] != 12.0
    assert stats["metrics"]["n_after_cut"] == 2


def test_recorded_financial_perturb_evidence():
    p = HERE / "out" / "pit_input_perturb.json"
    if not p.is_file():
        pytest.skip("out/pit_input_perturb.json 未生成")
    d = json.loads(p.read_text(encoding="utf-8"))
    fp = d.get("financials_perturbed")
    assert fp, "层2 财务扰动证据缺失（应跑 --perturb-financials）"
    assert set(fp) >= {"metrics", "income", "balance_sheet", "cash_flow", "shares"}
    assert d["n_changed"] == 0
