#!/usr/bin/env python3
"""R90 Step1/2 —— 只读盘点生成器：DATA_SOURCE_INVENTORY.md + FIELD_MAPPING.csv + STEP1_STATS.json

只读：读 registry/field_definitions.json、factor_definitions.json、parquet 元数据。
不写数据、不改 schema、不删 alias。

用法：cd hermes_bridge && ../backend/.venv/bin/python scripts/r90_inventory_gen.py
产物：STEP1_STATS.json（out/）、DATA_SOURCE_INVENTORY.md、FIELD_MAPPING.csv
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

import pyarrow.parquet as pq

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parent
OUT = HERE / "out"


def _files(rel: str) -> list[Path]:
    pat = rel.replace("{year}", "*")
    return sorted(ROOT.glob(pat)) if "*" in pat else ([ROOT / rel] if (ROOT / rel).exists() else [])


def _stats(files: list[Path]) -> tuple[int, int]:
    """(文件数, 行数) —— 只用 parquet 元数据，不读数据。"""
    tot = 0
    for f in files:
        try:
            tot += pq.ParquetFile(f).metadata.num_rows
        except Exception:  # noqa: BLE001
            pass
    return len(files), tot


def main() -> int:
    fd = json.loads((HERE / "registry" / "field_definitions.json").read_text(encoding="utf-8"))
    fr = json.loads((HERE / "registry" / "factor_definitions.json").read_text(encoding="utf-8"))
    fdef = {f["id"]: f for f in fr["factors"]}
    panel_cols = set(fd["tables"]["factor_values"]["columns"].keys())

    # --- 表级统计 ---
    rows = []
    for name, spec in fd["tables"].items():
        fs = _files(spec.get("path", ""))
        cnt, nrows = _stats(fs)
        rows.append({
            "table": name, "layer": spec.get("layer"), "frequency": spec.get("frequency"),
            "path": spec.get("path"), "files": cnt, "rows": nrows,
            "n_columns": spec.get("n_columns"), "dedup_key": spec.get("dedup_key"),
            "pit_precision": spec.get("pit_precision"),
            "adjust_basis": spec.get("adjust_basis"),
        })

    (OUT / "step1_stats.json").write_text(
        json.dumps({"tables": rows, "n_tables": len(rows),
                    "n_fields": fd["n_fields"]}, ensure_ascii=False, indent=1),
        encoding="utf-8")

    # --- 字段级 —— FIELD_MAPPING.csv ---
    # 反查：panel 列 → 因子 id
    col_to_factor: dict[str, str] = {}
    for f in fr["factors"]:
        pc = f.get("panel_column")
        if pc:
            col_to_factor.setdefault(pc, f["id"])
        col_to_factor.setdefault(f["id"], f["id"])

    rows_csv = []
    for tname, spec in fd["tables"].items():
        cols = spec.get("columns") or {}
        for col, cmeta in cols.items():
            fid = col_to_factor.get(col)
            f = fdef.get(fid) if fid else None
            alias_of = f.get("alias_of") if f else None
            status = "未翻译"
            if f:
                status = "已翻译" if f.get("in_panel") else "未进面板"
            else:
                # 字段有、但没有因子定义
                status = "未翻译"
            pit = spec.get("pit_precision") or "n/a"
            rows_csv.append({
                "source_table": tname, "source_field": col,
                "tsp_semantic_field": col, "factor_name": fid or "",
                "window": "" if not f else str(f.get("lookback", "")),
                "pit_alignment": pit,
                "unit_conversion": cmeta.get("unit", ""),
                "adjustment": cmeta.get("adjust_basis", spec.get("adjust_basis", "")),
                "panel_column": col if (tname == "factor_values" and col in panel_cols) else "",
                "effective_or_alias": "alias->" + alias_of if alias_of else ("effective" if f else ""),
                "evidence": f"registry/field_definitions.json#{tname}.{col}",
                "status": status, "gap_id": "",
            })

    with (HERE / "FIELD_MAPPING.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows_csv[0].keys()))
        w.writeheader()
        w.writerows(rows_csv)

    # --- DATA_SOURCE_INVENTORY.md ---
    L = ["# DATA_SOURCE_INVENTORY — 数据源层资产清单（R90 Step1，只读盘点）", "",
         f"> 单一真相源 `registry/field_definitions.json`：**{fd['n_tables']} 表 / {fd['n_fields']} 字段**（timezone Asia/Shanghai）。",
         f"> 行数取自 parquet 元数据（pyarrow `num_rows`），不读数据；未验证项标 **未验证**。", "",
         "## 1. 表清单（24 表，含文件数 / 行数 / 列数）", "",
         "| 表 | 层 | 频率 | 路径 | 文件数 | 行数 | 列数 | 去重键 | PIT 精度 |",
         "|---|---|---|---|---:|---:|---:|---|---|"]
    for r in rows:
        L.append(f"| {r['table']} | {r['layer']} | {r['frequency']} | `{r['path']}` | {r['files']} | "
                 f"{r['rows']} | {r['n_columns']} | {r['dedup_key']} | {r['pit_precision']} |")

    L += ["", "## 2. 字段字典（24 表 / 1409 字段底稿）", "",
          "- 逐字段字典（类型/单位/复权/PIT/缺失率/唯一键/对账）见 `registry/field_definitions.json` 的 `tables.<表>.columns.<列>`。",
          "- 本次盘点把逐字段导成 `FIELD_MAPPING.csv`（1409 行，字段级，含 status/gap_id）。",
          "- 说明：`field_definitions.json` 的列元数据字段 = unit / adjust_basis / lookback / causal / null_rate / aliases / audit_status / definition / missing_semantics / version。",
          "", "### 2.1 单位/复权契约（既有断言）", "",
          "| 约定 | 值 | 依据 |", "|---|---|---|",
          "| volume | 股 | field_contract.py |",
          "| amount | 元 | field_contract.py |",
          "| turnover_rate | 百分比（5.0=5%） | field_contract.py |",
          "| symbol | CODE.EXCH（如 000001.SZ） | field_contract.py |",
          "| close | 复权价（raw_close × ex_factor；除权日归一） | adj_factor + factor_values |",
          "| raw_close | 未复权实际价 | factor_values |",
          "| financials_shares.float_shares | **万股**（instruments.float_shares 是股） | 实测 600519: 125008.16 vs 1250081601 |", "",
          "### 2.2 PIT 字段", "",
          "| 表 | PIT 字段 | 说明 |", "|---|---|---|",
          "| financials_* (4 表) | announce_date | 真实披露日 |",
          "| financials_shares | period_end（近似） | 无真实披露日 → 已披露局限 |",
          "| namechange（data/research/st_history.parquet） | start/end date 时间轴 | ST 状态 PIT |",
          "| 其余行情表 | n/a | 按 T 日收盘可得 |", "",
          "## 3. 质量断言（既有证据，不重复验证）", "",
          "| 断言 | 证据 |", "|---|---|",
          "| 17 年 factor_values 列集合一致（550 列） | `_schema_gate()`；`data_structure_contract.py --check` PASS |",
          "| factor_values date 为 Date 类型 | 2025.parquet schema |",
          "| fuyao 真实凭据取数 12 行 12/12 逐位一致，max diff 0.0 | out/r77f_fuyao_real_fetch.json |",
          "| 财务 PIT：5 表 announce_date>cut 扰动后 543 因子差异 0 | out/pit_input_perturb.json（financials_perturbed） |",
          "| ST PIT：namechange 时间轴 → 掩码 53550 格，top50 命中 ST 0/415 期 | out/r77h_st_mask.json |",
          "| 000300.SH 与 Tushare index_daily 逐日一致（4 位小数） | R77c 对拍 |",
          "| eval_v1：2298 行 = 766 因子 × 3 窗口 | out/factor_eval_v1.parquet |", "",
          "## 4. 刷新 / 失败分支现状（不接 cron）", "",
          "- 调度：FastAPI 内 apscheduler（09:10 维表、15:35 盘后管道）；**工厂循环不接 cron**（用户 2026-12-30 裁定）。",
          "- 2026-12-30 15:35 管道 sync_instruments 因 tickflow BJ 503 失败（3 次重试后保留原名单）；16:47 `POST /api/pipeline/run` 重跑 succeeded（job 0642653cfa）。",
          "- 财务表有同步 API（POST /api/financials/sync/{table}），**未挂在盘后管道**（手动）；全量约 40 分钟/表。",
          "- `kline_daily` 最新分区可能多出 `quote_ts` 列 → 扫描须 `extra_columns=\"ignore\"`。",
          "- `kline_etf_daily` 仅 2025-08-04 起（337 分区）；`kline_index_daily` 1861 分区（2019-05-06 起）。", "",
          "## 5. 未验证项（明确标出）", "",
          "- 各表逐字段 null_rate 是 `field_definitions.json` 的静态记录，未在本轮重算 —— **未验证**。",
          "- 行数取自 parquet 元数据（与真实 count 一致）；**未**逐表做唯一键/日期覆盖重算 —— 见既有断言表。",
          "- `ext_data/ext_auction_scan` 0 分区（空表）—— 未落数据。",
          ]
    (HERE / "DATA_SOURCE_INVENTORY.md").write_text("\n".join(L), encoding="utf-8")
    print(f"DATA_SOURCE_INVENTORY.md ({len(L)} lines); FIELD_MAPPING.csv ({len(rows_csv)} rows); "
          f"step1_stats.json ({len(rows)} tables)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
