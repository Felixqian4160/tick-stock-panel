"""信号 + 持仓 → 结构化指令清单（只输出，不下单）。

处理顺序（顺序本身是可验证的契约）：
  1. 去重：同一 (symbol, signal_source) 只保留最新一条；同一标的的多个买入信号
     合并为一条，保留最强（名次最靠前）的那个 signal_source，其余记入 merged_from。
  2. 先卖后买：命中卖出信号且在持仓中的标的生成 sell，释放的额度给买入。
  3. 排名加权：买入额度按名次递减分配，w_i ∝ (n - i)，再归一到可用额度。
  4. 上限截断：单票不超过 MAX_SINGLE_RATIO、总仓位不超过 max_total_ratio、
     条数不超过 max_positions；超出部分按名次从弱到强裁掉，并计入统计。
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from .schema import MAX_SINGLE_RATIO, Instruction, now_cst


@dataclass(frozen=True)
class Limits:
    max_total_ratio: float = 1.0
    max_positions: int = 30
    min_ratio: float = 0.005


def build_instructions(
    *,
    as_of: str,
    entries: Iterable[dict],
    exits: Iterable[dict],
    positions: dict[str, float],
    versions: dict[str, str],
    limits: Limits | None = None,
    generated_at=None,
) -> tuple[list[Instruction], dict, list[dict]]:
    """返回 (指令列表, 统计, 跳过原因)。

    entries/exits 每条形如：
      {"symbol": "000001.SZ", "signal_id": "ma20_breakout", "name": "平安银行",
       "price_ref": 11.86, "rank": 1, "ts": "2026-12-16T15:00:00+08:00"}
    versions: {signal_id: strategy_version}
    """
    lim = limits or Limits()
    gen_at = generated_at or now_cst()
    stats: dict[str, Any] = {
        "input_entries": 0, "input_exits": 0,
        "deduped": 0, "merged_multi_signal": 0,
        "truncated_by_position_cap": 0, "scaled_by_total_cap": 0,
        "dropped_below_min": 0,
    }
    skipped: list[dict] = []

    # ── 1. 去重 ──────────────────────────────────────────
    ent_in = list(entries)
    exit_in = list(exits)
    stats["input_entries"] = len(ent_in)
    stats["input_exits"] = len(exit_in)

    def _dedupe(rows: list[dict]) -> dict[tuple[str, str], dict]:
        seen: dict[tuple[str, str], dict] = {}
        for r in rows:
            key = (str(r["symbol"]).upper(), str(r["signal_id"]))
            if key in seen:
                stats["deduped"] += 1
                prev = seen[key]
                # 保留较新的一条
                if str(r.get("ts") or "") >= str(prev.get("ts") or ""):
                    seen[key] = r
            else:
                seen[key] = r
        return seen

    ent_map = _dedupe(ent_in)
    exit_map = _dedupe(exit_in)

    # ── 2. 卖出优先（同一标的只卖一次，全额清仓）──────────
    instructions: list[Instruction] = []
    exited: set[str] = set()
    by_exit_symbol: dict[str, list[dict]] = {}
    for (_symbol, _sid), r in exit_map.items():
        by_exit_symbol.setdefault(_symbol, []).append(r)
    for symbol, rows_e in by_exit_symbol.items():
        held = float(positions.get(symbol, 0.0))
        if held <= 0:
            continue
        rows_e.sort(key=lambda x: str(x.get("ts") or ""), reverse=True)
        primary = rows_e[0]
        extras = [x["signal_id"] for x in rows_e[1:]]
        if extras:
            stats["deduped"] += len(extras)
        ver = versions.get(primary["signal_id"])
        if not ver:
            skipped.append({"symbol": symbol, "signal_id": primary["signal_id"],
                            "reason": "缺少 strategy_version，拒绝输出"})
            continue
        reason = f"卖出信号 {primary['signal_id']}"
        if extras:
            reason += f"（合并 {', '.join(extras)}）"
        instructions.append(Instruction(
            symbol=symbol, action="sell", qty_ratio=min(held, 1.0),
            signal_source=f"tsp:signal:{primary['signal_id']}",
            strategy_version=ver, timestamp=gen_at,
            price_ref=primary.get("price_ref"), name=primary.get("name"),
            position_before=held, reason=reason,
        ))
        exited.add(symbol)

    # ── 3. 买入：按标的合并 + 排名加权 ────────────────────
    by_symbol: dict[str, list[dict]] = {}
    for (symbol, _sid), r in ent_map.items():
        if symbol in exited:
            continue
        by_symbol.setdefault(symbol, []).append(r)

    candidates: list[tuple[str, dict, list[str]]] = []
    for symbol, rows in by_symbol.items():
        rows_sorted = sorted(rows, key=lambda x: (x.get("rank") or 10**9, str(x.get("ts") or "")))
        best = rows_sorted[0]
        others = [x["signal_id"] for x in rows_sorted[1:]]
        if others:
            stats["merged_multi_signal"] += 1
        candidates.append((symbol, best, others))

    candidates.sort(key=lambda t: (t[1].get("rank") or 10**9, t[0]))
    if len(candidates) > lim.max_positions:
        stats["truncated_by_position_cap"] = len(candidates) - lim.max_positions
        candidates = candidates[: lim.max_positions]

    held_after_exit = sum(
        float(v) for s, v in positions.items() if s not in exited and float(v) > 0
    )
    available = max(0.0, lim.max_total_ratio - held_after_exit)

    n = len(candidates)
    if n and available > 0:
        raw = [float(n - i) for i in range(n)]
        total = sum(raw)
        ratios = [available * w / total for w in raw]

        # 单票上限：截断后把余量按同一权重再分给未触顶的标的
        for _ in range(8):
            over = [i for i, v in enumerate(ratios) if v > MAX_SINGLE_RATIO]
            if not over:
                break
            stats["scaled_by_total_cap"] += 1
            freed = sum(ratios[i] - MAX_SINGLE_RATIO for i in over)
            for i in over:
                ratios[i] = MAX_SINGLE_RATIO
            room = [i for i, v in enumerate(ratios) if v < MAX_SINGLE_RATIO - 1e-12]
            if not room or freed <= 0:
                break
            wsum = sum(raw[i] for i in room)
            for i in room:
                ratios[i] = min(MAX_SINGLE_RATIO, ratios[i] + freed * raw[i] / wsum)

        for (symbol, best, others), ratio in zip(candidates, ratios, strict=True):
            if ratio < lim.min_ratio:
                stats["dropped_below_min"] += 1
                continue
            ver = versions.get(best["signal_id"])
            if not ver:
                skipped.append({"symbol": symbol, "signal_id": best["signal_id"],
                                "reason": "缺少 strategy_version，拒绝输出"})
                continue
            reason = f"买入信号 {best['signal_id']}"
            if others:
                reason += f"（合并 {', '.join(others)}）"
            instructions.append(Instruction(
                symbol=symbol, action="buy", qty_ratio=round(ratio, 6),
                signal_source=f"tsp:signal:{best['signal_id']}",
                strategy_version=ver, timestamp=gen_at,
                price_ref=best.get("price_ref"), rank=best.get("rank"),
                name=best.get("name"),
                position_before=float(positions.get(symbol, 0.0)),
                reason=reason,
            ))

    stats["output"] = len(instructions)
    stats["buy_ratio_total"] = round(
        sum(i.qty_ratio for i in instructions if i.action == "buy"), 6
    )
    stats["sell_ratio_total"] = round(
        sum(i.qty_ratio for i in instructions if i.action == "sell"), 6
    )
    return instructions, stats, skipped
