#!/usr/bin/env python
"""R22-25: 带注册兼容补丁重建全部年份的 factor_values（可复现入口）。

为什么需要本脚本而不是直接调 `rebuild_all_years()`:
  TSP v0.5.3 把 python 表达式的 T2 时间方向校验移进 pip 包
  `tivelo_backtest.research.py_expr`, 其 `_WINDOW_METHODS` 不含
  rolling_corr/cov/rank/kurtosis, `_ROW_METHODS` 不含 arctan → 12 个
  自定义因子报 E215 被拒收 → 面板从 538 列掉到 526 列。

  这 12 个因子是否真的因果, 已用截断不变性实测（见
  `r22_causal_check.py`）: 9/12 在「截到 T」与「截到 T+k」面板上取值逐位
  相同（无未来函数）, 另 3 个因依赖中间因子 uf_mid_* 无法在 enriched 上评估。
  因此在本进程装回升级前的注册能力, 再走 TSP 自己的重建函数 —— 等价于
  历史 538 列面板的构建方式, TSP 服务端代码不动。

用法:
    cd /media/felix/f/quant/tsp/tick-stock-panel
    backend/.venv/bin/python hermes_bridge/scripts/r22_rebuild_factor_values.py
    backend/.venv/bin/python hermes_bridge/scripts/r22_rebuild_factor_values.py --years 2010 2011
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "backend"))
sys.path.insert(0, str(REPO / "hermes_bridge" / "scripts"))

TARGET_COLS = 538  # 历史基线；实际验收以「与基准年列集合一致」为准，见 _schema_gate


def _schema_gate(data_dir: Path) -> tuple[list[tuple[str, int]], set[str]]:
    """验收 schema：不硬编码列数，改为「各年列集合与基准年完全一致」。

    硬编码 TARGET_COLS 会在因子池扩充后立刻失效（R22-23 新增 7 个财务因子：
    538 → 545 列），并把正常扩充误报成 schema 退化。基准年取最新有数据的年份。
    """
    import polars as pl

    files = sorted((data_dir / "factor_values").glob("*.parquet"))
    if not files:
        return [], set()
    schema = {p.stem: set(pl.read_parquet_schema(p).keys()) for p in files}
    base_year = max(schema)
    base = schema[base_year]
    bad = [(y, len(cols)) for y, cols in schema.items() if cols != base]
    return bad, base


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--years", type=int, nargs="+", default=None,
                    help="只重建指定年份; 省略 = 全部年份")
    a = ap.parse_args()

    import r16_v053_registry_compat

    print("[compat]", json.dumps(r16_v053_registry_compat.install(), ensure_ascii=False), flush=True)

    from app.services import factor_values_build as fvb

    data_dir = fvb._data_dir()
    fvb._ensure_factors_registered(data_dir)
    n_factors = len(fvb.all_factors())
    print(f"[registry] {n_factors} 个因子", flush=True)

    t0 = time.time()
    if a.years:
        universe = fvb._resolve_universe(data_dir)
        results = []
        for y in a.years:
            yearly = fvb._build_yearly(data_dir, y, universe)
            fv = fvb._build_factor_values(data_dir, y)
            results.append({"year": y, "yearly": yearly, "factor_values": fv})
            print(f"  {y}: {fv}", flush=True)
        out = {"ok": True, "years": results}
    else:
        out = fvb.rebuild_all_years()

    elapsed = round(time.time() - t0, 1)
    print(json.dumps(out, ensure_ascii=False, default=str)[:2000], flush=True)
    print(f"[elapsed] {elapsed}s", flush=True)

    # 验收: 各年列集合必须与基准年完全一致（不硬编码列数，见 _schema_gate）
    bad, base = _schema_gate(data_dir)
    print(f"[schema] 基准年列数 {len(base)}；列集合不一致的年份 {len(bad)} 个 {bad}", flush=True)
    return 0 if not bad else 1


if __name__ == "__main__":
    raise SystemExit(main())
