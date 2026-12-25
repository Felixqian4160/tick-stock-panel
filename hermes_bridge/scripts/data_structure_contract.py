"""R16B — TSP data/ 年度面板的结构契约（单一口径）。

真相源：`data/_meta/schema_golden.json`（从 2019+ 的某一整年文件生成）。
用途：
  * 校验 2010-2018 旧代际（610 列）是否已统一成 2019+ 代际（538 列）；
  * 校验 `yearly` / `factor_values_mid` 列集与 dtype 一致；
  * 校验 `factor_values` 的交易日集合与 `kline_daily` 完全一致（新增校验）。

命令行（在 hermes_bridge 目录下）：
  ../backend/.venv/bin/python scripts/data_structure_contract.py --golden 2025
  ../backend/.venv/bin/python scripts/data_structure_contract.py --check
exit code 0 = PASS，1 = 有违规。
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import polars as pl

HERE = Path(__file__).resolve().parents[1]
PROJECT = HERE.parent
DATA = PROJECT / "data"
META = DATA / "_meta"
GOLDEN = META / "schema_golden.json"


def _schema(path: Path) -> dict[str, str]:
    return {k: str(v) for k, v in pl.read_parquet_schema(path).items()}


def write_golden(year: int = 2025) -> dict:
    META.mkdir(parents=True, exist_ok=True)
    golden = {
        "generated_from_year": year,
        "factor_values": _schema(DATA / "factor_values" / f"{year}.parquet"),
        "yearly": _schema(DATA / "yearly" / f"{year}.parquet"),
        "mid": _schema(DATA / "factor_values_mid" / f"{year}.parquet"),
    }
    GOLDEN.write_text(json.dumps(golden, ensure_ascii=False, indent=1), encoding="utf-8")
    return golden


def load_golden() -> dict:
    return json.loads(GOLDEN.read_text(encoding="utf-8"))


def check_schemas(only_year: int | None = None) -> list[str]:
    g = load_golden()
    g_fv, g_yd, g_mid = g["factor_values"], g["yearly"], g["mid"]
    out: list[str] = []
    years = sorted(int(p.stem) for p in (DATA / "factor_values").glob("*.parquet"))
    for y in years:
        if only_year and y != only_year:
            continue
        fv = _schema(DATA / "factor_values" / f"{y}.parquet")
        if fv != g_fv:
            extra = sorted(set(fv) - set(g_fv))[:5]
            missing = sorted(set(g_fv) - set(fv))[:5]
            out.append(
                f"{y} factor_values schema mismatch: cols={len(fv)} expected={len(g_fv)} "
                f"extra={extra} missing={missing}"
            )
        yd = _schema(DATA / "yearly" / f"{y}.parquet")
        if yd != g_yd:
            out.append(f"{y} yearly schema mismatch: cols={len(yd)} expected={len(g_yd)}")
        mid = DATA / "factor_values_mid" / f"{y}.parquet"
        if not mid.exists():
            out.append(f"{y} factor_values_mid missing")
        else:
            ms = _schema(mid)
            if ms != g_mid:
                out.append(
                    f"{y} factor_values_mid schema mismatch: cols={len(ms)} expected={len(g_mid)}"
                )
    return out


def check_coverage() -> list[str]:
    """factor_values 的交易日集合必须与 kline_daily 完全一致（F3 追平校验）。"""
    out: list[str] = []
    k = set(
        pl.scan_parquet(DATA / "kline_daily" / "date=*" / "part.parquet", extra_columns="ignore")
        .select("date")
        .unique()
        .collect()
        .to_series()
        .to_list()
    )
    f = set(
        pl.scan_parquet(DATA / "factor_values" / "*.parquet", extra_columns="ignore")
        .select("date")
        .unique()
        .collect()
        .to_series()
        .to_list()
    )
    miss = sorted(k - f)
    extra = sorted(f - k)
    if miss:
        out.append(f"factor_values missing {len(miss)} kline dates: {[str(d) for d in miss[:8]]}")
    if extra:
        out.append(f"factor_values has {len(extra)} dates not in kline_daily: {[str(d) for d in extra[:8]]}")
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--golden", type=int, metavar="YEAR")
    ap.add_argument("--year", type=int)
    ap.add_argument("--check", action="store_true", help="run schema/coverage checks (default)")
    args = ap.parse_args()
    if args.golden:
        g = write_golden(args.golden)
        print(
            f"wrote {GOLDEN} from {args.golden}: fv={len(g['factor_values'])} "
            f"yearly={len(g['yearly'])} mid={len(g['mid'])}"
        )
        return 0
    violations = check_schemas(args.year)
    if not args.year:
        violations += check_coverage()
    if violations:
        print(f"FAIL ({len(violations)} violations)")
        for v in violations:
            print(" -", v)
        return 1
    print("PASS: schemas + coverage")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
