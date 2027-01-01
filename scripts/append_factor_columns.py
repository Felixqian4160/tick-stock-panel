#!/usr/bin/env python3
"""增量追加因子列到已有 factor_values/{year}.parquet —— 不重算已有列。

为什么需要：全量物化 707 个因子约 22 s/年（17 年 ≈ 36 分钟）；而只物化新增的
K 个因子约 0.01~0.1 s（实测）。扩充因子维度时应当只算新增列、按 (symbol, date)
回贴到现有表，已有列逐位不动。

用法:
    # 自动检测「已注册但 factor_values 里没有」的因子
    python3 scripts/append_factor_columns.py --years 2024 2025 --auto

    # 指定因子
    python3 scripts/append_factor_columns.py --years 2024 --factors uf_gtja_035

    # 只演练不写盘
    python3 scripts/append_factor_columns.py --years 2024 --auto --dry-run

语义契约（与全量构建 build_factor_values_one.py 同源，不是第二套实现）:
  - 输入 = data/yearly/{year}.parquet + 同 `_warmup_years()` 决定的暖机年
  - compute_indicators() → materialize_scoring_columns(新因子名) → 裁回当年
  - 与已有 factor_values/{year}.parquet 按 (symbol, date) 左连接
  - **已有列必须逐位不变**（脚本内置校验，不变才写盘）
  - mid_ 前缀因子写入 factor_values_mid/
"""
from __future__ import annotations

import argparse
import gc
import sys
import time
from pathlib import Path

import polars as pl

PROJ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJ / "backend"))

from app.factors.registry import all_factors, register_factor  # noqa: E402
from app.factors.store import load_all, to_spec  # noqa: E402
from app.indicators.pipeline import compute_indicators  # noqa: E402
from app.strategy.scoring import materialize_scoring_columns  # noqa: E402

MID_PREFIXES = ("uf_mid_", "mid_")


def _register_all() -> int:
    """按依赖顺序循环注册全部 custom 因子（与全量脚本同源）。"""
    defs = load_all(PROJ / "data")
    for _ in range(8):
        registered = {f.id for f in all_factors()}
        pending = [d for d in defs if d["id"] not in registered]
        if not pending:
            break
        added = 0
        for d in pending:
            try:
                register_factor(to_spec(d))
                added += 1
            except Exception:  # noqa: BLE001 — 与全量脚本一致：单个失败不阻断
                pass
        if added == 0:
            break
    return len(all_factors())


def _existing_cols(year: str) -> tuple[set[str], set[str]]:
    """返回 (factor_values 已有列, factor_values_mid 已有列)。"""
    pure = PROJ / "data" / "factor_values" / f"{year}.parquet"
    mid = PROJ / "data" / "factor_values_mid" / f"{year}.parquet"
    p = set(pl.scan_parquet(pure).collect_schema().names()) if pure.exists() else set()
    m = set(pl.scan_parquet(mid).collect_schema().names()) if mid.exists() else set()
    return p, m


def _missing_factors(year: str) -> list[str]:
    """已注册但该年 factor_values / mid 里都没有的因子（排除需外部数据的 ext_*）。"""
    p, m = _existing_cols(year)
    out: list[str] = []
    for f in all_factors():
        if f.id in p or f.id in m or f.id.startswith("ext_"):
            continue
        out.append(f.id)
    return out


def _compute_year(year: str, names: list[str]) -> pl.DataFrame:
    """复刻全量构建的计算链，只物化 names。返回裁回当年的 (symbol, date, *names)。"""
    from app.services.factor_values_build import _warmup_years

    src = PROJ / "data" / "yearly" / f"{year}.parquet"
    df = pl.read_parquet(src)
    year_dates = df["date"].unique().to_list()

    n_warm = _warmup_years()
    frames = []
    for back in range(n_warm, 0, -1):
        p = PROJ / "data" / "yearly" / f"{int(year) - back}.parquet"
        if p.exists():
            frames.append(pl.read_parquet(p))
    frames.append(df)
    frame = pl.concat(frames, how="diagonal_relaxed") if len(frames) > 1 else df

    # 财务因子是 kind=base + pit_source=financial_announce，不走 materialize；
    # 必须走生产同一实现 attach_fundamental_factors（公告日次日生效、无数据为 null、
    # 绝不填 0）。此处不重写口径，只复用。
    #
    # 一律附全部 7 个财务因子（成本 0.02 s）：即使本次只请求 uf_acad_v_bm 这类
    # 「依赖 pb_latest 的自定义因子」，也必须先让 pb_latest 在帧里存在，否则物化会
    # 因缺列而算不出来（生产路径能算出来，增量路径不能 → 两条路径不一致）。
    from app.backtest.fundamentals import (
        FUNDAMENTAL_FACTOR_NAMES,
        attach_fundamental_factors,
        load_fundamental_snapshot,
    )

    frame = frame.sort(["symbol", "date"])
    snap = load_fundamental_snapshot(PROJ / "data")
    frame = attach_fundamental_factors(frame, snap, sorted(FUNDAMENTAL_FACTOR_NAMES))
    # 快照源列不是因子，最终只保留请求的 names
    _FUND_SRC = {
        "bps", "roe", "gross_margin", "net_margin", "revenue_yoy",
        "net_income_yoy", "debt_to_asset_ratio", "_announce",
    }

    frame = compute_indicators(frame)
    base = set(frame.columns)
    todo = [n for n in names if n not in base and n not in FUNDAMENTAL_FACTOR_NAMES]
    if todo:
        frame = materialize_scoring_columns(frame, todo)
    keep = [c for c in ("symbol", "date", *names) if c in frame.columns]
    frame = frame.select(keep)
    leaked = [c for c in frame.columns if c in _FUND_SRC and c not in names]
    if leaked:
        frame = frame.drop(leaked)
    return frame.filter(pl.col("date").is_in(year_dates))


def _append(year: str, new_df: pl.DataFrame, *, dry_run: bool, replace: bool = False) -> dict:
    """把 new_df 的因子列回贴到已有表；校验已有列逐位不变。

    replace=True：本次请求的因子即使已存在也重算覆盖（用于修正定义/公式变更）。
    此时被替换的那几列不参与「逐位不变」校验，其余所有已有列仍然逐位校验。
    """
    new_cols = [c for c in new_df.columns if c not in ("symbol", "date")]
    mid_cols = [c for c in new_cols if c.startswith(MID_PREFIXES)]
    pure_cols = [c for c in new_cols if c not in mid_cols]

    report: dict = {"year": year, "pure": [], "mid": []}

    for cols, subdir, key in (
        (pure_cols, "factor_values", "pure"),
        (mid_cols, "factor_values_mid", "mid"),
    ):
        if not cols:
            continue
        path = PROJ / "data" / subdir / f"{year}.parquet"
        if not path.exists():
            report[key] = [f"{c}(跳过:无表)" for c in cols]
            continue
        old = pl.read_parquet(path)
        replaced = [c for c in cols if c in old.columns] if replace else []
        # 幂等：已有列跳过（重复追加不该报错，也不该覆盖已落盘的值）
        cols = [c for c in cols if c not in old.columns or c in replaced]
        if not cols:
            continue
        # replace 模式下先摘掉旧列，再用新值 join；其余已有列仍要逐位不变
        base = old.drop(replaced) if replaced else old
        add = new_df.select(["symbol", "date", *cols])
        merged = base.join(add, on=["symbol", "date"], how="left")

        # 校验：已有列逐位不变（被替换列除外）
        same = base.select(base.columns).equals(merged.select(base.columns))
        if not same:
            raise RuntimeError(
                f"{path.name}: 回贴改变了已有列的值 —— 拒绝写盘（可能行序/连接语义不符）"
            )
        report[key] = cols
        if replaced:
            report.setdefault("replaced", []).extend(replaced)
        if dry_run:
            continue
        # 还原原列序（被替换列回到它原来的位置），新列追加在末尾
        order = [c for c in old.columns if c in merged.columns]
        order += [c for c in merged.columns if c not in set(order)]
        merged = merged.select(order)
        if key == "mid":
            rename = {c: (f"mid_{c[len('uf_mid_'):]}" if c.startswith("uf_mid_") else c)
                      for c in mid_cols}
            out = merged.rename(rename)
        else:
            out = merged
        tmp = path.with_suffix(".parquet.tmp")
        out.write_parquet(tmp)
        tmp.replace(path)
    return report


def main() -> int:
    ap = argparse.ArgumentParser(description="增量追加因子列到已有 factor_values")
    ap.add_argument("--years", nargs="+", required=True)
    ap.add_argument("--factors", nargs="*", default=None)
    ap.add_argument("--auto", action="store_true", help="自动检测已注册但未落地的因子")
    ap.add_argument("--replace", action="store_true",
                    help="已存在的列也重算覆盖（用于修正因子定义/公式；其余已有列仍逐位校验）")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    n_reg = _register_all()
    print(f"注册因子 {n_reg}", flush=True)

    for year in a.years:
        names = a.factors if a.factors else (_missing_factors(year) if a.auto else [])
        if not names:
            print(f"{year}: 无待追加因子", flush=True)
            continue
        t0 = time.time()
        new_df = _compute_year(year, names)
        got = [c for c in new_df.columns if c not in ("symbol", "date")]
        dt = time.time() - t0
        rep = _append(year, new_df, dry_run=a.dry_run, replace=a.replace)
        print(
            f"{year}: 计算 {dt:.2f}s, 得到 {len(got)} 列, "
            f"pure+{len(rep.get('pure', []))} mid+{len(rep.get('mid', []))}"
            f"{' 替换+' + str(len(rep['replaced'])) if rep.get('replaced') else ''}"
            f"{' (dry-run)' if a.dry_run else ''}",
            flush=True,
        )
        del new_df
        gc.collect()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
