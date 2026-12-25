#!/usr/bin/env python
"""R22-16：修 factor_values 2019/2020/2021（105 列 → 538 列）。

根因（实测）：
  - `backend/app/factors/dsl.py` 的 mtime 是 2026-12-23 05:36，被上游更新重置；
    本地补丁 `ts_sma`/`ts_ema` 进了 dsl.OPERATORS、`scale`/`ts_argmax` 两个算子、
    py_expr 的 rolling_corr/cov/rank/kurtosis 与 .dt 访问器全部丢失。
  - 后果：24 个 custom 因子注册失败（E002 / E215）→ 2019/2020/2021 的
    factor_values 只剩 105 列（base 53 + 内置 52），2026 剩 535 列。
  - 2018 仍是 538 列，说明损坏发生在 05:36 之后。

本脚本用 `scripts/r16_v053_registry_compat.py`（**仅进程内 monkeypatch**，
TSP 源码零改动）把注册能力补回，再调用 TSP 自己的 `_build_factor_values` 重建。
写的是 data/factor_values/，属于已授权的重建类白名单。

用法:
    python r22_fix_factor_values.py --years 2019 2020 2021 2026 --check-only
    python r22_fix_factor_values.py --years 2019 2020 2021 2026
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import polars as pl

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "backend"))
sys.path.insert(0, str(REPO / "hermes_bridge" / "scripts"))

DATA = REPO / "data"
TARGET_COLS = 538


def cols_of(year: int) -> int:
    p = DATA / "factor_values" / f"{year}.parquet"
    return len(pl.read_parquet_schema(p)) if p.exists() else 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--years", type=int, nargs="+", default=[2019, 2020, 2021, 2026])
    ap.add_argument("--check-only", action="store_true")
    a = ap.parse_args()

    print("=== 重建前 ===", flush=True)
    for y in a.years:
        print(f"  {y}: {cols_of(y)} 列", flush=True)

    if a.check_only:
        return 0

    # 装兼容补丁（进程内，不改 TSP 源码）
    import r16_v053_registry_compat

    patched = r16_v053_registry_compat.install()
    print(f"[patch] {patched}", flush=True)

    # 补 scale / ts_argmax —— 直接复用 r22_dsl_compat（已在 2018 golden 上验过
    # 433/433 逐位一致）。它同时把 scale 加进 CROSS_OPERATORS，让
    # compile_formula 的「含窗口操作数先物化成临时列」分级生效；
    # 少了这一步，Polars 嵌套窗口会静默产出整列 null（R22-23 实测 null=185,853）。
    import r22_dsl_compat

    print(f"[patch] {r22_dsl_compat.install_full()}", flush=True)

    from app.services import factor_values_build as fvb

    # 注册表状态
    fvb._ensure_factors_registered(fvb._data_dir())
    n_factors = len(fvb.all_factors())
    print(f"[registry] 注册因子 {n_factors} 个", flush=True)

    for y in a.years:
        print(f"\n=== 重建 {y} ===", flush=True)
        r = fvb._build_factor_values(fvb._data_dir(), y)
        print(f"  {r}", flush=True)
        print(f"  重建后列数 {cols_of(y)}", flush=True)

    print("\n=== 汇总 ===", flush=True)
    for y in a.years:
        c = cols_of(y)
        flag = "OK" if c == TARGET_COLS else ("偏多" if c > TARGET_COLS else "偏少")
        print(f"  {y}: {c} 列  (目标 {TARGET_COLS}) {flag}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
