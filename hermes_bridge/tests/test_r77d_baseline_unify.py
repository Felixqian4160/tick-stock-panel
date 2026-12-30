"""R77d：单一基线统一（㉚）的回归测试。

锁死三件事：
1. BH 实现正确（手算小例子）；
2. 搜索日志里存在 unified_baseline_primary（prereg=R77d、覆盖 120/120）；
3. 旧混用口径记录保留（historical_mixed_record.n_reject=10），不得被覆盖掉。
"""
from __future__ import annotations

import importlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
SCRIPTS = HERE / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

uni = importlib.import_module("r77d_unify_baseline")


def test_bh_small_hand_case():
    """已知答案：p=[0.0005, 0.004, 0.5] q=0.1 → 第 1 个过 0.0333、第 2 个过 0.0667 → k=2。"""
    ps = [("a", 0.0005), ("b", 0.004), ("c", 0.5)]
    r = uni.bh(ps, 0.10)
    assert r["n_reject"] == 2 and r["rejected_candidates"] == ["a", "b"]


def test_bh_none_rejected():
    r = uni.bh([("a", 0.4), ("b", 0.9)], 0.10)
    assert r["n_reject"] == 0 and r["crit_p"] is None


def test_search_log_has_unified_primary_and_keeps_old_record():
    p = HERE / "out" / "r52_search_log.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    gc = d["global_correction"]
    ubp = gc.get("unified_baseline_primary") or {}
    assert ubp.get("prereg") == "R77d"
    assert ubp.get("n_with_p_value") == 120
    assert "n_reject" in ubp
    hist = gc.get("historical_mixed_record") or {}
    assert hist.get("n_reject") == 10
    assert hist.get("mixed_baseline") is True
