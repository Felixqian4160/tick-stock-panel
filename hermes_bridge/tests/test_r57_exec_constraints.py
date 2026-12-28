"""R57 执行层约束实测：证据文件 + 脚本须真调引擎（防「假判据」）。"""
from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
SRC = HERE / "scripts" / "r57_exec_constraints.py"
EVID = HERE / "out" / "r57_exec_constraints.json"

EXPECT_IDS = {"E1", "E2", "E3", "E4", "E5", "E6", "E7", "E8", "E9", "E10", "E11", "E12"}


def test_script_calls_real_engine():
    s = SRC.read_text(encoding="utf-8")
    for token in ("paper.create_order", "paper.settle_day", "paper.get_order", "paper.load_positions"):
        assert token in s, token
    # 不许写死 pass
    assert '"pass": True' not in s and "'pass': True" not in s


def test_evidence_all_probes_passed():
    d = json.loads(EVID.read_text(encoding="utf-8"))
    assert d["n_total"] == len(d["results"]) >= 8
    assert d["n_pass"] == d["n_total"]
    assert {r["id"] for r in d["results"]} == EXPECT_IDS
    for r in d["results"]:
        assert r["pass"] is True, r.get("id")
        assert r.get("observed"), f"{r.get('id')} 缺实测观测值"


def test_evidence_has_no_clock_fields():
    """产物须确定性：时钟类字段导致两次运行 sha 不同。"""
    raw = EVID.read_text(encoding="utf-8")
    assert "filled_at" not in raw and "created_at" not in raw
