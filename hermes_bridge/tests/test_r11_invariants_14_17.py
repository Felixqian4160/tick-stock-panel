"""R11 · I14/I15/I16：把报告里声称「成立」但只有手测的不变量落成测试。

审查发现：`AUDIT_R11.md` 与 `out/r11_invariants.md` 把 I14–I17 标为「成立」，
但全仓 grep 不到任何 `test_*` 对应 I14/I15/I16 —— 一次性手测 ≠ 证明，
明天改坏了 verify 照样绿。本文件补上。

  I14  TSP 回测必须传 symbols=1337（否则口径漂移 19.00%/652 ↔ 12.35%/677）
  I15  策略侧 MAX_POS=50 写死；请求的 max_positions 只改单票金额，不改候选数
  I16  打分暖机契约：首个有效打分日 ≥ 面板首日 + IC_L(120) + lag(21)
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("numpy")

BRIDGE = Path(__file__).resolve().parents[1]
OUT = BRIDGE / "out"
STRATEGY = BRIDGE.parent / "data" / "strategies" / "custom" / "custom_hb_r7_full.py"


def test_i14_tsp_run_used_symbols_1337():
    """I14：R11 的三口径回测必须显式传 symbols=1337，且与打分矩阵轴一致。"""
    v = json.loads((OUT / "r11_r8three" / "verdict.json").read_text(encoding="utf-8"))
    assert v["symbols_count"] == 1337, f"TSP 回测未传 1337 只，收到 {v['symbols_count']}"

    axis = np.load(OUT / "_cache_symbols.npy")
    assert axis.size == 1337, f"打分矩阵轴 {axis.size} != 1337"

    # 三口径成交笔数必须来自同一 symbols 口径（不传 symbols 时是 677 笔）
    assert v["trunc_trades"] == 652
    assert v["nogate_trades"] == 1150
    assert v["trunc_trades"] != 677, "677 笔是不传 symbols 的作废口径"


def test_i15_max_pos_is_hardcoded_in_strategy():
    """I15：策略文件里 MAX_POS 写死，请求的 max_positions 改不动它。"""
    assert STRATEGY.exists(), f"策略文件不存在：{STRATEGY}"
    src = STRATEGY.read_text(encoding="utf-8")
    m = re.search(r"^MAX_POS\s*=\s*(\d+)", src, re.MULTILINE)
    assert m, "策略文件里找不到 MAX_POS 常量"
    assert int(m.group(1)) == 50, f"MAX_POS 应为 50，实际 {m.group(1)}"

    # 候选数必须由 gate*MAX_POS 决定，而不是请求参数
    assert re.search(r"MAX_POS", src), "MAX_POS 未被使用"
    assert "n_keep" in src or "gate * MAX_POS" in src.replace(" ", ""), (
        "找不到 n_keep = gate*MAX_POS 的候选数逻辑")


def test_i15b_strategy_ignores_request_max_positions():
    """I15 反证：候选数只由模块常量 MAX_POS 决定，不读请求参数。

    说明（诚实披露）：R10 报告里「M=100 与 M=50+exp0.5 成交笔数完全相同（522/513）」
    这条**无法从落盘产物复现** —— M=100 的 IS 产物没有保存，只有 OOS；
    而 OOS 段两者分别为 711 / 641 笔，并不相同。故本测试只锁可验证的源码事实。
    """
    src = STRATEGY.read_text(encoding="utf-8")
    # 候选数必须由常量 MAX_POS 算出（注释/文档串里出现 max_positions 字样不算违规）
    assert re.search(r"pl\.col\(\"gate\"\)\s*\*\s*MAX_POS", src), (
        "n_keep 不是由 gate*MAX_POS 算出的 —— 候选数可能被请求参数改变（I15 失效）")
    # 不得从 params 里取 max_positions
    assert not re.search(r"params\s*[\[\]]\s*[\"']max_positions", src), (
        "策略从 params 读 max_positions（I15 失效）")


def test_i16_score_warmup_contract():
    """I16：首个有效打分日 ≥ 面板首日 + IC_L(120) + lag(21) 个交易日。"""
    meta = json.loads((OUT / "_score_icw_w20.meta.json").read_text(encoding="utf-8"))
    assert meta["lag"] == 21, f"lag 应为 21，实际 {meta['lag']}"
    assert meta["l"] == 120, f"IC_L 应为 120，实际 {meta['l']}"

    dates = np.load(OUT / "_cache_dates.npy")
    score = np.load(OUT / "_score_icw_w20.npy")
    valid = np.isfinite(score).sum(axis=1) > 0
    first = int(np.argmax(valid))
    need = meta["l"] + meta["lag"]
    assert first >= need, f"首个有效打分 idx={first} < 暖机 {need}（{meta['l']}+{meta['lag']}）"

    # 首个有效日必须与 meta 记录一致
    assert str(dates[first])[:10] == meta["first_score_date"], (
        f"meta 记 {meta['first_score_date']}，实际 {str(dates[first])[:10]}")
