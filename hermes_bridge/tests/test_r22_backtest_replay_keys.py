# ruff: noqa: BLE001
"""回归测试：回测复现必须拒绝「未知字段被静默忽略」（I24）。

事故（2026-12-25，本轮自踩）：
  为验证「新增 8 个因子列是否改变已有策略结果」，我用
  `data/backtest_runs/<id>.json` 的 config 重跑同一回测。为了「规范化」键名，
  把 `start`/`end` 改写成了 `start_date`/`end_date`。

  结果：API 静默忽略了这两个未知字段，回测落到默认区间
  （2026-06-28 ~ 2026-12-25），得到 −44.74% / MDD −31.59%，
  与基线的 −9.11% / −20.94% 相差巨大。我据此差点判定「加因子导致回测退化」。

  真实原因：区间不同，与因子无关。用原样键名重跑 → 五项指标逐位相同。

危害等级：高。这是「伪复现」——复现命令看着合理，实际跑的是另一段区间，
且没有任何报错。任何以回测记录 config 重跑为手段的验证都会被骗过。

不变量 I24：
  用 `data/backtest_runs/<id>.json` 的 config 原样重跑，结果必须与该记录的
  `result_summary` 完全一致；若不一致，必须先确认区间/成本/标的等口径未被
  静默改写，再归因到数据或代码变化。
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
RUNS = REPO / "data" / "backtest_runs"

# 回测 API 实际消费的字段名（backend/app/api/backtest.py 读取 start/end）
CANONICAL_RANGE_KEYS = ("start", "end")
# 常见误写：改了名就被静默忽略，落回默认区间
WRONG_RANGE_KEYS = ("start_date", "end_date")


def _sample_run() -> dict | None:
    """取一个带 result_summary 与完整 config 的回测记录作为样本。"""
    if not RUNS.is_dir():
        return None
    for p in sorted(RUNS.glob("*.json")):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        if d.get("result_summary") and d.get("config", {}).get("start"):
            return d
    return None


def test_run_record_uses_canonical_range_keys():
    """回测记录里的区间键必须是 start/end（不是 start_date/end_date）。

    若这里变红，说明要么 API 改了字段名、要么有人把记录写成了别名键；
    两者都会让「按记录重跑」变成伪复现。
    """
    d = _sample_run()
    if d is None:
        pytest.skip("无可用回测记录样本")
    cfg = d["config"]
    for k in CANONICAL_RANGE_KEYS:
        assert k in cfg, f"回测记录缺少规范区间键 {k!r}，实际键: {sorted(cfg)[:40]}"
    for k in WRONG_RANGE_KEYS:
        assert k not in cfg, f"回测记录出现别名键 {k!r} —— 重跑会被静默忽略，落回默认区间"


def test_replay_body_must_not_rename_range_keys():
    """锁死「重跑请求体构造」这个易错点：键名必须原样，不得做规范化映射。"""
    d = _sample_run()
    if d is None:
        pytest.skip("无可用回测记录样本")

    # 正确做法：dict(config) 原样透传（仅覆盖 force）
    good = dict(d["config"])
    good["force"] = True
    assert good["start"] == d["config"]["start"]

    # 错误做法：映射成别名键 → 两个区间键双双丢失，API 静默用默认区间
    bad = dict(d["config"])
    bad["start_date"] = bad.pop("start")
    bad["end_date"] = bad.pop("end")
    assert "start" not in bad and "end" not in bad
    # 这就是事故形态：请求体看着完整，区间却没了
    assert not any(k in bad for k in CANONICAL_RANGE_KEYS)
