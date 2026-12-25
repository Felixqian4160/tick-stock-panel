#!/usr/bin/env python3
"""R16 二、老因子审计（433 uf_*）→ out/r16_factor_audit.json。

审计项：命名合规 / 公式重复 / 数值重复（|ρ|>0.999）/ 冗余（|ρ|>0.8）/
缺文档·缺参数·缺单位 / 非因果静态扫描（forward-shift tokens）/ 前视反例筛查（IC 异常）/
公式-实现一致性（引用的列是否存在、算子是否可识别）。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import polars as pl

HERE = Path(__file__).resolve().parents[1]
OUT = HERE / "out"
sys.path.insert(0, str(HERE / "scripts"))


def main() -> int:
    sch = pl.read_parquet_schema(HERE.parent / "data" / "factor_values" / "2025.parquet")
    all_cols = set(sch.keys())
    uf = [c for c in sch if c.startswith("uf_")]
    js = {}
    for f in (HERE.parent / "data" / "user_data" / "custom_factors").glob("*.json"):
        d = json.loads(f.read_text(encoding="utf-8"))
        js[d["id"]] = d

    # ── 1) 元数据审计 ──
    naming_bad = [c for c in uf if not re.fullmatch(r"uf_[a-z0-9_]+", c)]
    desc_missing = [c for c in uf if not (js.get(c, {}).get("description") or "").strip()]
    group_missing = [c for c in uf if not (js.get(c, {}).get("group") or "").strip()]
    formula_missing = [c for c in uf if not (js.get(c, {}).get("formula") or "").strip()]
    # 公式相同（去空白后）
    norm = lambda s: re.sub(r"\s+", "", s or "")  # noqa: E731
    fc = {}
    for c in uf:
        k = norm(js.get(c, {}).get("formula"))
        if k:
            fc.setdefault(k, []).append(c)
    dup_formula = [v for v in fc.values() if len(v) > 1]

    # ── 2) 静态因果扫描 ──
    fwd_pat = re.compile(r"shift\s*\(\s*-|lead\s*\(|future|forward")
    causal_suspect = [c for c in uf if fwd_pat.search(js.get(c, {}).get("formula") or "")]

    # ── 3) 公式引用列是否存在 / 算子可识别 ──
    col_ref_missing, unknown_ops = [], {}
    # dsl 算子名（从 TSP dsl.py 的 OPERATORS 块抽取，只读）
    op_names = set()
    dsl_path = HERE.parent / "backend" / "app" / "factors" / "dsl.py"
    if dsl_path.exists():
        txt = dsl_path.read_text(encoding="utf-8")
        m = re.search(r"OPERATORS[^=]*=\s*\{(.*?)\n\}", txt, re.S)
        if m:
            op_names = set(re.findall(r'"([a-z0-9_]+)"\s*:', m.group(1)))
    common_methods = {"over", "shift", "rolling_mean", "rolling_std", "rolling_sum", "rolling_min",
                      "rolling_max", "rolling_apply", "rolling_median", "rolling_quantile", "ewm_mean",
                      "clip", "abs", "fill_null", "fill_nan", "rank", "diff", "pct_change", "log",
                      "sqrt", "exp", "is_null", "is_not_null", "is_finite", "cast", "alias", "filter", "col",
                      "min_horizontal", "max_horizontal", "arctan", "is_infinite", "lit", "month", "year",
                      "when", "then", "otherwise", "not_", "null_count", "std", "mean", "sum", "max",
                      "min", "count", "cum_sum", "cum_max", "cum_min", "rolling_var", "rolling_corr",
                      "rolling_cov", "rolling_skew", "rolling_kurtosis", "shift_and_fill", "fill",
                      "rolling", "apply", "map", "pow", "isnan", "isinf", "clip_str", "rolling_rank",
                      "interpolate", "drop_nans", "replace", "where", "nan", "mean_horizontal"}
    # 中间量列也要算「可用列」：否则会误报引用 mid_* 的因子
    mid_cols = set()
    for mp in sorted((HERE.parent / "data" / "factor_values_mid").glob("*.parquet"))[-1:]:
        import polars as _pl

        mid_cols |= set(_pl.read_parquet_schema(mp))
    known_cols = set(all_cols) | mid_cols

    # 裸标识符里的列名（只认已知前缀，避免把函数名/参数名误判成列）
    COL_PREFIX = re.compile(r"^(uf_|mid_|std_|tv_)")
    for c in uf:
        f_ = js.get(c, {}).get("formula") or ""
        for col in re.findall(r'ctx\.col\("([^"]+)"\)', f_):
            if col not in known_cols:
                col_ref_missing.append({"factor": c, "col": col})
        # 补：DSL 裸列名引用（此前只查 ctx.col("..")，漏掉了 15 条引用
        # 不存在的 uf_mid_* 的因子 —— 这些因子在当前面板下根本算不出来）
        for tok in re.findall(r"[A-Za-z_][A-Za-z0-9_]*", f_):
            if COL_PREFIX.match(tok) and tok not in known_cols:
                if not any(x["factor"] == c and x["col"] == tok for x in col_ref_missing):
                    col_ref_missing.append({"factor": c, "col": tok})
        for mm in re.finditer(r"\.([a-zA-Z_][a-zA-Z0-9_]*)\(", f_):
            nm = mm.group(1)
            if nm not in common_methods and nm not in op_names:
                unknown_ops.setdefault(nm, 0)
                unknown_ops[nm] += 1
        if "ctx." in f_ and "dsl" not in (js.get(c, {}).get("lang") or ""):
            pass

    # ── 4) 数值相关：数值重复 & 冗余 ──
    # 采样：2024 年 8 个 IS 日期 × 全 1337 只
    dates_np = np.load(OUT / "_cache_dates.npy").astype(str)
    _dd = (pl.scan_parquet(HERE.parent / "data" / "factor_values" / "2024.parquet")
           .select(pl.col("date").cast(pl.String)).unique().collect().to_series().sort().to_list())
    sdates = [str(_dd[i]) for i in np.linspace(0, len(_dd) - 1, 8).astype(int)]
    print("sample dates", sdates[0], sdates[-1], len(sdates))
    lf = (pl.scan_parquet(HERE.parent / "data" / "factor_values" / "2024.parquet")
          .filter(pl.col("date").cast(pl.String).is_in(sdates))
          .select(["date", "symbol", *uf]))
    df = lf.collect().to_pandas()
    print("df", df.shape)
    mat = df.groupby('date')[uf].rank(pct=True).to_numpy(dtype=np.float64)
    C = pd.DataFrame(mat).corr().to_numpy(copy=True)  # noqa: N806
    np.fill_diagonal(C, 0.0)
    C = np.nan_to_num(C, nan=0.0)  # noqa: N806
    iu = np.triu_indices(len(uf), 1)
    vals = C[iu]
    pairs = list(zip(iu[0].tolist(), iu[1].tolist(), vals.tolist()))  # noqa: B905
    red = [(uf[a], uf[b], round(float(r), 4)) for a, b, r in pairs if abs(r) > 0.8]
    dup = [(uf[a], uf[b], round(float(r), 4)) for a, b, r in pairs if abs(r) > 0.999]
    # 每因子 top 相关
    maxc = np.abs(C).max(axis=1)
    topc = np.abs(C).argmax(axis=1)
    redundancy_pairs = [{"a": a, "b": b, "rho": r} for a, b, r in red]

    # ── 5) 前视反例筛查：factor 与 fwd1 的截面 IC 异常（|IC|>0.2 记号）──
    ret = np.load(OUT / "_cache_ret.npy")
    syms = [str(s) for s in np.load(OUT / "_cache_symbols.npy")]
    sidx = {s: i for i, s in enumerate(syms)}
    didx = {d: i for i, d in enumerate(dates_np)}
    ic_rows = []
    for i_d, d in enumerate(sdates):  # noqa: B007
        sub = df[df["date"].astype(str) == d]
        if sub.empty:
            continue
        t = didx.get(d)
        if t is None or t + 1 >= ret.shape[0]:
            continue
        cols = [sidx.get(s, -1) for s in sub["symbol"].tolist()]
        fwd = np.array([ret[t + 1, c] if c >= 0 else np.nan for c in cols])
        M = sub[uf].to_numpy(dtype=float)  # noqa: N806
        for k in range(len(uf)):
            x = M[:, k]
            ok = np.isfinite(x) & np.isfinite(fwd)
            if ok.sum() > 50:
                ic_rows.append((uf[k], float(np.corrcoef(x[ok], fwd[ok])[0, 1])))
    ic_s = pd.Series([x[1] for x in ic_rows]).groupby([x[0] for x in ic_rows]).mean()
    ic_suspect = ic_s[ic_s.abs() > 0.2].to_dict()

    res = {
        "round": "R16",
        "n_uf": len(uf),
        "metadata_audit": {
            "naming_bad": naming_bad[:50], "n_naming_bad": len(naming_bad),
            "missing_description": len(desc_missing), "missing_group": len(group_missing),
            "missing_formula": len(formula_missing),
            "note": "description 缺失 %d/433 → 词典中以「<group> 因子（无描述）」占位" % len(desc_missing),  # noqa: UP031
        },
        "duplicates": {
            "textual_formula_dups": [v for v in dup_formula][:50],
            "numeric_gt_0.999": dup[:50], "n_numeric_gt_0.999": len(dup),
        },
        "redundancy_pairs": redundancy_pairs,
        "n_redundancy_pairs": len(red),
        "max_corr_per_factor": {uf[i]: float(maxc[i]) for i in range(len(uf))},
        "top_corr_partner": {uf[i]: uf[int(topc[i])] for i in range(len(uf))},
        "formula_check": {
            "col_ref_missing": col_ref_missing, "n_col_ref_missing": len(col_ref_missing),
            "unknown_ops": unknown_ops, "dsl_ops_known": len(op_names),
        },
        "causal_static": {"suspect_count": len(causal_suspect), "suspects": causal_suspect[:50]},
        "lookahead_ic_screen": {
            "n_checked": int(ic_s.shape[0]), "mean_abs_ic": float(ic_s.abs().mean()),
            "n_abs_ic_gt_0.2": int((ic_s.abs() > 0.2).sum()),
            "suspects": {k: float(v) for k, v in ic_suspect.items()},
            "note": "截面 IC 与前视无关（正常因子也可能有 IC）；>0.2 只是需要人工复核的筛查阈值",
        },
    }
    (OUT / "r16_factor_audit.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    print("uf", len(uf), "naming_bad", len(naming_bad), "desc_missing", len(desc_missing),
          "dup_formula", len(dup_formula), "num_dup", len(dup), "redundancy", len(red),
          "col_missing", len(col_ref_missing), "unknown_ops", len(unknown_ops),
          "causal_suspect", len(causal_suspect), "ic_suspect", len(ic_suspect))
    print("WROTE out/r16_factor_audit.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
