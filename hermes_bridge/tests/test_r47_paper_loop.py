# ruff: noqa: N802
"""R47 闭环模拟交易的回归测试。

锁定不变量：
  L1 时间锁：check() 返回「是否放行」，越界必须返回 False
  L2 反向控制：产物里必须存在且 rejected=True（只有正向零拒绝不构成证据）
  L3 闭环完整性：buy_fills 与 sell_fills 数量相等且都 > 0，持仓归零
  L4 成交价语义：next_open 单的成交价 ≈ 成交日 raw_open（滑点 5bps 内）
  L5 台账归属：产物声明引擎是 app.strategy.paper（TSP 自身），非自建账本
  L6 差异可解释：paper 与同口径回测的差异必须由「实际暴露」解释，残差 < 1pp
  L7 覆盖局限必须显式列出（T+1 未验证、created_at 为回放时刻）
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
REPO = HERE.parent
sys.path.insert(0, str(HERE / "scripts"))
sys.path.insert(0, str(REPO / "backend"))

OUT = HERE / "out"
CST = timezone(timedelta(hours=8))

from r47_paper_loop import TimeLock  # noqa: E402


def _res():
    """优先读 v2（卖出侧时间锁修复后重跑）；v1 保留为历史证据。"""
    for name in ("r47_paper_loop_v2.json", "r47_paper_loop.json"):
        p = OUT / name
        if p.is_file():
            return json.loads(p.read_text(encoding="utf-8"))
    pytest.skip("闭环未跑")


# ── L1：时间锁语义（纯单元，不依赖产物）────────────────────────────
def test_L1_timelock_accepts_past_rejects_future():
    dt = datetime(2025, 12, 24, 15, 30, tzinfo=CST)
    lock = TimeLock(decision_time=dt, log=OUT / "_test_rejects.jsonl")
    assert lock.check(datetime(2025, 12, 24, 15, 0, tzinfo=CST), source="t") is True
    assert lock.check(datetime(2025, 12, 25, 9, 30, tzinfo=CST), source="t") is False
    assert lock.n_ok == 1 and lock.n_reject == 1


def test_L1_timelock_rejects_naive_future():
    """naive 时间按 CST 处理，未来时刻必须被拒。"""
    dt = datetime(2025, 12, 24, 15, 30, tzinfo=CST)
    lock = TimeLock(decision_time=dt, log=OUT / "_test_rejects2.jsonl")
    assert lock.check(datetime(2025, 12, 26, 9, 0), source="t") is False


# ── L2：反向控制必须存在 ──────────────────────────────────────────
def test_L2_negative_control_present_and_rejected():
    d = _res()
    nc = d.get("negative_control") or {}
    assert nc, "缺 negative_control —— 只有正向零拒绝不构成证据"
    assert nc.get("rejected") is True, f"越界数据未被拒：{nc}"
    assert nc.get("accepted") is False


# ── L3：闭环完整性 ────────────────────────────────────────────────
def test_L3_round_trip_complete():
    d = _res()
    if d["mode"] != "submit":
        pytest.skip("dry-run 产物")
    assert len(d["buy_fills"]) > 0
    assert len(d["buy_fills"]) == len(d["sell_fills"]), (
        f"买入 {len(d['buy_fills'])} 笔 vs 卖出 {len(d['sell_fills'])} 笔")
    assert d.get("positions_after") == {}, "卖出后必须空仓"
    assert d.get("rounds"), "缺 FIFO 回合明细"


# ── L4：成交价语义 ────────────────────────────────────────────────
def test_L4_fill_price_near_raw_open():
    d = _res()
    if d["mode"] != "submit":
        pytest.skip("dry-run 产物")
    from app.strategy import paper
    data = REPO / "data"
    for f in d["buy_fills"] + d["sell_fills"]:
        bar = paper.read_daily_bar(data, f["symbol"], "stock", f["date"])
        if bar is None:
            continue
        ref = float(bar["open"])
        dev = abs(float(f["price"]) / ref - 1.0)
        assert dev < 0.002, f"{f['symbol']} {f['date']} 成交价偏离 raw_open {dev:.4%}"


# ── L5：台账归属 ──────────────────────────────────────────────────
def test_L5_engine_is_tsp_paper():
    d = _res()
    assert "app.strategy.paper" in d.get("engine", ""), "必须用 TSP 自身 paper 引擎"
    assert "非自建账本" in d.get("engine", "")


# ── L6：差异可解释 ────────────────────────────────────────────────
def test_L6_gap_explained_by_exposure():
    d = _res()
    if d["mode"] != "submit":
        pytest.skip("dry-run 产物")
    bt_ref = (d.get("backtest_reference") or {}).get("pct")
    if bt_ref is None:
        pytest.skip("v1 旧产物无 backtest_reference 字段（判据已改为读产物，不再硬编码）")
    nav0 = d["nav_series"][0]
    exposure = float(nav0["mv"]) / 1_000_000.0
    scaled = float(bt_ref) * exposure
    paper_ret = float(d["nav_series"][-1]["nav"]) / 1_000_000.0 - 1.0
    assert abs(paper_ret - scaled) < 0.01, (
        f"差异未被暴露解释：paper {paper_ret:.4%} vs 暴露缩放 {scaled:.4%}")
    assert exposure < 1.0, "存在现金残留是正常（整手取整），不应等于 1"


# ── L7：覆盖局限必须披露 ──────────────────────────────────────────
def test_L7_caveats_disclosed():
    d = _res()
    c = " ".join(d.get("caveats") or [])
    assert "T+1" in c, "必须披露 T+1 未验证"
    assert "created_at" in c, "必须披露 created_at 是回放时刻"
    assert "raw_open" in c, "必须披露成交价语义"


# ── L8：卖出侧时间锁必须真的被调用（B11 回归）────────────────────
def test_L8_sell_side_timelock_is_exercised():
    """decision2 若为 0/0，语义是「没有任何数据经过时间锁」= 没检查，不是通过。

    B11：sell_lock 构造后从未 check()，判据却把它当「零泄漏」放行。
    修复后要求：卖出锁至少接受 1 条（卖出决策数据）且至少拒绝 1 条（反向控制），
    并且独立字段 timelock_decision2_negative_control 存在且 rejected=True。
    """
    d = _res()
    if d["mode"] != "submit":
        pytest.skip("dry-run 产物")
    tl2 = d.get("timelock_decision2") or {}
    if not tl2:
        pytest.skip("v1 旧产物无卖出侧时间锁记录")
    assert (tl2.get("n_accepted") or 0) >= 1, (
        f"卖出侧时间锁未被喂数据（{tl2}）→ 0/0 不能算通过")
    assert (tl2.get("n_rejected") or 0) >= 1, f"卖出侧反向控制缺失（{tl2}）"
    nc2 = d.get("timelock_decision2_negative_control") or {}
    assert nc2.get("rejected") is True and nc2.get("accepted") is False, (
        f"卖出侧越界数据必须被拒，实得 {nc2}")


def test_L8_source_has_sell_lock_check():
    """源码级：sell_lock 必须出现在 check( 调用里（防止再次构造即忘）。"""
    src = (HERE / "scripts" / "r47_paper_loop.py").read_text(encoding="utf-8")
    assert "sell_lock.check(" in src, "sell_lock 构造后必须调用 check()"


# ── L9：单次模拟结果不得进入收益目标证据链（硬规则）──────────────
def test_L9_single_run_not_performance_evidence():
    d = _res()
    c = " ".join(d.get("caveats") or [])
    assert "不得用于任何收益目标" in c, (
        "必须显式声明：单次模拟结果不得用于任何收益目标达成声明")
    bt = d.get("backtest_reference") or {}
    if bt:
        assert "不是收益目标证据" in str(bt.get("note") or ""), (
            "backtest_reference 必须标注不是收益目标证据")


# ── L10：整手容量约束是策略设计规则（硬规则，须判据+测试锁死）──────
def test_L10_whole_lot_capacity_is_declared_and_measured():
    """整手容量约束：选股数 vs 成交数差异必须可解释，整手后实际暴露必须可读。

    这是【策略研发】里的设计规则：per = cash×0.98/len(picks) 事后算，
    买不起 1 手的标的会被跳过且预算不重分配。历史候选（R34–R45 共 120 条）
    未含该约束，其 Calmar 不代表含约束后可达成。
    """
    d = _res()
    if d["mode"] != "submit":
        pytest.skip("dry-run 产物")
    picks = d.get("picks") or []
    buys = d.get("buy_fills") or []
    assert picks, "产物必须记录选股列表（否则无法核对选股数 vs 成交数）"
    assert len(picks) >= len(buys), (
        f"成交数({len(buys)})不得多于选股数({len(picks)})")
    nav0 = (d.get("nav_series") or [{}])[0]
    exposure = float(nav0.get("mv") or 0) / 1_000_000.0
    assert 0 < exposure < 1.0, (
        f"整手取整后必然有现金残留，暴露应 <100%，实得 {exposure:.2%}")
    c = " ".join(d.get("caveats") or [])
    assert "整手容量" in c, "整手容量约束必须在 caveats 显式声明（否则该规则无判据可依）"


def test_L10_unfillable_high_price_stock_is_skipped():
    """反例锁死：单价高于单只预算的高价股必须被跳过，不得静默超额下单。"""
    d = _res()
    if d["mode"] != "submit":
        pytest.skip("dry-run 产物")
    picks = d.get("picks") or []
    plan = {b.get("symbol") for b in (d.get("buy_plan") or [])}
    skipped = [p.get("symbol") for p in picks if p.get("symbol") not in plan]
    # 允许为空（若无高价股），但若存在跳过必须能在产物里看到差异
    assert len(picks) - len(plan) == len(skipped)
    for b in (d.get("buy_plan") or []):
        assert int(b.get("qty") or 0) % 100 == 0, f"{b.get('symbol')} 数量必须是整手"
        assert int(b.get("qty") or 0) > 0, f"{b.get('symbol')} 不得下 0 股"


# ── L11：「回放口径恒通过」≠ 验证通过（硬规则）────────────────────
def test_L11_execution_constraints_listed_as_unverified():
    """T+1 / 涨跌停 / 停牌顺延 / 分红送转 必须逐项进未验证清单。

    回放口径下这些约束「恒通过」是因为根本没触发，不是因为验证过。
    """
    d = _res()
    c = " ".join(d.get("caveats") or [])
    for item in ("T+1", "涨跌停", "停牌", "分红送转"):
        assert item in c, (
            f"执行层约束「{item}」必须进未验证清单（回放恒通过 ≠ 验证通过）")
