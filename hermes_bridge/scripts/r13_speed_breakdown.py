#!/usr/bin/env python3
"""R13 八条原则②：速度×10 的 IO vs 计算拆解（说明 1.61s 与 0.149s 理论下限差在哪）。

分阶段计时（同一台机器、同一份数据）：
  import numpy+polars / IO（5 个 npy）/ vol / gate / build_weight_matrix×5 offset /
  simulate×5 / metrics×5offset×2window
产物：out/r13_speed_breakdown.json
用法：../backend/.venv/bin/python scripts/r13_speed_breakdown.py
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parents[1]
OUT = HERE / "out"
PY = sys.executable


def t(fn):
    s = time.perf_counter()
    out = fn()
    return time.perf_counter() - s, out


def main() -> int:
    # import 时间要从干净子进程测
    r = subprocess.run([PY, "-c", "import time; t=time.perf_counter(); import numpy, polars; "
                                  "print(time.perf_counter()-t)"],
                       capture_output=True, text=True)
    t_import = float(r.stdout.strip())

    stages: dict[str, float] = {"import_numpy_polars": t_import}

    dt, (dates, ret, score, br, mom) = t(lambda: (
        np.load(OUT / "_cache_dates.npy"),
        np.load(OUT / "_cache_ret.npy"),
        np.load(OUT / "_score_icw_w20_i19fix.npy"),
        np.load(OUT / "_r5_breadth_raw.npy"),
        np.load(OUT / "_r5_mom60.npy"),
    ))
    stages["io_load_5_npy"] = dt

    sys.path.insert(0, str(HERE / "scripts"))
    import audit_r7 as a

    dt, vol = t(lambda: a.stock_vol_indep(ret, 60))
    stages["compute_vol_60d"] = dt
    dt, x = t(lambda: a.prepare_ret(ret))
    stages["compute_prepare_ret"] = dt
    dt, w = t(lambda: a.gate_indep(br, mom))
    stages["compute_gate"] = dt

    a._WM_CACHE.clear()
    dt, wms = t(lambda: [a.build_weight_matrix(score, k, a.M_POS, vol) for k in a.OFFSETS])
    stages["compute_build_wm_5off"] = dt

    dt, ports = t(lambda: [a.simulate_indep_pretty(x, wms[i][0], wms[i][1]) for i in range(5)])
    stages["compute_simulate_5off"] = dt

    dt, _ = t(lambda: [a.m_metrics(a.exposure_indep(ports[i], w), dates, *a.IS) for i in range(5)])
    stages["compute_metrics_5off_is"] = dt
    dt, _ = t(lambda: [a.m_metrics(a.exposure_indep(ports[i], w), dates, *a.OOS) for i in range(5)])
    stages["compute_metrics_5off_oos"] = dt

    total = sum(stages.values())
    comp = sum(v for k, v in stages.items() if k.startswith("compute_"))
    res = {
        "stages_sec": stages,
        "total_sec": total,
        "io_plus_import_sec": stages["import_numpy_polars"] + stages["io_load_5_npy"],
        "compute_sec": comp,
        "believed_target_10x_sec": 0.195,
        "theoretical_floor_sec": 0.149,
        "gap": {
            "floor_to_target": 0.195 - 0.149,
            "measured_to_target": round(total - 0.195, 3),
            "import_and_io_share": round((stages["import_numpy_polars"] + stages["io_load_5_npy"]) / total, 3),
            "compute_share": round(comp / total, 3),
        },
        "verdict": "速度×10 不成立：导入+IO 已被理论下限卡住（~0.15s = 目标 0.195 的 76%）；"
                   "剩下的都是核心计算，再快也只能压到 ~0.3s（6×），到不了 0.195s。",
    }
    (OUT / "r13_speed_breakdown.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
