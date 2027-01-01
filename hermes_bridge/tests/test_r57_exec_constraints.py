"""R57 执行层约束实测：证据文件 + 脚本须真调引擎（防「假判据」）。"""
from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
SRC = HERE / "scripts" / "r57_exec_constraints.py"
EVID = HERE / "out" / "r57_exec_constraints.json"

EXPECT_IDS = {"E1", "E2", "E3", "E4", "E5", "E6", "E7", "E8", "E9", "E10", "E11", "E12", "E14"}
GAP_IDS = {"E13"}


def test_script_calls_real_engine():
    s = SRC.read_text(encoding="utf-8")
    for token in ("paper.create_order", "paper.settle_day", "paper.get_order", "paper.load_positions"):
        assert token in s, token
    # 不许写死 pass
    assert '"pass": True' not in s and "'pass': True" not in s


def test_evidence_all_probes_passed():
    d = json.loads(EVID.read_text(encoding="utf-8"))
    assert d["n_total"] == len(d["results"]) >= 14
    assert d["n_pass"] == d["n_total"] - d["n_gaps"]
    assert d["n_fail"] == 0
    assert {r["id"] for r in d["results"]} == EXPECT_IDS | GAP_IDS
    for r in d["results"]:
        assert r.get("observed"), f"{r.get('id')} 缺实测观测值"
        if r["id"] in GAP_IDS:
            assert r.get("gap") is True and not r.get("pass"), r["id"]
        else:
            assert r["pass"] is True, r.get("id")


def test_evidence_has_no_clock_fields():
    """产物须确定性：时钟类字段导致两次运行 sha 不同。"""
    raw = EVID.read_text(encoding="utf-8")
    assert "filled_at" not in raw and "created_at" not in raw


def test_gap_e13_is_recorded_not_hidden():
    """ST 5% 未识别是已知缺口：必须单列（gap 条目），不得算 pass 也不得删。"""
    d = json.loads(EVID.read_text(encoding="utf-8"))
    e13 = [r for r in d["results"] if r["id"] == "E13"]
    assert len(e13) == 1
    obs = e13[0]["observed"]
    assert obs["engine_limit_pct"] == 0.1
    assert abs(obs["engine_limit_up"] - 8.37) < 1e-6
    assert obs["status"]["status"] == "filled"
