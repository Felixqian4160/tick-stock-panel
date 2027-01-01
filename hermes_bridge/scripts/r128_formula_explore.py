#!/usr/bin/env python3
"""R128 —— 公式组合探索（§5.5）：随机 AST 生成 → 三窗口 IC → 查重 → BH-FDR → 披露。

预注册：PREREG_FORMULA_EXPLORATION.md（运算符集合 / 复杂度上限 / 种子 / 阈值 固定）
用法：../backend/.venv/bin/python scripts/r128_formula_explore.py --n 200
产物：out/r128_formula_explore.json
"""
from __future__ import annotations

import argparse
import json
import math
import random
from pathlib import Path

import numpy as np
import polars as pl

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parent
FV = ROOT / "data" / "factor_values"
OUT = HERE / "out"

SEED = 20270101
MAX_OPS = 5
MAX_DEPTH = 3
MAX_FIELDS = 4
WINDOWS = (5, 10, 20, 60)
INPUTS = ["open", "high", "low", "close", "volume", "amount", "turnover_rate", "prev_close",
          "ma5", "ma10", "ma20", "ma60", "vol_ma5", "high_60d", "low_60d", "atr_14"]
FWD = 20
MIN_STOCKS = 30
IC_WINDOWS = {"train_2020_2024": ("2020-01-01", "2024-12-31"),
              "oos_2025_2026": ("2025-01-01", "2026-12-11"),
              "holdout_2026": ("2026-01-01", "2026-12-11")}
IC_HOLD = 0.02


# ---------------- AST ----------------
def rand_node(rng: random.Random, depth: int, ops: list[int], fields: set[str]) -> tuple:
    """ops[0] = 剩余运算符预算；fields 记录用到的输入字段。"""
    if depth >= MAX_DEPTH or ops[0] <= 0:
        f = rng.choice(INPUTS)
        fields.add(f)
        return ("f", f)
    kind = rng.choice(["u", "t", "r", "cs", "b", "b"])
    if kind in ("u", "t", "cs"):
        ops[0] -= 1
        child = rand_node(rng, depth + 1, ops, fields)
        op = rng.choice(["log", "sqrt", "square", "abs", "sign"]) if kind == "u" else \
            (rng.choice(["diff", "pct", "diff2"]) if kind == "t" else "cs_rank")
        return (kind, op, child)
    if kind == "r":
        ops[0] -= 1
        child = rand_node(rng, depth + 1, ops, fields)
        return ("r", rng.choice(["mean", "std", "rank"]), child, rng.choice(WINDOWS))
    # binary
    ops[0] -= 1
    a = rand_node(rng, depth + 1, ops, fields)
    b = rand_node(rng, depth + 1, ops, fields)
    return ("b", rng.choice(["+", "-", "*", "/"]), a, b)


def render(n: tuple) -> str:
    k = n[0]
    if k == "f":
        return n[1]
    if k == "u":
        return f"{n[1]}({render(n[2])})"
    if k == "t":
        return f"{n[1]}({render(n[2])})"
    if k == "cs":
        return f"cs_rank({render(n[2])})"
    if k == "r":
        return f"ts_{n[1]}({render(n[2])},{n[3]})"
    return f"({render(n[2])} {n[1]} {render(n[3])})"


def to_expr(n: tuple) -> pl.Expr:
    k = n[0]
    if k == "f":
        return pl.col(n[1]).cast(pl.Float64)
    if k == "u":
        x = to_expr(n[2])
        op = n[1]
        if op == "log":
            return pl.when(x > 0).then(x.log()).otherwise(None)
        if op == "sqrt":
            return pl.when(x >= 0).then(x.sqrt()).otherwise(None)
        if op == "square":
            return x * x
        if op == "abs":
            return x.abs()
        return x.sign()
    if k == "t":
        x = to_expr(n[2])
        if n[1] == "diff":
            return x - x.shift(1).over("symbol")
        if n[1] == "pct":
            return x / x.shift(1).over("symbol") - 1
        d = x - x.shift(1).over("symbol")
        return d - d.shift(1).over("symbol")
    if k == "cs":
        x = to_expr(n[2])
        return x.rank("average").over("date") / x.count().over("date")
    if k == "r":
        x = to_expr(n[2])
        w = n[3]
        if n[1] == "mean":
            return x.rolling_mean(w).over("symbol")
        if n[1] == "std":
            return x.rolling_std(w).over("symbol")
        return x.rolling_rank(w).over("symbol") / w
    a, b, op = to_expr(n[2]), to_expr(n[3]), n[1]
    if op == "+":
        return a + b
    if op == "-":
        return a - b
    if op == "*":
        return a * b
    return pl.when(b.abs() > 1e-12).then(a / b).otherwise(None)


def ic_stats(ic: np.ndarray) -> dict:
    ic = ic[np.isfinite(ic)]
    if ic.size < 2:
        return {"n_dates": int(ic.size), "ic_mean": None, "ic_ir": None}
    sd = float(ic.std(ddof=1))
    return {"n_dates": int(ic.size), "ic_mean": float(ic.mean()),
            "ic_ir": float(ic.mean() / sd) if sd > 0 else None}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=200)
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--out", default="r128_formula_explore.json")
    a = ap.parse_args()

    frames = []
    for y in range(2019, 2027):
        f = FV / f"{y}.parquet"
        if f.is_file():
            cols = ["symbol", "date", *INPUTS]
            frames.append(pl.read_parquet(f, columns=cols).with_columns(pl.col("date").cast(pl.Utf8)))
    df = pl.concat(frames).sort(["symbol", "date"])
    df = df.with_columns((pl.col("close").shift(-FWD).over("symbol") / pl.col("close") - 1.0).alias("fwd"))

    rng = random.Random(a.seed)
    seen: dict[str, tuple] = {}
    tried = 0
    generated = []
    while len(generated) < a.n and tried < a.n * 20:
        tried += 1
        ops = [MAX_OPS]
        fields: set[str] = set()
        node = rand_node(rng, 0, ops, fields)
        if len(fields) > MAX_FIELDS:
            continue
        s = render(node)
        if s in seen:
            continue
        seen[s] = node
        generated.append((s, node))

    res = {"round": "R128", "prereg": "PREREG_FORMULA_EXPLORATION.md", "seed": a.seed,
           "n_generated": len(generated), "n_tried": tried,
           "windows": {k: list(v) for k, v in IC_WINDOWS.items()}, "formulas": []}

    for s, node in generated:
        try:
            sub = df.with_columns(to_expr(node).alias("f"))
        except Exception as e:  # noqa: BLE001
            res["formulas"].append({"ast": s, "error": str(e)[:120]})
            continue
        per = {}
        ic_train = None
        for wname, (lo, hi) in IC_WINDOWS.items():
            w = sub.filter((pl.col("date") >= lo) & (pl.col("date") <= hi))
            w = w.filter(pl.col("f").is_not_null() & pl.col("fwd").is_not_null())
            if w.height == 0:
                per[wname] = {"n_dates": 0}
                continue
            g = w.group_by("date").agg([pl.len().alias("n"),
                                        pl.corr("fwd", "f", method="spearman").alias("ic")]).filter(
                pl.col("n") >= MIN_STOCKS)
            ic = g["ic"].drop_nulls().to_numpy()
            per[wname] = ic_stats(ic)
            if wname == "train_2020_2024":
                ic_train = ic
        res["formulas"].append({"ast": s, "per": per,
                                "_ic_train": ic_train if ic_train is not None else np.array([])})

    # 查重（IC 序列相关 > 0.95 → 等价路径）
    kept: list[dict] = []
    n_dup = 0
    for f in res["formulas"]:
        if "error" in f:
            continue
        ic = f.pop("_ic_train", None)
        if ic is None or ic.size < 30:
            continue
        dup = False
        for k in kept:
            kic = k.get("_ic_train")
            if kic is None or kic.size != ic.size:
                continue
            m = np.isfinite(ic) & np.isfinite(kic)
            if m.sum() > 30 and float(np.corrcoef(ic[m], kic[m])[0, 1]) > 0.95:
                dup = True
                break
        if dup:
            n_dup += 1
            continue
        f["_ic_train"] = ic
        kept.append(f)
    res["n_dup_by_ic"] = n_dup

    # IC 门槛 + BH-FDR
    passed = []
    pvals = []
    for f in kept:
        per = f["per"]
        vals = [per.get(w, {}).get("ic_mean") for w in IC_WINDOWS]
        if any(v is None for v in vals):
            continue
        same_pos = all(v > 0 for v in vals)
        hold = abs(vals[2])
        if same_pos and hold >= IC_HOLD:
            passed.append({"ast": f["ast"], "ic_train": vals[0], "ic_oos": vals[1],
                           "ic_holdout": vals[2], "ic_ir_holdout": per["holdout_2026"].get("ic_ir")})
        ir = per["holdout_2026"].get("ic_ir")
        if ir is not None:
            pvals.append((f["ast"], math.erfc(abs(ir) / math.sqrt(2))))
    res["n_passed_ic"] = len(passed)
    res["passed_ic"] = passed

    n_p = len(pvals)
    rejects = []
    if n_p:
        order = sorted(pvals, key=lambda kv: kv[1])
        for i, (ast, p) in enumerate(order, start=1):
            if p <= 0.10 * i / n_p:
                rejects.append({"ast": ast, "p": p, "rank": i})
    res["bh"] = {"n": n_p, "q": 0.10, "n_reject": len(rejects), "rejects": rejects}

    for f in kept:
        f.pop("_ic_train", None)
    res["formulas"] = kept
    res["disclosure"] = {
        "n_generated": len(generated), "n_dup_ast": tried - len(generated),
        "n_dup_ic": n_dup, "n_passed_ic": len(passed), "n_passed_harness": 0,
        "n_accept": 0, "false_positive_expectation": round(0.05 * len(generated), 1),
    }
    (OUT / a.out).write_text(
        json.dumps(res, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    print(json.dumps({"n_generated": len(generated), "n_dup_ic": n_dup,
                      "n_passed_ic": len(passed), "bh_reject": res["bh"]["n_reject"],
                      "top": passed[:3]}, ensure_ascii=False)[:700])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
