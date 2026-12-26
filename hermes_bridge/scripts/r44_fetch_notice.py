#!/usr/bin/env python
"""R44 方向 B：个股公告文本（Tushare 不可用，改用 akshare `stock_notice_report`）。

**为什么这条路可行（实测，推翻旧判断）**：
  旧结论「免费源只给最新 N 条、无法历史回填」只对**新闻/快讯**成立。
  `ak.stock_notice_report(symbol='全部', date=YYYYMMDD)` 是**按日期可回填的全历史个股公告**：
    2019-01-02 → 748 行 / 388 只；2023-06-01 → 2,149 行 / 956 只；2026-12-25 → 1,743 行 / 803 只
  → 约 1,000~2,200 行/日 × 1,927 交易日 ≈ 200~400 万条，且**公告类型是结构化字段**（无需 NLP）。

**PIT 口径**：公告在**交易日收盘后**披露 → 最早 T+1 可用（与 R43 事件 lag=1 一致）。

**已知坑（实测）**：
  - 非交易日/无公告日返回 `KeyError: '代码'` → 判为「无公告」，**不得计为失败**
  - 单日 1.2~2.2 s；全量 1,927 日约 55 分钟 → **按年分块 + 断点续跑**
  - 限速：每请求 sleep 0.35 s，失败退避 2 次后记入 failures

**日期轴**：严格用 `out/_cache_dates.npy`（与回测网格逐日对齐），不用自然日历。

用法：
  /usr/bin/python3.14 hermes_bridge/scripts/r44_fetch_notice.py --year 2020
  /usr/bin/python3.14 hermes_bridge/scripts/r44_fetch_notice.py --all
输出：data/research/r44_notice/year=YYYY.parquet + _manifest.json
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parents[1]
PROJECT = HERE.parent
OUTDIR = PROJECT / "data" / "research" / "r44_notice"
CACHE = HERE / "out"

COLS_KEEP = ["symbol", "code", "name", "title", "ntype", "notice_date", "query_date", "url"]


def load_symbol_map() -> dict[str, str]:
    """6 位代码 → 缓存 symbol（000001.SZ 形式）。"""
    syms = np.load(CACHE / "_cache_symbols.npy").astype(str).tolist()
    return {s[:6]: s for s in syms}


def load_dates_by_year() -> dict[int, list[str]]:
    dates = np.load(CACHE / "_cache_dates.npy").astype(str).tolist()
    out: dict[int, list[str]] = {}
    for d in dates:
        out.setdefault(int(d[:4]), []).append(d)
    return out


def fetch_one(ak, dt: str, smap: dict[str, str]) -> tuple[list[dict], str]:
    """拉取单日；返回 (rows, status)。status ∈ ok / empty / error。"""
    for attempt in range(3):
        try:
            d = ak.stock_notice_report(symbol="全部", date=dt.replace("-", ""))
            if d is None or len(d) == 0:
                return [], "empty"
            if "代码" not in d.columns:
                return [], "empty"
            rows = []
            codes = d["代码"].astype(str).str.zfill(6)
            for i in range(len(d)):
                code = codes.iloc[i]
                sym = smap.get(code)
                if sym is None:
                    continue  # 只保留缓存网格内标的
                rows.append({
                    "symbol": sym,
                    "code": code,
                    "name": str(d["名称"].iloc[i])[:40],
                    "title": str(d["公告标题"].iloc[i])[:200],
                    "ntype": str(d["公告类型"].iloc[i])[:40],
                    "notice_date": str(d["公告日期"].iloc[i])[:10],
                    "query_date": dt,
                    "url": str(d.get("网址", pd.Series([""] * len(d))).iloc[i])[:300],
                })
            return rows, "ok"
        except KeyError:
            return [], "empty"          # 无公告日（周末/节假日）
        except Exception as e:  # noqa: BLE001
            if attempt == 2:
                return [], f"error:{type(e).__name__}"
            time.sleep(2.0 * (attempt + 1))
    return [], "error"


def run_year(ak, year: int, dates: list[str], smap: dict[str, str]) -> dict:
    OUTDIR.mkdir(parents=True, exist_ok=True)
    out = OUTDIR / f"year={year}.parquet"
    part = OUTDIR / "_partial" / f"year={year}.parquet"
    if out.is_file():
        n = len(pd.read_parquet(out))
        print(f"[skip] {out.name} 已存在 rows={n}", flush=True)
        return {"year": year, "rows": n, "skipped": True}

    # ── 断点续跑：从 _partial 读已完成日期 ──────────────
    part.parent.mkdir(parents=True, exist_ok=True)
    done_dates: set[str] = set()
    all_rows: list[dict] = []
    if part.is_file():
        prev = pd.read_parquet(part)
        all_rows = prev.to_dict("records")
        done_dates = set(prev["query_date"].unique().tolist())
        print(f"  [resume] {year}: 已完成 {len(done_dates)} 日 / {len(all_rows)} 行", flush=True)

    fails, empty = [], 0
    t0 = time.time()
    for i, dt in enumerate(dates):
        if dt in done_dates:
            continue
        rows, st = fetch_one(ak, dt, smap)
        if st == "ok":
            all_rows.extend(rows)
        elif st == "empty":
            empty += 1
            all_rows.append({"symbol": "", "code": "", "name": "", "title": "",
                             "ntype": "_EMPTY_", "notice_date": dt, "query_date": dt, "url": ""})
        else:
            fails.append({"date": dt, "status": st})
        if (i + 1) % 50 == 0:
            # 检查点：每 50 日落盘一次（可断点续跑，不丢进度）
            _save_part(part, all_rows)
            print(f"  {year}: {i+1}/{len(dates)} 行 {len(all_rows)} 失败 {len(fails)} "
                  f"({time.time()-t0:.0f}s)", flush=True)
        time.sleep(0.35)

    if fails and len(all_rows) <= len(done_dates):
        print(f"[incomplete] {year}: 全失败 → 不落盘 {fails[:3]}", flush=True)
        return {"year": year, "rows": 0, "failed": len(fails), "saved": False}

    _save_part(part, all_rows)
    df = pd.read_parquet(part)
    df = df[df["ntype"] != "_EMPTY_"]          # 去掉占位行
    df.to_parquet(out, index=False)
    info = {"year": year, "dates": len(dates), "rows": int(len(df)),
            "symbols": int(df["symbol"].nunique()) if len(df) else 0,
            "empty_dates": empty, "failed": len(fails), "fail_samples": fails[:5],
            "saved": True, "elapsed_s": round(time.time() - t0, 1)}
    print(f"[ok] {year}: rows={info['rows']} symbols={info['symbols']} "
          f"empty={empty} fail={len(fails)} {info['elapsed_s']}s", flush=True)
    return info


def _save_part(path: Path, rows: list[dict]) -> None:
    pd.DataFrame(rows, columns=COLS_KEEP).to_parquet(path, index=False)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--year", type=int)
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()

    import akshare as ak

    smap = load_symbol_map()
    by_year = load_dates_by_year()
    years = sorted(by_year) if a.all else ([a.year] if a.year else [])
    if not years:
        print("需 --year YYYY 或 --all")
        return 2

    print(f"缓存标的 {len(smap)} | 年份 {years} | 总交易日 {sum(len(by_year[y]) for y in years)}",
          flush=True)

    manifest_p = OUTDIR / "_manifest.json"
    man = json.loads(manifest_p.read_text(encoding="utf-8")) if manifest_p.is_file() else {
        "source": "akshare stock_notice_report(symbol='全部', date=YYYYMMDD)",
        "pit": "公告收盘后披露 → 最早 T+1 可用（与 R43 lag=1 一致）",
        "date_axis": "out/_cache_dates.npy（与回测网格逐日对齐）",
        "years": {},
    }
    rc = 0
    for y in years:
        info = run_year(ak, y, by_year[y], smap)
        man["years"][str(y)] = info
        manifest_p.write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding="utf-8")
        if info.get("failed") and info.get("saved") is False:
            rc = 1
    tot = sum(v.get("rows", 0) for v in man["years"].values())
    print(f"\n合计 rows={tot}", flush=True)
    return rc


if __name__ == "__main__":
    sys.exit(main())
