#!/usr/bin/env python3
"""R77 — 每个候选策略的净值曲线（重跑各轮 lab，捕获 run_candidate 的逐日收益 → NAV）。

背景：R52 搜索日志（120 条候选）只存了指标（CAGR/MDD/Sharpe/Calmar），没有净值序列。
本脚本重跑 R34–R45 各 lab，用同一 `simulate()`（r29_candidates），把每个候选
`run_candidate` 返回的 `is_daily_mean` / `oos_daily_mean`（5 offset 均值日收益）
cumprod 成 NAV，写入 out/r77_candidate_nav.parquet 与 out/r77_candidate_nav_summary.json。

只读：lab 的 JSON 输出被重定向到临时目录，不覆盖 out/ 既有产物。
用法：../backend/.venv/bin/python scripts/r77_candidate_nav.py
"""
from __future__ import annotations

import importlib
import json
import sys
import tempfile
from pathlib import Path

import numpy as np
import polars as pl

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "scripts"))
import r29_candidates as r29  # noqa: E402

LABS = [
    "r34_external_lab", "r35_valuation_lab", "r36_express_lab", "r37_forecast_lab",
    "r38_behavioral_lab", "r39_analyst_lab", "r40_neutral_lab", "r41_fullu_lab",
    "r42_swlab", "r43_event_lab", "r44_notice_lab", "r45_indcap_lab",
]


def main() -> int:
    base = r29.load()
    dates = base["dates"]
    is_m = r29.window_mask(dates, r29.IS_RANGE)
    oos_m = r29.window_mask(dates, r29.OOS_RANGE)

    rows: list[dict] = []
    summary: list[dict] = []
    for modname in LABS:
        try:
            mod = importlib.import_module(modname)
        except Exception as exc:  # noqa: BLE001
            print(f"skip {modname}: {type(exc).__name__}: {exc}", flush=True)
            continue
        tmp = Path(tempfile.mkdtemp(prefix="r77_nav_"))
        if hasattr(mod, "OUT"):
            mod.OUT = tmp
        # lab 的 OUT 同时用于读缓存（_cache_ret.npy 等）：把 out/ 的 npy/parquet 软链进 tmp
        for p in (HERE / "out").glob("*.npy"):
            (tmp / p.name).symlink_to(p)
        for p in (HERE / "out").glob("*.parquet"):
            (tmp / p.name).symlink_to(p)
        captured: list[dict] = []
        orig = mod.run_candidate

        def _wrap(cand, data, vol, _orig=orig, _cap=captured):
            r = _orig(cand, data, vol)
            _cap.append(r)
            return r

        mod.run_candidate = _wrap
        # R42–R45 各有自己的 runner（run_candidate_cap 等）：把模块里所有 run_candidate* 可调用属性都包一层
        for _nm in dir(mod):
            if _nm.startswith("run_candidate"):
                _o = getattr(mod, _nm)
                if callable(_o):
                    def _mk(_f, _cap=captured):
                        def _w(cand, data, vol, _f=_f, _cap=_cap):
                            r = _f(cand, data, vol)
                            _cap.append(r)
                            return r
                        return _w
                    setattr(mod, _nm, _mk(_o))
        # 有些 lab（R41/R42–R45）走 run_with_cost → 内部调 r29.run_candidate：全局也包一层
        _orig_r29 = r29.run_candidate

        def _wrap29(cand, data, vol, _orig=_orig_r29, _cap=captured):
            r = _orig(cand, data, vol)
            _cap.append(r)
            return r

        r29.run_candidate = _wrap29
        try:
            mod.main()
        except SystemExit:
            pass
        except Exception as exc:  # noqa: BLE001
            print(f"lab {modname} error: {type(exc).__name__}: {exc}", flush=True)
        seen_ids = set()
        for r in captured:
            if id(r) in seen_ids:
                continue
            seen_ids.add(id(r))
            nm = r.get("name", "?")
            is_d = np.asarray(r.get("is_daily_mean"))
            oos_d = np.asarray(r.get("oos_daily_mean"))
            if is_d.size and oos_d.size:
                d_is = dates[is_m]
                d_oos = dates[oos_m]
                nav_is = np.cumprod(1.0 + np.nan_to_num(is_d, nan=0.0))
                nav_oos = np.cumprod(1.0 + np.nan_to_num(oos_d, nan=0.0))
                for d, v in zip(d_is, nav_is, strict=True):
                    rows.append({"round": modname, "name": nm, "window": "is",
                                 "date": str(d), "nav": float(v)})
                for d, v in zip(d_oos, nav_oos, strict=True):
                    rows.append({"round": modname, "name": nm, "window": "oos",
                                 "date": str(d), "nav": float(v)})
                summary.append({"round": modname, "name": nm,
                                "is_final": float(nav_is[-1]), "oos_final": float(nav_oos[-1]),
                                "n_is": int(is_d.size), "n_oos": int(oos_d.size)})
        print(f"{modname}: {len(captured)} candidates", flush=True)

    df = pl.DataFrame(rows, schema={"round": pl.Utf8, "name": pl.Utf8, "window": pl.Utf8,
                                    "date": pl.Utf8, "nav": pl.Float64})
    df.write_parquet(HERE / "out" / "r77_candidate_nav.parquet")
    (HERE / "out" / "r77_candidate_nav_summary.json").write_text(
        json.dumps({"schema": "hb.candidate_nav.v1", "n_candidates": len(summary),
                    "n_rows": df.height, "items": summary}, ensure_ascii=False, indent=1),
        encoding="utf-8")
    print(f"WROTE out/r77_candidate_nav.parquet rows={df.height} cands={len(summary)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
