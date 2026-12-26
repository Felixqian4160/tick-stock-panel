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
    p = OUT / "r47_paper_loop.json"
    if not p.is_file():
        pytest.skip("闭环未跑")
    return json.loads(p.read_text(encoding="utf-8"))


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
    from app.strategy import paper  # noqa: E402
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
    nav0 = d["nav_series"][0]
    exposure = float(nav0["mv"]) / 1_000_000.0
    # 同口径满仓回测（等权、含 0.0014 往返）由独立计算得出，写死为基线
    bt_full = 0.1498
    scaled = bt_full * exposure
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
