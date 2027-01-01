"""端到端装配：TSP 信号库 + 行情 → 结构化指令清单。

只读：本模块只调用 TspClient 的 GET 接口，不写 TSP 任何数据，也不发任何委托。
"""
from __future__ import annotations

from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

from .planner import Limits, build_instructions
from .schema import InstructionList, now_cst
from .signals import (
    ST_UNCLASSIFIED,
    WORDLIST_VERSION,
    SignalDef,
    classify,
    evaluate,
    parse_signals,
)
from .tsp_client import DEFAULT_BASE, TspClient, TspError

PROJECT_ROOT = Path(__file__).resolve().parents[2]  # tick-stock-panel/
POOL_FILE = PROJECT_ROOT / "data" / "universe_813.json"
VERSION_FILE = PROJECT_ROOT / "VERSION"


@dataclass(frozen=True)
class GuardConfig:
    """恒真信号守卫的配置（阶段 A1：阈值配置化 + 双条件）。

    剔除需**同时**满足：
      1) 命中率 >= hit_threshold
      2) |收益区分度| < min_discrimination
    区分度 = 命中组与非命中组的次日收益均值差，在最近 lookback_days 个
    已完成交易日上取平均（详见 ASSUMPTIONS.md CONFLICT-4）。
    """

    hit_threshold: float = 0.90
    min_discrimination: float = 0.002
    lookback_days: int = 10
    # 命中率在小样本上没有统计意义（1 只股票时任何信号命中率非 0 即 100%）。
    # 扫描数低于该值时整个守卫不生效，避免误杀合法的定向信号。
    min_universe: int = 30


def tsp_version() -> str:
    """TSP 项目版本（用于拼 strategy_version 前缀）。"""
    try:
        return VERSION_FILE.read_text(encoding="utf-8").strip().lstrip("v") or "unknown"
    except OSError:
        return "unknown"


def load_pool(path: Path | str = POOL_FILE) -> list[str]:
    import json

    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(data, dict):
        data = data.get("symbols") or data.get("universe") or []
    return [str(s).upper() for s in data if str(s).strip()]


@dataclass(frozen=True)
class RunResult:
    payload: InstructionList
    signals_total: int
    signals_evaluable: int
    guard_report: dict = field(default_factory=dict)
    unclassified: dict = field(default_factory=dict)


def _discrimination(
    defn: SignalDef, series: dict[str, list[dict] | None], symbols: list[str], lookback: int,
) -> tuple[float | None, int]:
    """命中组 vs 非命中组的次日收益均值差（最近 lookback 个已完成交易日）。

    返回 (区分度, 有效天数)。无对照（命中全部标的）时区分度记 0.0 —— 恒真信号
    在统计上无法提供区分度，这正是守卫要剔除的那一类。
    """
    buckets: dict[str, list[tuple[bool, float]]] = {}
    for sym in symbols:
        rows = series.get(sym) or []
        start = max(1, len(rows) - lookback)
        for i in range(start, len(rows) - 1):
            res = evaluate(defn, rows[: i + 1])       # 因果：只用当日及更早
            if res is None:
                continue
            try:
                cur = float(rows[i].get("close"))
                nxt = float(rows[i + 1].get("close"))
            except (TypeError, ValueError):
                continue
            if cur <= 0:
                continue
            d = str(rows[i].get("date") or "")
            buckets.setdefault(d, []).append((bool(res), nxt / cur - 1.0))

    diffs: list[float] = []
    for items in buckets.values():
        hit = [r for h, r in items if h]
        nohit = [r for h, r in items if not h]
        if not hit:
            continue
        if not nohit:
            diffs.append(0.0)                          # 无对照组 → 区分度 0
            continue
        diffs.append(sum(hit) / len(hit) - sum(nohit) / len(nohit))
    if not diffs:
        return None, 0
    return sum(diffs) / len(diffs), len(diffs)


def _clip_as_of(rows: list[dict], as_of: str | None) -> list[dict]:
    """因果裁剪：只保留 date <= as_of 的行，且按日期升序。"""
    if as_of:
        rows = [r for r in rows if str(r.get("date") or "") <= as_of]
    return sorted(rows, key=lambda r: str(r.get("date") or ""))


def _fetch(client: TspClient, symbol: str, days: int, as_of: str | None) -> list[dict] | None:
    """单标的取数；失败重试一次，仍失败返回 None（由调用方计入失败数，不中断整批）。"""
    for attempt in (1, 2):
        try:
            return _clip_as_of(client.daily(symbol, days=days, as_of=as_of), as_of)
        except TspError:
            if attempt == 2:
                return None
    return None


def run(
    *,
    as_of: str | None = None,
    base_url: str = DEFAULT_BASE,
    pool: Iterable[str] | None = None,
    positions: dict[str, float] | None = None,
    limits: Limits | None = None,
    days: int = 60,
    max_symbols: int | None = None,
    workers: int = 4,
    guard: GuardConfig | None = None,
    signal_subset: Iterable[str] | None = None,
) -> RunResult:
    client = TspClient(base_url)
    if not client.health():
        raise TspError(f"TSP 不可用: {base_url}")

    symbols = list(pool) if pool is not None else load_pool()
    if max_symbols:
        symbols = symbols[:max_symbols]

    defs: list[SignalDef] = [s for s in parse_signals(client.signals()) if s.enabled]
    if signal_subset is not None:
        # B3：只读已筛选的候选子集；None = 全量（默认行为不变）
        allowed = {str(x) for x in signal_subset}
        defs = [d for d in defs if d.id in allowed]
    versions = {d.id: d.version(tsp_version()) for d in defs}

    with ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
        series = dict(zip(
            symbols, ex.map(lambda s: _fetch(client, s, days, as_of), symbols), strict=True,
        ))

    resolved_as_of = as_of
    if not resolved_as_of:
        dates = [str(r["date"]) for rows in series.values() if rows
                 for r in rows if r.get("date")]
        resolved_as_of = max(dates) if dates else ""

    per_signal_hits: dict[str, list[dict]] = {}
    skipped_counts: dict[str, int] = {}

    for d in defs:
        hits: list[dict] = []
        for sym in symbols:
            rows = series.get(sym) or []
            if not rows:
                continue
            res = evaluate(d, rows)
            if res is None:
                key = f"{d.id}: 条件字段无值/缺失"
                skipped_counts[key] = skipped_counts.get(key, 0) + 1
                continue
            if not res:
                continue
            last = rows[-1]
            hits.append({
                "symbol": sym,
                "signal_id": d.id,
                "name": last.get("name"),
                "price_ref": last.get("close"),
                "ts": str(last.get("date") or resolved_as_of),
            })
        if hits:
            per_signal_hits[d.id] = hits

    # 恒真信号守卫（A1）：阈值配置化 + 双条件
    #   命中率 >= hit_threshold  且  |收益区分度| < min_discrimination
    # 只对「已过半」的信号计算区分度，避免为全库 124 信号做 O(N_sym×N_day) 求值。
    gcfg = guard or GuardConfig()
    scanned = max(len([s for s in symbols if series.get(s)]), 1)
    entries: list[dict] = []
    exits: list[dict] = []
    placeholders: list[dict] = []
    undirected: list[dict] = []
    guard_rows: list[dict] = []

    for d in defs:
        hits = per_signal_hits.get(d.id, [])
        side, status = classify(d)
        row = {
            "signal_id": d.id, "name": d.name, "kind": d.kind,
            "side": side, "status": status,
            "hit_symbols": len(hits),
            "hit_rate": round(len(hits) / scanned, 6) if hits else 0.0,
            "discrimination": None,
            "excluded": False,
            "reason": "",
        }

        if side is None:
            row["excluded"] = True
            row["reason"] = f"方向不明确（{status}），不生成指令"
            undirected.append({
                "signal_id": d.id, "hit_symbols": len(hits),
                "status": status, "reason": row["reason"],
            })
            guard_rows.append(row)
            continue

        if not hits:
            guard_rows.append(row)
            continue

        if row["hit_rate"] >= gcfg.hit_threshold and scanned >= gcfg.min_universe:
            disc, days = _discrimination(d, series, symbols, gcfg.lookback_days)
            row["discrimination"] = None if disc is None else round(disc, 6)
            row["discrimination_days"] = days
            if disc is None or abs(disc) < gcfg.min_discrimination:
                row["excluded"] = True
                row["reason"] = (
                    f"恒真占位信号：命中 {row['hit_rate']:.0%} 且收益区分度不足"
                    f"（|{0.0 if disc is None else disc:.4f}| < {gcfg.min_discrimination}）"
                )
                placeholders.append({
                    "signal_id": d.id, "hit_symbols": len(hits),
                    "hit_rate": row["hit_rate"],
                    "discrimination": row["discrimination"],
                    "reason": row["reason"],
                })
                guard_rows.append(row)
                continue

        for h in hits:
            if side == "buy":
                entries.append(h)
            else:
                exits.append(h)
        guard_rows.append(row)

    evaluable = len(per_signal_hits) - len(placeholders) - len(undirected)

    # A1：剔除信号的命中率分布（每次运行都落盘）
    exc_rates = [p["hit_rate"] for p in placeholders]

    def _pct(vals: list[float], q: float) -> float | None:
        if not vals:
            return None
        s = sorted(vals)
        idx = min(len(s) - 1, max(0, round(q * (len(s) - 1))))
        return round(s[idx], 6)

    guard_report = {
        "generated_at": now_cst().isoformat(),
        "as_of": resolved_as_of or "",
        "wordlist_version": WORDLIST_VERSION,
        "thresholds": {
            "hit_threshold": gcfg.hit_threshold,
            "min_discrimination": gcfg.min_discrimination,
            "lookback_days": gcfg.lookback_days,
            "min_universe": gcfg.min_universe,
        },
        "guard_active": scanned >= gcfg.min_universe,
        "guard_skipped_reason": (
            "" if scanned >= gcfg.min_universe
            else f"扫描标的 {scanned} < min_universe {gcfg.min_universe}，命中率无统计意义，守卫未启用"
        ),
        "symbols_scanned": scanned,
        "signals_in_library": len(defs),
        "signals_with_hits": len(per_signal_hits),
        "excluded_count": len(placeholders),
        "excluded": placeholders,
        "hit_rate_distribution": {
            "population": len(guard_rows),
            "min": _pct([r["hit_rate"] for r in guard_rows], 0.0),
            "p25": _pct([r["hit_rate"] for r in guard_rows], 0.25),
            "median": _pct([r["hit_rate"] for r in guard_rows], 0.5),
            "p75": _pct([r["hit_rate"] for r in guard_rows], 0.75),
            "max": _pct([r["hit_rate"] for r in guard_rows], 1.0),
            "excluded_mean": (round(sum(exc_rates) / len(exc_rates), 6) if exc_rates else None),
            "excluded_min": (round(min(exc_rates), 6) if exc_rates else None),
            "excluded_max": (round(max(exc_rates), 6) if exc_rates else None),
        },
        "signals": sorted(guard_rows, key=lambda r: -r["hit_rate"]),
    }

    # A2：未命中词表的新信号（全库扫描，不限于当日有命中）
    unclassified_list = []
    known_undirected_list = []
    for d in defs:
        side, status = classify(d)
        if side is not None:
            continue
        item = {
            "signal_id": d.id, "name": d.name, "kind": d.kind,
            "column": d.column,
            "hit_symbols": len(per_signal_hits.get(d.id, [])),
        }
        if status == ST_UNCLASSIFIED:
            unclassified_list.append(item)
        else:
            known_undirected_list.append(item)

    unclassified = {
        "generated_at": now_cst().isoformat(),
        "as_of": resolved_as_of or "",
        "wordlist_version": WORDLIST_VERSION,
        "count": len(unclassified_list),
        "unclassified": unclassified_list,
        "known_undirected_count": len(known_undirected_list),
        "known_undirected": known_undirected_list,
    }

    instructions, stats, skipped = build_instructions(
        as_of=resolved_as_of or "",
        entries=entries, exits=exits,
        positions={k.upper(): float(v) for k, v in (positions or {}).items()},
        versions=versions,
        limits=limits,
        generated_at=now_cst(),
    )

    # 跳过的信号按原因聚合，避免 813 行噪声
    skipped_signals = [
        {"signal_id": k.split(":")[0], "reason": k.split(": ", 1)[-1], "symbols": v}
        for k, v in sorted(skipped_counts.items(), key=lambda kv: -kv[1])[:50]
    ]
    stats["signals_in_library"] = len(defs)
    stats["signals_with_hits"] = evaluable
    stats["symbols_scanned"] = len(symbols)
    stats["symbols_failed_fetch"] = sum(1 for v in series.values() if v is None)
    stats["symbols_no_data"] = sum(1 for v in series.values() if v == [])
    stats["excluded_placeholder_signals"] = len(placeholders)
    stats["excluded_undirected_signals"] = len(undirected)
    stats["guard_hit_threshold"] = gcfg.hit_threshold
    stats["guard_min_discrimination"] = gcfg.min_discrimination
    stats["unclassified_signals"] = unclassified["count"]

    payload = InstructionList(
        as_of=resolved_as_of or "",
        generated_at=now_cst(),
        instructions=instructions,
        summary=stats,
        skipped=skipped + placeholders + undirected + skipped_signals,
    )
    return RunResult(
        payload=payload,
        signals_total=len(defs),
        signals_evaluable=evaluable,
        guard_report=guard_report,
        unclassified=unclassified,
    )
