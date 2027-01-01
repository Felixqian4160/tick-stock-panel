#!/usr/bin/env python3
"""数据源盘点（可复现）。

扫描 TSP data/ 下全部落盘数据集，输出结构化 JSON + Markdown 表：
- 分区式数据集: 分区数 / 日期区间 / 抽样分区的行数与列
- 单文件 parquet: 文件数 / 行数 / 列数 / 日期区间（按需读 date 列）
- 同时输出 provider 能力矩阵快照（来自运行中的 backend）

用法:
  backend/.venv/bin/python scripts/data_source_inventory.py            # 全量盘点
  backend/.venv/bin/python scripts/data_source_inventory.py --out DIR  # 指定输出目录
  backend/.venv/bin/python scripts/data_source_inventory.py --quick    # 只扫分区数/体积，不读 parquet footer

退出码 0 = 盘点完成（缺失数据集记入 missing，不视为失败）。
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
API = os.environ.get("TSP_API", "http://127.0.0.1:3018")
CST = timezone(timedelta(hours=8))

# 数据集清单：name -> (relative path, kind)
# kind: partitioned | parquet_dir | parquet_file | dir
DATASETS = {
    # 日K
    "kline_daily": ("kline_daily", "partitioned"),
    "kline_daily_enriched": ("kline_daily_enriched", "partitioned"),
    "kline_index_daily": ("kline_index_daily", "partitioned"),
    "kline_index_enriched": ("kline_index_enriched", "partitioned"),
    "kline_etf_daily": ("kline_etf_daily", "partitioned"),
    "kline_etf_enriched": ("kline_etf_enriched", "partitioned"),
    # 分钟
    "kline_minute": ("kline_minute", "partitioned"),
    "kline_etf_minute": ("kline_etf_minute", "partitioned"),
    # 基础
    "adj_factor": ("adj_factor", "parquet_dir"),
    "adj_factor_etf": ("adj_factor_etf", "parquet_dir"),
    "instruments": ("instruments", "parquet_dir"),
    "instruments_index": ("instruments_index", "parquet_dir"),
    "instruments_etf": ("instruments_etf", "parquet_dir"),
    "instruments_ext": ("instruments_ext", "parquet_dir"),
    # 财务 / 因子
    "financials": ("financials", "dir"),
    "factor_values": ("factor_values", "parquet_dir"),
    "yearly": ("yearly", "parquet_dir"),
    "pools": ("pools", "dir"),
    # 外部数据
    "ext_data": ("ext_data", "dir"),
    "dragon_tiger": ("dragon_tiger", "dir"),
    "depth5": ("depth5", "dir"),
    # 补丁/旁路
    "csi500_daily_patch": ("csi500_daily_patch.parquet", "parquet_file"),
    "csi500_adj_patch": ("csi500_adj_patch.parquet", "parquet_file"),
    # 运行态
    "cache": ("cache", "dir"),
    "_archive": ("_archive", "dir"),
}

DATE_RE = re.compile(r"date=(\d{4}-\d{2}-\d{2})")


def dir_size_mb(path: Path) -> float:
    if not path.exists():
        return 0.0
    if path.is_file():
        return round(path.stat().st_size / 1e6, 1)
    total = 0
    for root, _dirs, files in os.walk(path):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(root, f))
            except OSError:
                pass
    return round(total / 1e6, 1)


def parquet_meta(path: Path) -> dict:
    """读 parquet footer：行数 + 列名（不读数据）。"""
    try:
        import pyarrow.parquet as pq

        md = pq.ParquetFile(path).metadata
        return {"rows": md.num_rows, "cols": md.num_columns,
                "columns": [md.schema.column(i).name for i in range(md.num_columns)]}
    except Exception as e:  # pragma: no cover - 坏文件不应中断盘点
        return {"error": f"{type(e).__name__}: {e}"}


def sample_columns(files: list[Path], limit: int = 3) -> dict:
    """抽样读首个/末个 parquet 的列名与日期范围（只读 date 列）。"""
    import pyarrow.parquet as pq

    out = {}
    for label, f in (("first", files[0]), ("last", files[-1])):
        try:
            md = pq.ParquetFile(f).metadata
            cols = [md.schema.column(i).name for i in range(md.num_columns)]
            out[label] = {"file": str(f.relative_to(ROOT)), "rows": md.num_rows, "cols": md.num_columns,
                          "columns": cols[:80]}
        except Exception as e:
            out[label] = {"file": str(f), "error": f"{type(e).__name__}: {e}"}
    return out


def scan_partitioned(name: str, path: Path, quick: bool) -> dict:
    rec: dict = {"name": name, "kind": "partitioned", "path": str(path.relative_to(ROOT))}
    if not path.exists():
        rec["missing"] = True
        return rec
    parts = sorted([p for p in path.iterdir() if p.is_dir() and DATE_RE.match(p.name)])
    dates = [DATE_RE.match(p.name).group(1) for p in parts]
    rec.update({
        "partitions": len(parts),
        "first_date": dates[0] if dates else None,
        "last_date": dates[-1] if dates else None,
        "size_mb": dir_size_mb(path),
    })
    if dates:
        # 缺口：按自然年统计分区数，便于发现"数据被清空重下"类问题
        per_year: dict[str, int] = {}
        for d in dates:
            per_year[d[:4]] = per_year.get(d[:4], 0) + 1
        rec["partitions_per_year"] = dict(sorted(per_year.items()))
    if not quick and parts:
        files = sorted(parts[0].glob("*.parquet"))
        if files:
            rec["sample"] = sample_columns(files)
    return rec


def scan_parquet_dir(name: str, path: Path, quick: bool) -> dict:
    rec: dict = {"name": name, "kind": "parquet_dir", "path": str(path.relative_to(ROOT))}
    if not path.exists():
        rec["missing"] = True
        return rec
    files = sorted(path.glob("*.parquet"))
    rec.update({"files": len(files), "size_mb": dir_size_mb(path)})
    if files and not quick:
        metas = [parquet_meta(f) for f in files]
        ok = [m for m in metas if "rows" in m]
        rec["rows_total"] = sum(m["rows"] for m in ok)
        if ok:
            rec["cols"] = ok[0]["cols"]
        rec["per_file"] = {f.name: {"rows": m.get("rows"), "cols": m.get("cols"),
                                    "error": m.get("error")}
                           for f, m in zip(files, metas)}
    return rec


def scan_parquet_file(name: str, path: Path, quick: bool) -> dict:
    rec: dict = {"name": name, "kind": "parquet_file", "path": str(path.relative_to(ROOT))}
    if not path.exists():
        rec["missing"] = True
        return rec
    rec["size_mb"] = dir_size_mb(path)
    if not quick:
        rec.update(parquet_meta(path))
    return rec


def scan_dir(name: str, path: Path, quick: bool) -> dict:
    rec: dict = {"name": name, "kind": "dir", "path": str(path.relative_to(ROOT))}
    if not path.exists():
        rec["missing"] = True
        return rec
    rec["size_mb"] = dir_size_mb(path)
    subs = sorted([p.name for p in path.iterdir() if p.is_dir()])
    rec["subdirs"] = subs[:40]
    rec["subdir_count"] = len(subs)
    files = sorted(path.glob("*.parquet"))
    rec["top_level_parquet"] = len(files)
    if files and not quick:
        rec["rows_total"] = sum(parquet_meta(f).get("rows", 0) for f in files)
    return rec


def provider_snapshot() -> dict:
    """从运行中 backend 拉能力矩阵（失败不致命）。"""
    try:
        with urllib.request.urlopen(API + "/api/settings/capability-matrix", timeout=8) as r:
            d = json.loads(r.read())
        keep = []
        for c in d.get("capabilities", []):
            keep.append({
                "id": c.get("id"), "default": c.get("default"),
                "current": c.get("current"), "effective": c.get("effective"),
                "tf_tier": c.get("tf_tier"), "tf_available": c.get("tf_available"),
                "usable": c.get("usable"),
                "candidates": [{"name": x["name"], "available": x["available"], "status": x["status"]}
                               for x in c.get("candidates", [])],
                "pending": [{"name": x["name"], "status": x["status"]} for x in c.get("pending", [])],
            })
        return {"tickflow_tier": d.get("tickflow_tier"), "capabilities": keep}
    except Exception as e:
        return {"error": f"{type(e).__name__}: {e}"}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=None, help="输出目录（默认 data/research/data_inventory_<date>）")
    ap.add_argument("--quick", action="store_true", help="只扫目录/分区，不读 parquet footer")
    args = ap.parse_args()

    out_dir = Path(args.out) if args.out else DATA / "research" / f"data_inventory_{datetime.now(CST):%Y%m%d}"
    out_dir.mkdir(parents=True, exist_ok=True)

    scanners = {"partitioned": scan_partitioned, "parquet_dir": scan_parquet_dir,
                "parquet_file": scan_parquet_file, "dir": scan_dir}

    results = []
    for name, (rel, kind) in DATASETS.items():
        path = DATA / rel
        rec = scanners[kind](name, path, args.quick)
        results.append(rec)
        print(f"[{name:24s}] {rec.get('kind'):13s} size={rec.get('size_mb', 0):>9.1f}MB "
              f"parts={rec.get('partitions', rec.get('files', '-'))} "
              f"{rec.get('first_date') or ''}~{rec.get('last_date') or ''}", flush=True)

    payload = {
        "generated_at": datetime.now(CST).isoformat(timespec="seconds"),
        "root": str(ROOT),
        "quick": args.quick,
        "datasets": results,
        "providers": provider_snapshot(),
    }
    (out_dir / "inventory.json").write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")

    # Markdown 摘要
    lines = [
        "# 数据源盘点",
        "",
        f"- 生成时间：{payload['generated_at']}",
        f"- 仓库：`{ROOT}`",
        f"- 模式：{'quick（未读 parquet footer）' if args.quick else 'full'}",
        "",
        "## 落盘数据集",
        "",
        "| 数据集 | 类型 | 体积 MB | 分区/文件 | 日期区间 | 行数 | 列数 |",
        "| --- | --- | ---: | ---: | --- | ---: | ---: |",
    ]
    for r in results:
        if r.get("missing"):
            lines.append(f"| `{r['name']}` | {r['kind']} | - | - | **缺失** | - | - |")
            continue
        parts = r.get("partitions", r.get("files", r.get("subdir_count", "-")))
        rng = f"{r.get('first_date')} ~ {r.get('last_date')}" if r.get("first_date") else "-"
        lines.append(f"| `{r['name']}` | {r['kind']} | {r.get('size_mb', 0):.1f} | {parts} | {rng} | "
                     f"{r.get('rows_total', '-')} | {r.get('cols', '-')} |")

    prov = payload["providers"]
    lines += ["", "## 数据源能力矩阵", "", f"- TickFlow 档位：`{prov.get('tickflow_tier', prov.get('error'))}`", "",
              "| 能力 | 生效源 | TickFlow 要求 | TickFlow 可用 | 候选 |", "| --- | --- | --- | --- | --- |"]
    for c in prov.get("capabilities", []):
        cand = ", ".join(f"{x['name']}({'ok' if x['available'] else 'no'})" for x in c["candidates"])
        pend = ", ".join(f"{x['name']}(blocked)" for x in c["pending"])
        allc = ", ".join([cand, pend]).strip(", ")
        lines.append(f"| `{c['id']}` | {c['current']} | {c['tf_tier']} | {c['tf_available']} | {allc} |")

    (out_dir / "INVENTORY.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\n写出: {out_dir/'inventory.json'}")
    print(f"写出: {out_dir/'INVENTORY.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
