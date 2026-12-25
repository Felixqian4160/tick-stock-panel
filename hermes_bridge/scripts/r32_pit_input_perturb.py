#!/usr/bin/env python
"""R32 层 3：**上游输入**扰动不变性（真正的端到端 PIT 检验）。

为什么需要这一层：
  层 2 扰动的是「已算好的因子列」，只能证明「算完之后不再变」——
  几乎没有证据力。真正的因果检验必须扰动**上游原始输入**（close/volume/amount…），
  然后用**生产管线**重算因子值，再看 T 之前的结果是否改变。

做法
----
1. 复制 data/yearly/{2024,2025}.parquet 到临时目录（2024 是暖机年）
2. 把 2025 中 date > T 的行，其原始输入列替换为随机噪声
3. 调用生产函数 backend/app/services/factor_values_build._build_factor_values(临时目录, 2025)
4. 逐因子逐行比对「date <= T」的因子值与原生产面板
   - max_diff == 0 → 该因子在 T 之前完全不依赖未来输入
   - max_diff > 0  → 该因子读取了未来数据（前视）

输出：hermes_bridge/out/pit_input_perturb.json（供 PIT_CAUSALITY_AUDIT.md 引用）
"""
from __future__ import annotations

import json
import shutil
import sys
import time
from pathlib import Path

import numpy as np
import polars as pl

HERE = Path(__file__).resolve().parents[1]
PROJECT = HERE.parent
DATA = PROJECT / "data"
FV = DATA / "factor_values"
SCRATCH = Path("/home/felix/.hermes/profiles/buffett/cache/scratch/pit_perturb")
OUT = HERE / "out" / "pit_input_perturb.json"

YEAR = 2025
CUT_FRAC = 0.6
SEED = 7
# 原始输入列：扰动这些，因子必须由它们重算出来
RAW_INPUTS = ["open", "high", "low", "close", "volume", "amount", "turnover_rate"]


NO_PERTURB = "--no-perturb" in sys.argv


def _perturb(df: pl.DataFrame, cut, present: list[str]) -> pl.DataFrame:
    rng = np.random.default_rng(SEED)
    after = pl.col("date") > cut
    exprs = []
    for c in present:
        if c in ("volume", "amount"):
            noise = pl.Series(c, rng.uniform(1e5, 1e9, df.height), dtype=pl.Float64)
        else:
            noise = pl.Series(c, rng.uniform(1.0, 200.0, df.height), dtype=pl.Float64)
        exprs.append(
            pl.when(after).then(noise).otherwise(pl.col(c).cast(pl.Float64)).alias(c)
        )
    return df.with_columns(exprs)


def main() -> int:
    sys.path.insert(0, str(PROJECT / "backend"))
    from app.services import factor_values_build as fvb  # noqa: E402

    src = DATA / "yearly" / f"{YEAR}.parquet"
    if not src.is_file():
        print(f"FAIL 缺 {src}")
        return 2

    tmp = SCRATCH
    if tmp.exists():
        shutil.rmtree(tmp)
    (tmp / "yearly").mkdir(parents=True)

    df = pl.read_parquet(src)
    dates = df["date"].unique().sort()
    cut = dates[int(dates.len() * CUT_FRAC)]
    print(f"分界日 T = {cut}；行数 {df.height}", flush=True)

    # 暖机年必须与生产**完全一致**：_warmup_years() 由最大回看(525日)推出 3 年。
    # 只复制 2 年时 EMA/RSI 这类长记忆指标的初值不同，会在 T 之前产生
    # 与扰动无关的差异 —— 第一次跑就因此把 54 个因果因子误报成「疑似前视」。
    n_warm = fvb._warmup_years()
    for back in range(1, n_warm + 1):
        p = DATA / "yearly" / f"{YEAR - back}.parquet"
        if p.is_file():
            shutil.copy2(p, tmp / "yearly" / p.name)

    if NO_PERTURB:
        present = [c for c in RAW_INPUTS if c in df.columns]
        pert = df
        print("对照组模式：不扰动输入（用于验证暖机一致时差异必须为 0）", flush=True)
    else:
        present = [c for c in RAW_INPUTS if c in df.columns]
        pert = _perturb(df, cut, present)
        print(f"已扰动 {len(present)} 个输入列：{present}", flush=True)
    pert.write_parquet(tmp / "yearly" / f"{YEAR}.parquet")

    t0 = time.time()
    res = fvb._build_factor_values(tmp, YEAR)
    print(f"生产管线重算完成：{time.time() - t0:.1f}s -> {res}", flush=True)

    rebuilt_p = tmp / "factor_values" / f"{YEAR}.parquet"
    if not rebuilt_p.is_file():
        print(f"FAIL 重算产物不存在：{rebuilt_p}")
        return 2

    base = pl.read_parquet(FV / f"{YEAR}.parquet").filter(pl.col("date") <= cut)
    new = pl.read_parquet(rebuilt_p).filter(pl.col("date") <= cut)
    keys = ["symbol", "date"]
    both = base.select([*keys]).join(new.select([*keys]), on=keys, how="inner")
    base = base.join(both, on=keys, how="inner").sort(keys)
    new = new.join(both, on=keys, how="inner").sort(keys)
    print(f"T 之前可比对行数 {base.height}", flush=True)

    factor_cols = [c for c in base.columns
                   if c not in ("symbol", "date", "quote_ts") and c in new.columns]
    results = {}
    for c in factor_cols:
        x = base[c].to_numpy().astype(float)
        y = new[c].to_numpy().astype(float)
        m = np.isfinite(x) & np.isfinite(y)
        if m.sum() < 100:
            results[c] = {"status": "insufficient", "n": int(m.sum())}
            continue
        d = np.abs(x[m] - y[m])
        mx = float(d.max())
        results[c] = {"status": "ok" if mx == 0.0 else "CHANGED",
                      "max_diff": mx, "n": int(m.sum())}

    changed = sorted([k for k, v in results.items() if v["status"] == "CHANGED"],
                     key=lambda k: -results[k]["max_diff"])
    payload = {
        "year": YEAR, "cut": str(cut), "seed": SEED,
        "perturbed_inputs": present,
        "n_rows_compared": int(base.height),
        "n_factors": len(results),
        "n_ok": sum(1 for v in results.values() if v["status"] == "ok"),
        "n_changed": len(changed),
        "n_insufficient": sum(1 for v in results.values() if v["status"] == "insufficient"),
        "changed": [{"factor": k, "max_diff": results[k]["max_diff"],
                     "n": results[k]["n"]} for k in changed[:30]],
        "build_seconds": round(time.time() - t0, 1),
    }
    out_path = (HERE / "out" / "pit_input_control.json") if NO_PERTURB else OUT
    payload["mode"] = "control(no perturb)" if NO_PERTURB else "perturbed"
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in payload.items() if k != "changed"},
                     ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
