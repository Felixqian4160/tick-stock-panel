#!/usr/bin/env python
"""R6-4：IC 回看窗口 L 扫描（单一维度）—— 唯一尚未扫过、且能改变 alpha 质量的维度。

动机
----
R5/R6-1/R6-2/R6-3 已证明：暴露缩放、基本面、两腿组合、持有期都不能抬高 Calmar 前沿。
这些维度都在「已选定的因子集」之上做文章。而 **L 决定「选哪些因子」**——
它是唯一直接作用于 alpha 质量本身（而非风险分配）的旋钮，且在 R5 冠军配置上从未扫过
（R5 只扫了 w / K / M / 宇宙 / 持有期，L 固定 120）。

已知约束（历史结论，用于解释预期）
- trailing IC 的方向估计极弱（lag20 自相关 −0.02~−0.046），所以 **|IC| 强度**而非符号才是可用信息；
- L 太短 → 每期因子集几乎全换（Jaccard 0.075@L=20），投票无共识；L 需足够长才估得准。

本轮「一维改动」= L ∈ {40, 60, 120, 250}，其余全部沿用 R5 冠军：
w20 / K=25 / 面板内最小市值 150∩813 池 / M50 / 逆波动(1/vol60) / 双闸门 l1=0.3 / hold 20 / lag=21。

对照（规则要求两套）
- (a) 同条件等权全池：从 `out/result_r5.json` 读官方 813 池口径（6.09%/−24.01%）
- (b) 去核心组件消融：L 扫描内 L=120 即为 R5 冠军本身
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

import r5_confirm as rc
from r5_weights import stock_vol

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "out"
PY = "/media/felix/f/quant/tsp/tick-stock-panel/backend/.venv/bin/python"
L_VALUES = (40, 60, 120, 250)
BASE_L = 120
WINDOW = 20


def build(l_val: int) -> Path:
    """调用 build_score.py 生成该 L 的打分矩阵（复用其已测通的实现）。"""
    name = f"_score_icw_w{WINDOW}_L{l_val}.npy"
    dst = OUT / name
    cmd = [PY, str(HERE / "build_score.py"), "--window", str(WINDOW),
           "--l", str(l_val), "--out", name]
    print(f"[build] L={l_val} ...", flush=True)
    r = subprocess.run(cmd, cwd=str(HERE.parent), capture_output=True, text=True, timeout=1800)
    if r.returncode != 0 or not dst.is_file():
        print(f"[build] L={l_val} 失败 rc={r.returncode}\n{r.stderr[-800:]}")
        return dst
    meta = json.loads((OUT / (dst.stem + ".meta.json")).read_text(encoding="utf-8"))
    print(f"[build] L={l_val} ok | finite {meta['score_finite_frac']:.4f} "
          f"| rows {meta['rows_with_score']}", flush=True)
    return dst


def main() -> int:
    ret = np.load(OUT / "_cache_ret.npy")
    dates = np.load(OUT / "_cache_dates.npy")
    raw_b = np.load(OUT / "_r5_breadth_raw.npy")
    rc.VOL = stock_vol(ret, 60)
    b20, mom = rc.build_ctx(dates, raw_b)
    w = rc.gate_dual(b20, mom)          # 双闸门 l1=0.3（R5 冠军）

    # (a) 官方 813 池等权基准
    r5 = json.loads((OUT / "result_r5.json").read_text(encoding="utf-8"))
    row_a = next(r for r in r5["table"] if r["tag"] == "a_equal_pool")
    print(f"[a] 813 池等权  IS {row_a['is_cagr']:+.4f}/{row_a['is_mdd']:+.4f} | "
          f"OOS {row_a['oos_cagr']:+.4f}/{row_a['oos_mdd']:+.4f}")

    rows = []
    for l_val in L_VALUES:
        p = build(l_val)
        if not p.is_file():
            rows.append({"l": l_val, "error": "build failed"})
            continue
        score = np.load(p)
        o = rc.eval_cfg(score, w, ret, dates, 50, "invvol", 0.0)
        o["l"] = l_val
        o["finite_frac"] = float(np.isfinite(score).mean())
        rows.append(o)
        flag = ""
        if (o["oos_cagr"] or 0) >= 0.20 and abs(o["oos_mdd"] or 1) <= 0.10:
            flag = "  <== 达B"
        elif (o["oos_cagr"] or 0) >= 0.15 and abs(o["oos_mdd"] or 1) <= 0.08:
            flag = "  <== 达A"
        print(f"  L={l_val:4d} | IS {o['is_cagr']:+.4f}/{o['is_mdd']:+.4f} "
              f"C={o['is_calmar']:+.3f} | OOS {o['oos_cagr']:+.4f}/{o['oos_mdd']:+.4f} "
              f"Sh={o['oos_sharpe']:+.3f} C={o['oos_calmar']:+.3f}{flag}", flush=True)

    ok_rows = [r for r in rows if "error" not in r]
    ok_rows.sort(key=lambda r: -(r["is_calmar"] or -9))
    best = ok_rows[0]
    base = next(r for r in ok_rows if r["l"] == BASE_L)
    improved = (best["is_calmar"] or 0) > (base["is_calmar"] or 0) + 0.02
    verdict = {
        "round": "R6-4",
        "change": "IC 回看窗口 L 扫描（单一维度），其余沿用 R5 冠军",
        "is_selected_l": best["l"],
        "is_calmar": best["is_calmar"], "oos_calmar": best["oos_calmar"],
        "baseline_l": BASE_L,
        "baseline_is_calmar": base["is_calmar"],
        "baseline_oos_calmar": base["oos_calmar"],
        "bench_a": {"is_cagr": row_a["is_cagr"], "is_mdd": row_a["is_mdd"],
                    "oos_cagr": row_a["oos_cagr"], "oos_mdd": row_a["oos_mdd"]},
        "verdict": ("L 在 IS 上有效（抬高了前沿）→ 进入 OOS 复核" if improved
                    else "L 在 IS 上无增量 → 否决，前沿未抬高"),
        "table": rows,
    }
    (OUT / "r6_icw.json").write_text(json.dumps(verdict, ensure_ascii=False, indent=2),
                                     encoding="utf-8")
    print("\n[IS 选优] L=", best["l"], "|", verdict["verdict"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
