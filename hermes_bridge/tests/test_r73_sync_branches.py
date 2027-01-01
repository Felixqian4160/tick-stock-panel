"""R73 — ㉖ 每日同步的两条失败分支演练（fetch 失败 / 契约测试失败）锁死。

产物：out/r73_sync_branches.json（scripts/r73_sync_branches_drill.py --run 生成）。
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
OUT = HERE / "out" / "r73_sync_branches.json"


def _rec() -> dict:
    assert OUT.is_file(), "缺 out/r73_sync_branches.json（跑 scripts/r73_sync_branches_drill.py --run）"
    return json.loads(OUT.read_text(encoding="utf-8"))


def test_all_three_scenarios_pass():
    d = _rec()
    assert d["pass"] is True
    assert d["a_fetch_fail"]["ok"] is True
    assert d["b_contract_fail"]["ok"] is True
    assert d["c_control"]["ok"] is True


def test_fetch_failure_is_recorded_not_silent():
    d = _rec()["a_fetch_fail"]
    assert d["fetch_ok"] is False
    assert "fetch 失败" in (d["decision_reason"] or "")
    assert d["decision"] == "not_merged"  # 失败也绝不自动合并


def test_contract_failure_rc_is_nonzero_and_control_is_zero():
    d = _rec()
    assert d["b_contract_fail"]["contract_rc"] not in (None, 0)
    assert d["c_control"]["contract_rc"] == 0


def test_r48_supports_contract_cmd_flag():
    """--contract-cmd 是 R73 加的可测参数（默认行为不变）。"""
    p = subprocess.run([sys.executable, str(HERE / "scripts" / "r48_daily_sync.py"), "--help"],
                       cwd=HERE, capture_output=True, text=True, timeout=120)
    assert "--contract-cmd" in (p.stdout or ""), p.stderr
