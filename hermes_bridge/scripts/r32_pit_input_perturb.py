#!/usr/bin/env python
# ruff: noqa: RUF046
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

import argparse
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
SCRATCH = HERE / "out" / "_pit_perturb"   # 项目内（R77：原写在 ~/.hermes/…/cache/scratch，违反「不写 ~/.hermes」属性）
OUT = HERE / "out" / "pit_input_perturb.json"
GRID = HERE / "out" / "pit_input_grid.json"

YEAR = 2025
CUT_FRAC = 0.6
SEED = 7
# 原始输入列：扰动这些，因子必须由它们重算出来
RAW_INPUTS = ["open", "high", "low", "close", "volume", "amount", "turnover_rate"]

NO_PERTURB = False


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


def _perturb_financials(fin_dir: Path, cut) -> dict:
    """R77 层2 扩展：把「分界日之后才公告」的财务行数值替换为噪声。

    口径：announce_date > cut 的行（公告日之后才可用）不得影响 date <= cut 的因子值。
    对每张表把数值列（Float/Int）替换为均匀噪声；字符串/日期列保持原样。
    """
    rng = np.random.default_rng(SEED)
    stats = {}
    for sub in sorted(p for p in fin_dir.iterdir() if p.is_dir()):
        f = sub / "part.parquet"
        if not f.is_file():
            continue
        df = pl.read_parquet(f)
        dcol = "announce_date" if "announce_date" in df.columns else (
            "report_date" if "report_date" in df.columns else None)
        if dcol is None:
            stats[sub.name] = {"skipped": "无日期列"}
            continue
        num_cols = [c for c, t in zip(df.columns, df.dtypes, strict=True)
                    if t in (pl.Float64, pl.Float32, pl.Int64, pl.Int32, pl.Int16, pl.Int8)
                    and c not in ("announce_date", "report_date", "period_end")]
        after = pl.col(dcol) > str(cut)
        exprs = []
        for c in num_cols:
            noise = pl.Series(c, rng.uniform(1.0, 200.0, df.height), dtype=pl.Float64)
            exprs.append(pl.when(after).then(noise).otherwise(pl.col(c).cast(pl.Float64)).alias(c))
        if exprs:
            df = df.with_columns(exprs)
            df.write_parquet(f)
        stats[sub.name] = {"rows": df.height, "perturbed_cols": len(num_cols),
                           "n_after_cut": int(df.filter(after).height)}
    return stats


def _write_result(payload: dict, no_perturb: bool, year: int, cut_frac: float) -> Path:
    """写单次结果。

    默认配置（2025 / 0.6）仍写既有文件名，保证验收脚本与审计报告不用改；
    其它配置写带参数的文件名，避免互相覆盖。两种模式都往 pit_input_grid.json 追加，
    这样「多分界日 / 多年份」的证据能累积，而不是每次覆盖掉上一次的单点结论。
    """
    out_dir = HERE / "out"
    is_default = (year == YEAR and abs(cut_frac - CUT_FRAC) < 1e-9)
    if is_default:
        p = out_dir / ("pit_input_control.json" if no_perturb else "pit_input_perturb.json")
    else:
        tag = f"{year}_c{int(round(cut_frac * 100)):02d}"
        p = out_dir / f"pit_input_{'control' if no_perturb else 'perturb'}_{tag}.json"
    p.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")

    grid = json.loads(GRID.read_text(encoding="utf-8")) if GRID.is_file() else {"runs": []}
    key = (payload["mode"], payload["year"], payload["cut_frac"])
    runs = [r for r in grid.get("runs", [])
            if (r.get("mode"), r.get("year"), r.get("cut_frac")) != key]
    runs.append({k: v for k, v in payload.items() if k != "changed"})
    runs.sort(key=lambda r: (r["mode"], r["year"], r["cut_frac"]))
    grid = {"runs": runs,
            "note": "每次运行累积；changed 明细留在各自的单次文件里，这里只留计数。"}
    GRID.write_text(json.dumps(grid, ensure_ascii=False, indent=1), encoding="utf-8")
    return p


def main(argv: list[str] | None = None) -> int:
    global NO_PERTURB
    ap = argparse.ArgumentParser(description="PIT 上游输入扰动不变性检验")
    ap.add_argument("--year", type=int, default=YEAR)
    ap.add_argument("--cut-frac", type=float, default=CUT_FRAC,
                    help="分界日在当年交易日中的位置，0.6 = 第 60%% 个交易日之后被扰动")
    ap.add_argument("--no-perturb", action="store_true",
                    help="对照组：不扰动输入，差异必须为 0（证明比对口径有效）")
    ap.add_argument("--perturb-financials", action="store_true",
                    help="R77：同时扰动「announce_date > cut」的财务行（层2 扩到财务输入）")
    a = ap.parse_args(argv)
    NO_PERTURB = a.no_perturb
    year, cut_frac = a.year, a.cut_frac

    sys.path.insert(0, str(PROJECT / "backend"))
    from app.services import factor_values_build as fvb

    src = DATA / "yearly" / f"{year}.parquet"
    if not src.is_file():
        print(f"FAIL 缺 {src}")
        return 2

    tmp = SCRATCH
    if tmp.exists():
        shutil.rmtree(tmp)
    (tmp / "yearly").mkdir(parents=True)

    # 只读依赖必须一起镜像，否则重建出的面板不是生产面板：
    #   user_data/custom_factors → _ensure_factors_registered 读它，缺了 uf_* 因子全部注册不上
    #   financials               → load_fundamental_snapshot 读它，缺了财务因子列全空
    # 实测缺这两个链接时重建只产出 109 个 base 指标列（面板 546 列），
    # 让「扰动差异 0」只证明了 base 指标因果，自定义因子从未被覆盖。
    for dep in ("user_data", "financials"):
        src_dep = DATA / dep
        dst_dep = tmp / dep
        if src_dep.exists() and not dst_dep.exists():
            dst_dep.symlink_to(src_dep)
    print("只读依赖已链接: "
          + ", ".join(d for d in ("user_data", "financials") if (tmp / d).exists()),
          flush=True)

    df = pl.read_parquet(src)
    dates = df["date"].unique().sort()
    cut = dates[int(dates.len() * cut_frac)]
    print(f"[{year} @ {cut_frac}] 分界日 T = {cut}；行数 {df.height}", flush=True)

    fin_stats = None
    if a.perturb_financials and not NO_PERTURB:
        # 财务输入：把 softlink 换成真实副本，扰动「announce_date > cut」的行（R77 层2 扩展）
        dst = tmp / "financials"
        if dst.is_symlink():
            dst.unlink()
        elif dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(DATA / "financials", dst)
        fin_stats = _perturb_financials(dst, cut)
        print("财务扰动:", json.dumps(fin_stats, ensure_ascii=False), flush=True)

    # 暖机年必须与生产**完全一致**：_warmup_years() 由最大回看(525日)推出 3 年。
    # 只复制 2 年时 EMA/RSI 这类长记忆指标的初值不同，会在 T 之前产生
    # 与扰动无关的差异 —— 第一次跑就因此把 54 个因果因子误报成「疑似前视」。
    n_warm = fvb._warmup_years()
    for back in range(1, n_warm + 1):
        p = DATA / "yearly" / f"{year - back}.parquet"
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
    pert.write_parquet(tmp / "yearly" / f"{year}.parquet")

    t0 = time.time()
    # _build_factor_values 自己不做注册（生产是 rebuild_latest_year/rebuild_all_years
    # 先调 _ensure_factors_registered）。漏了这步时 all_factors() 只有 base 指标 →
    # 重算面板只有 109 列，uf_* 自定义因子全缺席。上一次跑漏了这步。
    fvb._ensure_factors_registered(tmp)
    res = fvb._build_factor_values(tmp, year)
    print(f"生产管线重算完成：{time.time() - t0:.1f}s -> {res}", flush=True)

    rebuilt_p = tmp / "factor_values" / f"{year}.parquet"
    if not rebuilt_p.is_file():
        print(f"FAIL 重算产物不存在：{rebuilt_p}")
        return 2

    base = pl.read_parquet(FV / f"{year}.parquet").filter(pl.col("date") <= cut)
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
        "year": year, "cut": str(cut), "cut_frac": cut_frac, "seed": SEED,
        "mode": "control(no perturb)" if NO_PERTURB else "perturbed",
        "perturbed_inputs": present,
        "financials_perturbed": fin_stats,
        "n_rows_compared": int(base.height),
        "n_factors": len(results),
        "n_ok": sum(1 for v in results.values() if v["status"] == "ok"),
        "n_changed": len(changed),
        "n_insufficient": sum(1 for v in results.values() if v["status"] == "insufficient"),
        "changed": [{"factor": k, "max_diff": results[k]["max_diff"],
                     "n": results[k]["n"]} for k in changed[:30]],
        "build_seconds": round(time.time() - t0, 1),
    }
    out_path = _write_result(payload, NO_PERTURB, year, cut_frac)
    print(json.dumps({k: v for k, v in payload.items() if k != "changed"},
                     ensure_ascii=False, indent=1))
    print(f"写入 {out_path.relative_to(HERE)}；网格累计 {GRID.relative_to(HERE)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
