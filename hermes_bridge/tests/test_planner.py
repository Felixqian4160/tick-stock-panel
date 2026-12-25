"""单元测试：指令 schema 契约 + 规划器（去重 / 限仓 / 加权）。"""
from __future__ import annotations

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from bridge.planner import Limits, build_instructions
from bridge.schema import MAX_SINGLE_RATIO, Instruction, InstructionList

TS = datetime(2026, 12, 16, 15, 0, tzinfo=UTC)


def _ins(**kw):
    base = dict(
        symbol="000001.SZ", action="buy", qty_ratio=0.05,
        signal_source="tsp:signal:ma20_breakout",
        strategy_version="tsp-0.4.4/ma20_breakout@deadbeef",
        timestamp=TS,
    )
    base.update(kw)
    return Instruction(**base)


# ── schema ──────────────────────────────────────────────
def test_instruction_accepts_valid_payload():
    ins = _ins()
    assert ins.symbol == "000001.SZ"
    assert ins.strategy_version.startswith("tsp-")


def test_strategy_version_is_required():
    with pytest.raises(ValidationError):
        _ins(strategy_version=None)


def test_symbol_format_is_enforced():
    with pytest.raises(ValidationError):
        _ins(symbol="600519")          # 缺交易所后缀
    with pytest.raises(ValidationError):
        _ins(symbol="AAPL.US")


def test_signal_source_must_be_reverse_lookupable():
    with pytest.raises(ValidationError):
        _ins(signal_source="ma20_breakout")   # 缺 tsp: 前缀


def test_qty_ratio_is_capped():
    with pytest.raises(ValidationError):
        _ins(qty_ratio=MAX_SINGLE_RATIO + 0.01)


def test_timestamp_must_be_timezone_aware():
    with pytest.raises(ValidationError):
        _ins(timestamp=datetime(2026, 12, 16, 15, 0))


def test_buy_requires_positive_ratio():
    with pytest.raises(ValidationError):
        _ins(action="buy", qty_ratio=0.0)


def test_json_schema_exposes_required_fields():
    schema = Instruction.model_json_schema()
    for field in ("symbol", "action", "qty_ratio", "signal_source",
                  "strategy_version", "timestamp"):
        assert field in schema["properties"], field
    assert set(schema["required"]) >= {
        "symbol", "action", "qty_ratio", "signal_source",
        "strategy_version", "timestamp",
    }


# ── planner ─────────────────────────────────────────────
def _hit(symbol, sid, rank=None, ts="2026-12-16"):
    return {"symbol": symbol, "signal_id": sid, "name": symbol[:6],
            "price_ref": 10.0, "rank": rank, "ts": ts}


def test_duplicate_signals_are_deduped():
    entries = [_hit("000001.SZ", "ma20_breakout"), _hit("000001.SZ", "ma20_breakout")]
    ins, stats, _ = build_instructions(
        as_of="2026-12-16", entries=entries, exits=[], positions={},
        versions={"ma20_breakout": "tsp-0.4.4/ma20_breakout@deadbeef"},
    )
    assert len(ins) == 1
    assert stats["deduped"] == 1


def test_position_cap_truncates_by_rank():
    entries = [_hit(f"{i:06d}.SZ", "s1", rank=i) for i in range(1, 41)]
    ins, stats, _ = build_instructions(
        as_of="2026-12-16", entries=entries, exits=[], positions={},
        versions={"s1": "tsp-0.4.4/s1@deadbeef"},
        # min_ratio=0 隔离掉「碎仓剔除」这条独立规则，只验证条数上限
        limits=Limits(max_positions=30, min_ratio=0.0),
    )
    assert len(ins) == 30
    assert stats["truncated_by_position_cap"] == 10
    assert [i.rank for i in ins] == list(range(1, 31))


def test_dust_positions_below_min_ratio_are_dropped():
    """排名末位的权重低于 min_ratio 时剔除，不生成无法执行的碎仓指令。"""
    entries = [_hit(f"{i:06d}.SZ", "s1", rank=i) for i in range(1, 41)]
    ins, stats, _ = build_instructions(
        as_of="2026-12-16", entries=entries, exits=[], positions={},
        versions={"s1": "tsp-0.4.4/s1@deadbeef"},
        limits=Limits(max_positions=40, min_ratio=0.005),
    )
    assert stats["dropped_below_min"] > 0
    assert len(ins) < 40
    assert all(i.qty_ratio >= 0.005 for i in ins)


def test_total_ratio_never_exceeds_cap():
    entries = [_hit(f"{i:06d}.SZ", "s1", rank=i) for i in range(1, 41)]
    ins, _stats, _ = build_instructions(
        as_of="2026-12-16", entries=entries, exits=[], positions={"600000.SH": 0.30},
        versions={"s1": "tsp-0.4.4/s1@deadbeef"},
        limits=Limits(max_total_ratio=1.0, max_positions=40),
    )
    total = sum(i.qty_ratio for i in ins if i.action == "buy")
    assert total <= 1.0 - 0.30 + 1e-9
    assert all(i.qty_ratio <= MAX_SINGLE_RATIO + 1e-12 for i in ins)


def test_exit_frees_capital_and_emits_sell():
    ins, _, _ = build_instructions(
        as_of="2026-12-16",
        entries=[_hit("000002.SZ", "s1")],
        exits=[_hit("000001.SZ", "ma20_breakdown")],
        positions={"000001.SZ": 0.20},
        versions={"s1": "tsp-0.4.4/s1@deadbeef",
                  "ma20_breakdown": "tsp-0.4.4/ma20_breakdown@cafe0000"},
    )
    actions = {(i.symbol, i.action) for i in ins}
    assert ("000001.SZ", "sell") in actions
    assert ("000002.SZ", "buy") in actions
    sell = next(i for i in ins if i.action == "sell")
    assert sell.qty_ratio == pytest.approx(0.20)


def test_missing_version_refuses_to_emit():
    ins, _, skipped = build_instructions(
        as_of="2026-12-16", entries=[_hit("000001.SZ", "unknown_sig")],
        exits=[], positions={}, versions={},
    )
    assert ins == []
    assert skipped and "strategy_version" in skipped[0]["reason"]


def test_rank_weighting_is_monotonic():
    entries = [_hit(f"{i:06d}.SZ", "s1", rank=i) for i in range(1, 6)]
    ins, _, _ = build_instructions(
        as_of="2026-12-16", entries=entries, exits=[], positions={},
        versions={"s1": "tsp-0.4.4/s1@deadbeef"},
        limits=Limits(max_total_ratio=1.0, max_positions=5),
    )
    ratios = [i.qty_ratio for i in sorted(ins, key=lambda x: x.rank)]
    assert ratios == sorted(ratios, reverse=True)
    assert sum(ratios) <= 1.0 + 1e-9


def test_same_symbol_two_exit_signals_sells_once():
    """回归：茅台同时命中「跌破MA10」和「MACD死叉」时，不能被卖两次（会超卖）。"""
    ins, stats, _ = build_instructions(
        as_of="2026-12-16", entries=[], exits=[
            _hit("600519.SH", "ma10_breakdown"),
            _hit("600519.SH", "macd_dead"),
        ],
        positions={"600519.SH": 0.05},
        versions={"ma10_breakdown": "tsp-0.4.4/ma10_breakdown@aaa",
                  "macd_dead": "tsp-0.4.4/macd_dead@bbb"},
    )
    sells = [i for i in ins if i.action == "sell"]
    assert len(sells) == 1, "同一标的只能有一条卖出指令"
    assert sells[0].qty_ratio == pytest.approx(0.05)   # 等于全部持仓
    assert stats["deduped"] == 1                        # 另一条被合并
    assert "合并" in (sells[0].reason or "")


def test_sell_can_exceed_single_buy_cap():
    """持仓涨到超过 20% 时必须能全额卖出（单票上限只约束买入）。"""
    ins, _, _ = build_instructions(
        as_of="2026-12-16", entries=[], exits=[_hit("600519.SH", "macd_dead")],
        positions={"600519.SH": 0.25},
        versions={"macd_dead": "tsp-0.4.4/macd_dead@bbb"},
    )
    assert ins[0].qty_ratio == pytest.approx(0.25)
    with pytest.raises(ValidationError):
        _ins(action="buy", qty_ratio=0.25)   # 买入仍受限


def test_instruction_list_roundtrip():
    ins, stats, skipped = build_instructions(
        as_of="2026-12-16", entries=[_hit("000001.SZ", "s1", rank=1)],
        exits=[], positions={}, versions={"s1": "tsp-0.4.4/s1@deadbeef"},
    )
    payload = InstructionList(as_of="2026-12-16", generated_at=TS,
                              instructions=ins, summary=stats, skipped=skipped)
    again = InstructionList.model_validate_json(payload.model_dump_json())
    assert again.instructions[0].symbol == "000001.SZ"
    assert again.instructions[0].strategy_version.endswith("@deadbeef")
