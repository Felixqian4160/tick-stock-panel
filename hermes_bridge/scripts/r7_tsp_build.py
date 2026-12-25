"""R7 TSP 复现 ①：把模拟器打分矩阵写成 TSP ext_data（Hive 分区，直写）。

产物：data/ext_data/hb_r7_score/{config.json, timeseries/date=YYYY-MM-DD/part.parquet}
字段：symbol / score / rank / code（与现有 w250_K30L250_o0 表结构一致）

要点（工程铁律，来自既有事故）：
  - 必须写 Hive 分区目录 `timeseries/date=YYYY-MM-DD/part.parquet`，扁平文件 TSP 不读；
  - 写前 rmtree 清旧目录，否则 `_frame_cache` 按签名命中旧数据；
  - 打分矩阵的 NaN（不在 150 小市值宇宙内）不写入，避免污染排序。

用法：../backend/.venv/bin/python scripts/r7_tsp_build.py
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import numpy as np
import polars as pl

BRIDGE = Path(__file__).resolve().parents[1]
OUT = BRIDGE / "out"
PROJECT = BRIDGE.parent
EXT_ID = "hb_r7_score"
EXT_DIR = PROJECT / "data" / "ext_data" / EXT_ID


def main() -> int:
    dates = np.load(OUT / "_cache_dates.npy")
    syms = [str(s) for s in np.load(OUT / "_cache_symbols.npy")]
    score = np.load(OUT / "_score_icw_w20.npy")
    if score.shape != (dates.size, len(syms)):
        raise SystemExit(f"轴不匹配: {score.shape} vs {(dates.size, len(syms))}")

    if EXT_DIR.exists():
        shutil.rmtree(EXT_DIR)
    (EXT_DIR / "timeseries").mkdir(parents=True, exist_ok=True)

    cfg = {
        "id": EXT_ID,
        "label": "R7 ICW25 复合分（w20 K25 L120 lag21，150 小市值宇宙）",
        "mode": "timeseries",
        "fields": [
            {"name": "score", "dtype": "float", "label": f"{EXT_ID}_score"},
            {"name": "rank", "dtype": "float", "label": f"{EXT_ID}_rank"},
        ],
        "description": "hermes_bridge R7 复现用：与 _score_icw_w20.npy 逐位一致的横截面复合分",
        "symbol_map": {}, "code_map": {},
        "market_level": False,
    }
    (EXT_DIR / "config.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2),
                                         encoding="utf-8")

    sym_arr = np.array(syms)
    n_written = 0
    n_days = 0
    for i, d in enumerate(dates):
        row = score[i]
        ok = np.flatnonzero(np.isfinite(row))
        if ok.size == 0:
            continue
        v = row[ok]
        # rank：1 = 分最高（与 TSP 语义一致，越小越优先）
        order = np.argsort(-v, kind="mergesort")
        rank = np.empty(v.size, dtype=np.float64)
        rank[order] = np.arange(1, v.size + 1)
        s = sym_arr[ok]
        df = pl.DataFrame({
            "symbol": s,
            "score": v.astype(np.float64),
            "rank": rank,
            "code": [x[:6] for x in s],
        })
        p = EXT_DIR / "timeseries" / f"date={d}"
        p.mkdir(parents=True, exist_ok=True)
        df.write_parquet(p / "part.parquet")
        n_written += df.height
        n_days += 1

    print(f"[ext] {EXT_ID}: {n_days} 分区 / {n_written} 行")
    print(f"[ext] {EXT_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
