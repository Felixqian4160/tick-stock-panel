"""命令行入口：给定日期 → 结构化操作指令清单（只输出，不下单）。

用法:
    python -m bridge.cli --date 2026-12-16 --positions positions.json
    python -m bridge.cli --date 2026-12-16 --max-symbols 813 --out out.json
    python -m bridge.cli --print-schema          # 导出指令 JSON Schema

退出码: 0 = 成功产出（含 0 条指令的情况仍算成功，但会打印警告）; 2 = 运行错误。
所有异常都在这里收敛成一行可读错误，不向外抛 traceback。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .planner import Limits
from .runner import PROJECT_ROOT, GuardConfig, load_pool, run
from .schema import Instruction, InstructionList
from .tsp_client import DEFAULT_BASE, TspError


def _load_positions(path: str | None) -> dict[str, float]:
    if not path:
        return {}
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(data, dict) and "positions" in data:
        data = data["positions"]
    if isinstance(data, list):
        out = {}
        for row in data:
            out[str(row["symbol"])] = float(row.get("ratio") or row.get("qty_ratio") or 0)
        return out
    if not isinstance(data, dict):
        raise ValueError("positions 文件必须是对象或数组")
    # 允许 `_说明` 之类以 _ 开头的注释键（示例文件就带一个）
    return {str(k).upper(): float(v) for k, v in data.items() if not str(k).startswith("_")}


def _load_signal_subset(path: str | None) -> list[str] | None:
    """B3：读取 validated_signals.json 的候选子集；空子集必须显式报错，不得静默产出 0 条。"""
    if not path:
        return None
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    cands = data.get("candidates") or []
    ids = [str(c["signal_id"]) for c in cands if isinstance(c, dict) and c.get("signal_id")]
    if not ids:
        raise ValueError(
            f"候选子集为空（{data.get('conclusion', 'B2 判定无解')}）；"
            "如需按全量运行请去掉 --signal-subset"
        )
    return ids


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="bridge.cli", description="TSP 信号 → 结构化指令清单（只输出）")
    ap.add_argument("--date", default="", help="信号日期 YYYY-MM-DD；留空取最新交易日")
    ap.add_argument("--positions", default="", help="持仓文件（JSON，symbol→比例）")
    ap.add_argument("--pool", default="", help="股票池文件（默认 TSP 的 universe_813.json）")
    ap.add_argument("--max-symbols", type=int, default=0, help="只扫前 N 只（0 = 全池）")
    ap.add_argument("--max-positions", type=int, default=30)
    ap.add_argument("--max-total-ratio", type=float, default=1.0)
    ap.add_argument("--days", type=int, default=60, help="取多少日行情用于求值")
    ap.add_argument("--base-url", default=DEFAULT_BASE)
    ap.add_argument("--guard-hit-threshold", type=float, default=0.90,
                    help="恒真守卫条件一：命中率阈值（默认 0.90）")
    ap.add_argument("--guard-min-discrimination", type=float, default=0.002,
                    help="恒真守卫条件二：收益区分度下限（默认 0.002 = 0.2pp）")
    ap.add_argument("--report-dir", default="out",
                    help="guard_report.json / unclassified_signals.json 输出目录")
    ap.add_argument("--signal-subset", default="",
                    help="只读 validated_signals.json 的候选子集（默认全量）")
    ap.add_argument("--out", default="", help="输出文件路径；留空打印到 stdout")
    ap.add_argument("--print-schema", action="store_true", help="打印指令 JSON Schema 后退出")
    ap.add_argument("--quiet", action="store_true", help="不打印摘要行")
    a = ap.parse_args(argv)

    if a.print_schema:
        print(json.dumps({
            "Instruction": Instruction.model_json_schema(),
            "InstructionList": InstructionList.model_json_schema(),
        }, ensure_ascii=False, indent=2))
        return 0

    try:
        positions = _load_positions(a.positions)
        subset = _load_signal_subset(a.signal_subset)
        pool = load_pool(a.pool) if a.pool else load_pool()
        res = run(
            as_of=a.date or None,
            base_url=a.base_url,
            pool=pool,
            positions=positions,
            limits=Limits(max_total_ratio=a.max_total_ratio, max_positions=a.max_positions),
            days=a.days,
            max_symbols=a.max_symbols or None,
            guard=GuardConfig(
                hit_threshold=a.guard_hit_threshold,
                min_discrimination=a.guard_min_discrimination,
            ),
            signal_subset=subset,
        )
    except TspError as e:
        print(f"[错误] TSP 调用失败: {e}", file=sys.stderr)
        return 2
    except (OSError, ValueError, KeyError) as e:
        print(f"[错误] 输入/配置问题: {e}", file=sys.stderr)
        return 2

    payload = res.payload.model_dump_json(indent=2)
    if a.out:
        Path(a.out).write_text(payload, encoding="utf-8")
    else:
        print(payload)

    # A1/A2：每次运行都把守卫报告与未分类清单落盘（不依赖 --out）
    rdir = Path(a.report_dir)
    if not rdir.is_absolute():
        rdir = PROJECT_ROOT / "hermes_bridge" / rdir
    try:
        rdir.mkdir(parents=True, exist_ok=True)
        (rdir / "guard_report.json").write_text(
            json.dumps(res.guard_report, ensure_ascii=False, indent=2), encoding="utf-8",
        )
        (rdir / "unclassified_signals.json").write_text(
            json.dumps(res.unclassified, ensure_ascii=False, indent=2), encoding="utf-8",
        )
    except OSError as e:
        print(f"[警告] 报告写入失败（{rdir}）: {e}", file=sys.stderr)

    if not a.quiet:
        s = res.payload.summary
        n = len(res.payload.instructions)
        print(
            f"[完成] as_of={res.payload.as_of} 指令 {n} 条 "
            f"(买 {sum(1 for i in res.payload.instructions if i.action == 'buy')} / "
            f"卖 {sum(1 for i in res.payload.instructions if i.action == 'sell')}) "
            f"总买入仓位 {s.get('buy_ratio_total', 0):.2%} "
            f"去重 {s.get('deduped', 0)} 截断 {s.get('truncated_by_position_cap', 0)} "
            f"信号库 {res.signals_total} 个（有命中 {res.signals_evaluable}）"
            f" 未分类 {s.get('unclassified_signals', 0)}",
            file=sys.stderr,
        )
        if n == 0:
            print("[警告] 当日 0 条指令（可能无信号命中或数据缺失）", file=sys.stderr)
        if a.out:
            print(f"[输出] {a.out}", file=sys.stderr)
        else:
            print(f"[输出] stdout（PROJECT_ROOT={PROJECT_ROOT}）", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
