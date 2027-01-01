#!/usr/bin/env python
# ruff: noqa: BLE001
"""R22-24: 验证被 E215 拒收的 12 个因子是否真的因果（无未来函数）。

方法（截断不变性, truncation invariance）:
  对同一标的同一天 T, 用「只到 T 的面板」和「到 T+k 的面板」分别计算因子,
  T 上的值必须逐位相同。若不同 → 该因子读取了未来数据。

背景:
  `backend/app/factors/py_expr.py` 把 T2 时间方向校验委托给
  `tivelo_backtest.research.py_expr.temporal_error`, 它无法静态证明
  rolling_corr/cov/rank/kurtosis 与 arctan 只用历史 → 报 E215。
  `hermes_bridge/scripts/r16_v053_registry_compat.py` 把这几个方法登记为
  后向安全(它们在 polars 语义上确实只看过去 n 行 + 元素级 arctan)。
  本脚本用实测数据验证该登记是否正确 —— 不成立就不装兼容补丁。

用法:
    cd backend && ../backend/.venv/bin/python ../hermes_bridge/scripts/r22_causal_check.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import polars as pl

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "backend"))
sys.path.insert(0, str(REPO / "hermes_bridge" / "scripts"))

# 当前在源码头里注册失败的 12 个因子（2010 面板缺失列）
TARGETS = [
    "uf_acad_p_season", "uf_alph_alpha052_v2", "uf_alpha101_084",
    "uf_alpha_custom_kurt_filter", "uf_gith_kurt21_returns", "uf_gith_pvcorr_21",
    "uf_quan_buy_pressure", "uf_quan_hf_pv_corr_21", "uf_talib_beta",
    "uf_talib_correl", "uf_talib_covar", "uf_talib_linearreg_angle",
]

CUT_DATES = 6  # 尾部再切掉的天数（足够覆盖最长窗口）


def load_formula(fid: str) -> str | None:
    p = REPO / "data" / "user_data" / "custom_factors" / f"{fid}.json"
    if not p.exists():
        return None
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None
    return d.get("formula")


def load_lang(fid: str) -> str:
    p = REPO / "data" / "user_data" / "custom_factors" / f"{fid}.json"
    try:
        return (json.loads(p.read_text(encoding="utf-8")).get("lang") or "polars").lower()
    except Exception:
        return "polars"


def main() -> int:
    import r16_v053_registry_compat

    print("[compat]", r16_v053_registry_compat.install(), flush=True)

    from app.factors import dsl

    # 取一段有代表性的面板: 2018 年 60 只标的, 足够覆盖 250 日窗口
    files = sorted((REPO / "data" / "kline_daily_enriched").glob("date=2018-*"))
    syms = None
    frames = []
    for f in files:
        fr = pl.read_parquet(f / "part.parquet")
        if syms is None:
            syms = sorted(fr["symbol"].unique().to_list())[:60]
        frames.append(fr.filter(pl.col("symbol").is_in(syms)))
    panel = pl.concat(frames, how="diagonal_relaxed").sort(["symbol", "date"])
    print(f"[panel] rows={panel.height:,} symbols={len(syms)} days={panel['date'].n_unique()}", flush=True)

    dates = panel["date"].unique().sort().to_list()
    cut_date = dates[-CUT_DATES - 1]
    full = panel
    truncated = panel.filter(pl.col("date") <= cut_date)

    ok_cnt = bad_cnt = skip_cnt = 0
    for fid in TARGETS:
        formula = load_formula(fid)
        if not formula:
            print(f"  SKIP {fid}: 找不到公式", flush=True)
            skip_cnt += 1
            continue
        compiled = dsl.compile_formula(formula)
        if not compiled.ok:
            # python/polars 表达式走 py_expr 编译器（E215 守卫就在这里）
            from app.factors import py_expr as pe

            compiled = pe.compile_python_expression(formula)
        if not compiled.ok:
            errs = [e.message for e in compiled.errors][:1]
            print(f"  SKIP {fid}: 编译失败 {errs}", flush=True)
            skip_cnt += 1
            continue
        a = compiled.frame_transform(full)
        b = compiled.frame_transform(truncated)
        if a is None or b is None:
            print(f"  SKIP {fid}: frame_transform 返回 None", flush=True)
            skip_cnt += 1
            continue
        col = dsl.FACTOR_COLUMN
        av = a.filter(pl.col("date") == cut_date).select(["symbol", col])
        bv = b.filter(pl.col("date") == cut_date).select(["symbol", col])
        joined = av.join(bv, on="symbol", how="inner", suffix="_trunc")
        diff = joined.filter(
            (pl.col(col).is_null() != pl.col(col + "_trunc").is_null())
            | ((pl.col(col) - pl.col(col + "_trunc")).abs() > 1e-12)
        )
        n = joined.height
        bad = diff.height
        if bad == 0 and n > 0:
            print(f"  OK   {fid}: {n} 行截断不变（无未来函数）", flush=True)
            ok_cnt += 1
        else:
            print(f"  FAIL {fid}: {bad}/{n} 行随未来数据变化 → 有前视", flush=True)
            bad_cnt += 1

    print(f"\n[结论] 因果通过 {ok_cnt} / 前视 {bad_cnt} / 跳过 {skip_cnt}", flush=True)
    return 0 if bad_cnt == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
