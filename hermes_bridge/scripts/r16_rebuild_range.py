#!/usr/bin/env python
"""R16B — 用 TSP 自带构建器重建年度面板（yearly → factor_values / factor_values_mid）。

放在 hermes_bridge/scripts/（硬约束：只改 hermes_bridge 内文件；数据写到下一级 data/）。
调用 TSP 的 `backend/app/services/factor_values_build.py`（不改它）。

用法（在 hermes_bridge 目录）：
  ../backend/.venv/bin/python scripts/r16_rebuild_range.py --start 2010 --end 2018
  ../backend/.venv/bin/python scripts/r16_rebuild_range.py --latest

用到前一年的 yearly 做暖机（_warmup_years 默认 = ceil(最大回看/242) = 3 年）。
**必须先停 tsp.service**（write_parquet 非原子）。
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
PROJECT = HERE.parent
sys.path.insert(0, str(PROJECT / "backend"))
sys.path.insert(0, str(HERE / "scripts"))

from r16_v053_registry_compat import install as _install_compat  # noqa: E402

_COMPAT = _install_compat()

from app.services.factor_values_build import (  # noqa: E402
    _build_factor_values,
    _build_yearly,
    _ensure_factors_registered,
    _resolve_universe,
)


def run_range(start: int, end: int) -> int:
    data_dir = PROJECT / "data"
    _ensure_factors_registered(data_dir)
    universe = _resolve_universe(data_dir)
    for y in range(start, end + 1):
        yr = _build_yearly(data_dir, y, universe)
        fr = _build_factor_values(data_dir, y)
        print(
            f"{y} yearly rows={yr.get('rows')} cols={yr.get('cols')} "
            f"| fv rows={fr.get('rows')} cols={fr.get('cols')} mid_cols={fr.get('mid_cols')}",
            flush=True,
        )
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", type=int)
    ap.add_argument("--end", type=int)
    ap.add_argument("--latest", action="store_true")
    args = ap.parse_args()
    if args.latest:
        from app.services.factor_values_build import rebuild_latest_year

        print(rebuild_latest_year())
        return 0
    if args.start is None or args.end is None:
        ap.error("--start/--end 或 --latest")
    return run_range(args.start, args.end)


if __name__ == "__main__":
    raise SystemExit(main())
