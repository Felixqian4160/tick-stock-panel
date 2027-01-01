#!/usr/bin/env python3
"""R12-A：把修复后的打分矩阵（I19 fix）注入 TSP，并创建 i19fix 策略变体。

差异点只有一处：打分矩阵从 `_score_icw_w20.npy` 换成 `_score_icw_w20_i19fix.npy`
（候选宇宙不再用未来 20 日可交易性筛）。其它（宇宙 / 双闸门 / MAX_POS）完全不变。

写入范围（白名单）：
  · data/ext_data/hb_r7_score_i19fix/   （新表）
  · 策略变体经 TSP API `/api/strategies/code/save` 创建（由 TSP 自己落盘）

用法: ../backend/.venv/bin/python scripts/r12_tsp_build.py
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
EXT_ID = "hb_r7_score_i19fix"
EXT_DIR = PROJECT / "data" / "ext_data" / EXT_ID
SCORE = OUT / "_score_icw_w20_i19fix.npy"
BASE = "http://127.0.0.1:3018"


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
        "label": "R11 I19-fix ICW25 复合分（w20 K25 L120 lag21，150 小市值宇宙）",
        "mode": "timeseries",
        "fields": [
            {"name": "score", "dtype": "float", "label": f"{EXT_ID}_score"},
            {"name": "rank", "dtype": "float", "label": f"{EXT_ID}_rank"},
        ],
        "description": "hermes_bridge R12：与 _score_icw_w20_i19fix.npy 逐位一致（I19 前视已修）",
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
    return 0


def make_strategy(src_name: str, new_id: str) -> str:
    """把现有策略源码复制成 i19fix 变体：换 score 列名 + 换 id。"""
    src = (PROJECT / "data" / "strategies" / "custom" / f"{src_name}.py").read_text(encoding="utf-8")
    t = src.replace("ext_hb_r7_score_score", f"ext_{EXT_ID}_score")
    t = t.replace(f'"{src_name}"', f'"{new_id}"')
    return t


def save_strategy(new_id: str, code: str, name: str, desc: str) -> None:
    body = {"code": code, "strategy_id": new_id, "target_source": "custom",
            "mode": "update", "name": name, "description": desc}
    try:
        r = call("/api/strategies/code/save", body)
    except urllib.error.HTTPError as e:
        if e.code in (400, 404):
            body["mode"] = "create"
            r = call("/api/strategies/code/save", body)
        else:
            raise
    print(f"[save] {new_id}: {json.dumps(r, ensure_ascii=False)[:160]}")


def main() -> int:
    build_ext()
    pairs = [
        ("custom_hb_r7_full", "custom_hb_r7_full_i19fix", "r7 full i19fix",
         "R12 I19-fix：宇宙+复合分+双闸门"),
        ("custom_hb_r7_nogate", "custom_hb_r7_nogate_i19fix", "r7 nogate i19fix",
         "R12 I19-fix ablation"),
    ]
    for src, new, name, desc in pairs:
        code = make_strategy(src, new)
        save_strategy(new, code, name, desc)
    print("[reload]", json.dumps(call("/api/strategies/reload", {}), ensure_ascii=False)[:300])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
