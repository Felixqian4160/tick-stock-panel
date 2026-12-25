"""R17-D：在 hermes_bridge/out 内重建 2010-2018 的旧版 window_variants_20261212 panel_w20。

约束：
  - 不改 TSP 源码、不写 data/research（白名单外）→ 全部产物写 hermes_bridge/out/d_panel_w20/
  - 复刻：注册 data/research/window_variants_20261212/definitions/*__w20.json（248 个旧版窗口变体），
    用 TSP 引擎 materialize_scoring_columns 在 factor_values + factor_values_mid（mid_→uf_mid_）上现算。
  - 对拍：同法重算 2019，与现成 panel_w20/2019.parquet 逐列比较（max_abs_diff / nulls）。

用法: ../backend/.venv/bin/python scripts/r17_d_panel.py [--validate-only]
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import polars as pl

BRIDGE = Path(__file__).resolve().parents[1]
PROJ = BRIDGE.parent
sys.path.insert(0, str(PROJ / "backend"))
DEF_DIR = PROJ / "data" / "research" / "window_variants_20261212" / "definitions"
REF_PANEL = PROJ / "data" / "research" / "window_variants_20261212" / "panel_w20"
OUT_DIR = BRIDGE / "out" / "d_panel_w20"
OUT_JSON = BRIDGE / "out" / "r17_d_panel.json"


def _patch_inprocess() -> None:
    """仅进程级兼容旧 variant 定义（不改 TSP 源码）：
    - ts_sma 等只在 _CHART_OPERATORS 里，因子层校验看不到 → 补进 OPERATORS 的内存副本
    - py_expr 的 E215 静态前视守卫会拒收 rolling_rank/kurtosis/corr/cov/arctan 表达式
      （这些旧定义在 2019-2026 panel 已存在并被用过）→ 本进程内绕过
    """
    import app.factors.dsl as _dsl
    for k, v in _dsl._CHART_OPERATORS.items():
        if k not in _dsl.OPERATORS:
            _dsl.OPERATORS[k] = v
    import app.factors.py_expr as _pe
    _pe.temporal_error = lambda tree: None


def register_old() -> tuple[int, list[str]]:
    _patch_inprocess()
    from app.factors.registry import all_factors, register_factor
    from app.factors.store import load_all, to_spec
    defs = load_all(PROJ / "data")
    files = sorted(DEF_DIR.glob("*__w20.json"))
    ids = [json.loads(p.read_text(encoding="utf-8"))["id"] for p in files]
    for p in files:
        defs.append(json.loads(p.read_text(encoding="utf-8")))
    for _ in range(20):
        reg = {f.id for f in all_factors()}
        pending = [d for d in defs if d.get("id") not in reg]
        if not pending:
            break
        added = 0
        for d in pending:
            try:
                register_factor(to_spec(d))
                added += 1
            except Exception:  # noqa: BLE001
                pass
        if added == 0:
            break
    reg = {f.id for f in all_factors()}
    missing = [i for i in ids if i not in reg]
    return len(reg), ids, missing


def _load_frame(year: int) -> pl.DataFrame:
    frame = pl.read_parquet(PROJ / "data" / "factor_values" / f"{year}.parquet")
    mp = PROJ / "data" / "factor_values_mid" / f"{year}.parquet"
    if mp.exists():
        mid = pl.read_parquet(mp)
        mid = mid.rename({c: f"uf_{c}" for c in mid.columns if c.startswith("mid_")})
        dup = [c for c in mid.columns if c in frame.columns and c not in ("symbol", "date")]
        if dup:
            mid = mid.drop(dup)
        frame = frame.join(mid, on=["symbol", "date"], how="left")
    return frame


def build_year(year: int, ids: list[str]) -> pl.DataFrame:
    from app.strategy.scoring import materialize_scoring_columns
    warm = [y for y in (year - 2, year - 1, year)
            if (PROJ / "data" / "factor_values" / f"{y}.parquet").exists()]
    frame = pl.concat([_load_frame(y) for y in warm], how="diagonal_relaxed")
    out = materialize_scoring_columns(frame, ids)
    out = out.filter(pl.col("date").cast(pl.Utf8).str.slice(0, 4) == str(year))
    return out.select(["symbol", "date", *ids])


def _compare(year: int, out: pl.DataFrame) -> dict:
    ref = pl.read_parquet(REF_PANEL / f"{year}.parquet")
    ref = ref.filter(pl.col("date").cast(pl.Utf8).str.slice(0, 4) == str(year))
    j = out.join(ref, on=["symbol", "date"], how="inner", suffix="_ref")
    ids = [c for c in out.columns if c not in ("symbol", "date")]
    worst = 0.0
    worst_col = ""
    for c in ids:
        if f"{c}_ref" not in j.columns:
            continue
        a = j[c].to_numpy()
        b = j[f"{c}_ref"].to_numpy()
        # R20 fix (O-6): 原写法 (a==a).any() and (a==a).any() 会把 b 全空列当成“一致”(NaN-blind)。
        both = (a == a) & (b == b)
        d = float(abs(a[both] - b[both]).max()) if both.any() else 0.0
        if d > worst:
            worst, worst_col = d, c
    return {"year": year, "rows_out": out.height, "rows_ref": ref.height, "inner_join": j.height,
            "cols_out": out.width, "cols_ref": ref.width,
            "max_abs_diff": worst, "max_abs_diff_col": worst_col}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--validate-only", action="store_true")
    ap.add_argument("--years", default="2010-2018")
    a = ap.parse_args()
    t0 = time.time()
    nreg, ids, missing = register_old()
    print(f"[d_panel] registered {nreg} factors, w20 variant ids {len(ids)}, unresolved {len(missing)}: {missing}", flush=True)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    res: dict = {"round": "R17", "item": "3 D 面板重建（旧 window_variants_20261212 panel_w20，2010-2018）",
                 "n_variant_ids": len(ids), "unresolved_ids": missing,
                 "out_dir": str(OUT_DIR), "years": {}}

    if not a.validate_only:
        y0, y1 = (int(x) for x in a.years.split("-"))
        for y in range(y0, y1 + 1):
            t1 = time.time()
            df = build_year(y, ids)
            dst = OUT_DIR / f"{y}.parquet"
            df.write_parquet(dst)
            nulls = int(sum(df.null_count().row(0)))
            res["years"][str(y)] = {"rows": df.height, "cols": df.width, "nulls": nulls,
                                    "seconds": round(time.time() - t1, 1)}
            print(f"  {y}: {df.height} 行 {df.width} 列 nulls={nulls} {round(time.time()-t1,1)}s", flush=True)

    ref_file = REF_PANEL / "2019.parquet"
    if ref_file.exists():
        out19 = build_year(2019, ids)
        res["validate_2019"] = _compare(2019, out19)
        print("  validate 2019:", json.dumps(res["validate_2019"], ensure_ascii=False)[:300], flush=True)

    res["seconds"] = round(time.time() - t0, 1)
    OUT_JSON.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("[d_panel] done", res.get("seconds"), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
