"""R9 原则②：端到端耗时基线（可复现，不是估计值）。

测量四段，每段独立计时，输出 out/r9_speed_baseline.json：
  1. full_audit_r7  —— subprocess 跑 scripts/audit_r7.py 全流程（含 A1 重建、A4 parquet 重算）
  2. build_score    —— subprocess 跑 scripts/build_score.py --window 20（A1 的重建开销）
  3. breadth_parquet—— 直接调 load_breadth_mom_indep，读 8 个 factor_values parquet
  4. simulate       —— 5 offset 的 build_weight_matrix + simulate_indep
  5. load_npy       —— 读 3 个 npy 缓存

用法：../backend/.venv/bin/python scripts/r9_speed_baseline.py [--skip-full]
  --skip-full 跳过最慢的 full_audit_r7（约 6 分钟），只测其余四段
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

BRIDGE = Path(__file__).resolve().parents[1]
OUT = BRIDGE / "out"
sys.path.insert(0, str(BRIDGE / "scripts"))


def timed(label: str, fn) -> tuple[float, object]:
    t0 = time.perf_counter()
    r = fn()
    dt = time.perf_counter() - t0
    print(f"[{label}] {dt:.2f}s", flush=True)
    return dt, r


def run_sub(script: str, args: list[str]) -> float:
    t0 = time.perf_counter()
    r = subprocess.run([sys.executable, str(BRIDGE / "scripts" / script), *args],
                       capture_output=True, text=True, cwd=str(BRIDGE))
    dt = time.perf_counter() - t0
    print(f"[{script} {' '.join(args)}] {dt:.2f}s rc={r.returncode}", flush=True)
    if r.returncode != 0:
        print((r.stderr or "")[-400:], flush=True)
    return dt


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-full", action="store_true")
    a = ap.parse_args()

    res: dict = {"measured_at": time.strftime("%Y-%m-%dT%H:%M:%S")}

    # 5. load npy（最快，先测，顺便拿到数据）
    def _load():
        return (np.load(OUT / "_cache_dates.npy"),
                np.load(OUT / "_cache_ret.npy"),
                np.load(OUT / "_score_icw_w20.npy"),
                np.load(OUT / "_cache_symbols.npy"))

    res["load_npy_sec"], (dates, ret, score, _syms) = timed("load_npy", _load)

    import audit_r7 as audit

    audit.DATES = dates

    # 4. simulate（5 offset）
    def _sim():
        vol = audit.stock_vol_indep(ret, 60)
        ports = {}
        for k in audit.OFFSETS:
            w, cd = audit.build_weight_matrix(score, k, audit.M_POS, vol, "invvol")
            ports[k] = audit.simulate_indep(ret, w, cd)
        return vol, ports

    res["simulate_sec"], _sim_out = timed("simulate_5offset", _sim)

    # 3. breadth parquet 重算
    res["breadth_parquet_sec"], _ = timed(
        "breadth_parquet", lambda: audit.load_breadth_mom_indep(dates))

    # 2. build_score subprocess
    res["build_score_sec"] = run_sub("build_score.py", ["--window", "20",
                                                        "--out", str(OUT / "_r9_probe_score.npy")])

    # 1. full audit_r7
    if a.skip_full:
        res["full_audit_r7_sec"] = None
        res["full_audit_r7_note"] = "skipped by --skip-full"
    else:
        res["full_audit_r7_sec"] = run_sub("audit_r7.py", [])

    # 目标（1/100）
    tgt = {}
    for k, v in res.items():
        if k.endswith("_sec") and isinstance(v, (int, float)) and v:
            tgt[k.replace("_sec", "_target_sec")] = v / 100.0
    res["targets_div100"] = tgt

    (OUT / "r9_speed_baseline.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
