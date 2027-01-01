#!/usr/bin/env python3
"""R20：把 PIT 打分矩阵（_score_r20_pit_k25l120.npy）注入 TSP，创建 PIT trunc 策略变体。

与 R12 完全相同的口径（冻结）：区间 2025-01-01~2026-12-11、fees 0.0002 + slippage 5bps、
max_positions=50、等权、symbols=1337、mode=position、holding_days=20、matching=open_t+1。

写入范围（白名单）：
  · data/ext_data/hb_r20_pit_score/   （新表）
  · 策略变体经 TSP API /api/strategies/code/save 创建（由 TSP 自己落盘）

用法: ../backend/.venv/bin/python scripts/r20_tsp_build.py
"""
from __future__ import annotations

import json
import shutil
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np
import polars as pl

BRIDGE = Path(__file__).resolve().parents[1]
OUT = BRIDGE / "out"
PROJECT = BRIDGE.parent
EXT_ID = "hb_r20_pit_score"
EXT_DIR = PROJECT / "data" / "ext_data" / EXT_ID
SCORE = OUT / "_score_r20_pit_k25l120.npy"
BASE = "http://127.0.0.1:3018"
SRC_ID = "custom_hb_r7_full_i19fix"
NEW_ID = "custom_hb_r20_pit_trunc"


def call(path: str, body: dict, timeout: float = 60.0) -> dict:
    req = urllib.request.Request(f"{BASE}{path}", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def build_ext() -> int:
    dates = np.load(OUT / "_cache_dates.npy")
    syms = [str(s) for s in np.load(OUT / "_cache_symbols.npy")]
    score = np.load(SCORE)
    if score.shape != (dates.size, len(syms)):
        raise SystemExit(f"轴不匹配: {score.shape} vs {(dates.size, len(syms))}")

    if EXT_DIR.exists():
        shutil.rmtree(EXT_DIR)
    (EXT_DIR / "timeseries").mkdir(parents=True, exist_ok=True)

    cfg = {
        "id": EXT_ID,
        "label": "R20 PIT ICW25 复合分（w20 K25 L120 lag21，PIT panel，150 小市值宇宙）",
        "mode": "timeseries",
        "fields": [
            {"name": "score", "dtype": "float", "label": f"{EXT_ID}_score"},
            {"name": "rank", "dtype": "float", "label": f"{EXT_ID}_rank"},
        ],
        "description": "hermes_bridge R20：与 _score_r20_pit_k25l120.npy 逐位一致（PIT panel out/unified_variants/panel_w20）",
        "symbol_map": {}, "code_map": {},
        "market_level": False,
    }
    (EXT_DIR / "config.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2),
                                        encoding="utf-8")

    n_written = n_days = 0
    for i, d in enumerate(dates):
        row = score[i]
        ok = np.flatnonzero(np.isfinite(row))
        if ok.size == 0:
            continue
        v = row[ok]
        order = np.argsort(-v, kind="mergesort")
        rank = np.empty(v.size, dtype=np.float64)
        rank[order] = np.arange(1, v.size + 1)
        s = np.array(syms)[ok]
        df = pl.DataFrame({
            "symbol": s, "score": v.astype(np.float64), "rank": rank,
            "code": [x[:6] for x in s],
        })
        p = EXT_DIR / "timeseries" / f"date={d}"
        p.mkdir(parents=True, exist_ok=True)
        df.write_parquet(p / "part.parquet")
        n_written += df.height
        n_days += 1
    print(f"[ext] {EXT_ID}: {n_days} 分区 / {n_written} 行")
    return 0


def make_strategy() -> str:
    src = (PROJECT / "data" / "strategies" / "custom" / f"{SRC_ID}.py").read_text(encoding="utf-8")
    t = src.replace("ext_hb_r7_score_i19fix_score", f"ext_{EXT_ID}_score")
    t = t.replace(f'"{SRC_ID}"', f'"{NEW_ID}"')
    t = t.replace(SRC_ID, NEW_ID)
    return t


def save_strategy(code: str) -> None:
    body = {"code": code, "strategy_id": NEW_ID, "target_source": "custom",
            "mode": "update", "name": "r20 pit trunc",
            "description": "R20 PIT：宇宙+复合分+双闸门（trunc），打分列 hb_r20_pit_score"}
    try:
        r = call("/api/strategies/code/save", body)
    except urllib.error.HTTPError as e:
        if e.code in (400, 404):
            body["mode"] = "create"
            r = call("/api/strategies/code/save", body)
        else:
            raise
    print(f"[save] {NEW_ID}: {json.dumps(r, ensure_ascii=False)[:160]}")


def main() -> int:
    build_ext()
    save_strategy(make_strategy())
    print("[reload]", json.dumps(call("/api/strategies/reload", {}), ensure_ascii=False)[:300])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
