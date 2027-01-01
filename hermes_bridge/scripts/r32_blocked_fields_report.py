#!/usr/bin/env python
# ruff: noqa: N806
"""R32：生成《阻塞/待确认字段人工确认清单》。

停止条件要求「阻塞字段/不可达项已给出证据与人工确认清单」。
本脚本把 TSP_FIELD_MAPPING.json 里的 blocked / pending 条目，补上**真实数据的实证**
（dtype、空值率、非空样本值、取值范围），让确认方不必凭字段名猜。

原则（用户硬规则）：未映射或语义不明 → 标记阻塞/待确认，**不得凭名字猜测**。
所以这里只补证据，不自动给出映射结论。

输出：hermes_bridge/BLOCKED_FIELDS_CONFIRMATION_LIST.md
"""
from __future__ import annotations

import json
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path

import polars as pl

HERE = Path(__file__).resolve().parents[1]
PROJECT = HERE.parent
MAP = HERE / "TSP_FIELD_MAPPING.json"
OUT_MD = HERE / "BLOCKED_FIELDS_CONFIRMATION_LIST.md"

# 表 → 磁盘上的 parquet 定位（取一个代表分区；None = 不取样本）
def locate(table: str) -> Path | None:
    d = PROJECT / "data"
    cands = {
        "factor_values": d / "factor_values" / "2025.parquet",
        "factor_values_mid": d / "factor_values_mid" / "2025.parquet",
        "yearly": d / "yearly" / "2025.parquet",
        "instruments": d / "instruments" / "instruments.parquet",
        "adj_factor": d / "adj_factor" / "all.parquet",
        "adj_factor_etf": d / "adj_factor_etf" / "all.parquet",
    }
    if table in cands and cands[table].is_file():
        return cands[table]
    if table.startswith("financials_"):
        sub = table.split("_", 1)[1]
        p = d / "financials" / sub / "part.parquet"
        if p.is_file():
            return p
    if table.startswith("ext_data/"):
        tid = table.split("/", 1)[1]
        base = d / "ext_data" / tid
        for p in (base / "part.parquet",):
            if p.is_file():
                return p
        ts = sorted(base.glob("timeseries/date=*/part.parquet"))
        if ts:
            return ts[-1]
    if table.startswith("kline_"):
        # 取**最新**分区：quote_ts 这类列只在较新分区存在（2025 分区没有），
        # 用固定日期探针会得出「该表无此列」的错误结论。
        parts = sorted((d / table).glob("date=*/part.parquet"))
        if parts:
            return parts[-1]
    return None


def probe(table: str, col: str) -> dict:
    """对真实数据取 dtype / 空值率 / 样本值 / 范围。取不到就如实写 not_probed。"""
    p = locate(table)
    if p is None:
        return {"status": "not_probed", "why": "找不到该表的 parquet 路径"}
    try:
        sch = pl.read_parquet_schema(p)
        if col not in sch:
            return {"status": "not_probed", "why": f"该表无此列（表内列数 {len(sch)}）"}
        s = pl.read_parquet(p, columns=[col])[col]
        n = s.len()
        nn = s.is_not_null().sum()
        out = {
            "status": "probed",
            "file": str(p.relative_to(PROJECT)),
            "dtype": str(sch[col]),
            "rows": n,
            "null_rate": round(1.0 - nn / n, 4) if n else None,
        }
        if nn:
            vals = s.drop_nulls().unique().head(3).to_list()
            out["samples"] = [str(v)[:40] for v in vals]
            if s.dtype.is_numeric():
                out["range"] = [float(s.min()), float(s.max())]  # type: ignore[arg-type]
        else:
            out["samples"] = []
            out["range"] = None
        return out
    except Exception as exc:  # noqa: BLE001
        return {"status": "not_probed", "why": f"读取失败: {type(exc).__name__}: {exc}"[:160]}


def main() -> int:
    d = json.loads(MAP.read_text(encoding="utf-8"))
    rows = {(r["table"], r["tsp_field"]): r for r in d["rows"]}
    blocked = d["blocked"]

    by_table: dict[str, list[dict]] = defaultdict(list)
    for b in blocked:
        r = rows.get((b["table"], b["tsp_field"]), {})
        item = dict(b)
        item["dtype"] = r.get("dtype")
        item["null_rate"] = r.get("null_rate")
        item["definition"] = r.get("definition")
        item["inputs"] = r.get("formula_if_derived")
        item["probe"] = probe(b["table"], b["tsp_field"])
        by_table[b["table"]].append(item)

    n_blocked = sum(1 for b in blocked if b["status"] == "blocked")
    n_pending = sum(1 for b in blocked if b["status"] == "pending")

    L = [
        "# 阻塞 / 待确认字段人工确认清单",
        "",
        f"生成时间：{datetime.now(UTC).astimezone().isoformat(timespec='seconds')}　"
        f"来源：`hermes_bridge/TSP_FIELD_MAPPING.json`",
        "",
        f"- 总计 **{len(blocked)}** 条：`blocked` **{n_blocked}**（语义不明或源缺失）、"
        f"`pending` **{n_pending}**（有候选但缺验证样本）",
        f"- 覆盖 {len(by_table)} 张表；另有 "
        f"**{d['n_fields'] - len(blocked)}** 条已 verified/derived，不在本清单",
        "",
        "## 确认口径（不做的事）",
        "",
        "本清单**不猜**。每条只给：字段名、当前判定理由、以及从真实 parquet 取到的实证"
        "（dtype / 行数 / 空值率 / 非空样本值 / 数值范围）。确认方据此判断该字段的语义与单位。",
        "",
        "> `not_probed` 表示该表在本机没有对应 parquet 或该列不存在 —— 这本身也是信息："
        "说明它是**声明了但没有落地**的字段。",
        "",
        "## 按表汇总",
        "",
        "| 表 | 条数 | blocked | pending | 有实证 |",
        "|---|---:|---:|---:|---:|",
    ]
    for t in sorted(by_table, key=lambda x: -len(by_table[x])):
        items = by_table[t]
        nb = sum(1 for i in items if i["status"] == "blocked")
        npd = sum(1 for i in items if i["status"] == "pending")
        npr = sum(1 for i in items if i["probe"]["status"] == "probed")
        L.append(f"| `{t}` | {len(items)} | {nb} | {npd} | {npr} |")

    for t in sorted(by_table, key=lambda x: -len(by_table[x])):
        L += ["", f"## `{t}`（{len(by_table[t])} 条）", "",
              "| 字段 | 状态 | 判定理由 | dtype | 空值率 | 样本值 / 范围 | 实证来源 |",
              "|---|---|---|---|---:|---|---|"]
        for i in sorted(by_table[t], key=lambda x: x["tsp_field"]):
            p = i["probe"]
            if p["status"] == "probed":
                samp = ", ".join(p.get("samples") or []) or "（全空）"
                rng = p.get("range")
                if rng:
                    samp += f"　range [{rng[0]:.4g}, {rng[1]:.4g}]"
                src = f"`{p['file']}`"
                dtype = p["dtype"]
                nr = p["null_rate"]
                nr_s = f"{nr:.2%}" if nr is not None else "-"
            else:
                samp = f"未取到：{p['why']}"
                src = "-"
                dtype = i.get("dtype") or "-"
                nr_s = f"{i['null_rate']:.2%}" if isinstance(i.get("null_rate"), (int, float)) else "-"
            L.append(f"| `{i['tsp_field']}` | {i['status']} | {i['reason']} | {dtype} | {nr_s} | {samp} | {src} |")

    # 分类小结：哪些是「结构性缺列」，哪些是「源站列名待确认」
    reasons = defaultdict(int)
    for b in blocked:
        reasons[b["reason"]] += 1
    L += ["", "## 按理由归类", "", "| 理由 | 条数 |", "|---|---:|"]
    for k, v in sorted(reasons.items(), key=lambda x: -x[1]):
        L.append(f"| {k} | {v} |")

    L += [
        "",
        "## 如何消除本清单里的条目",
        "",
        "1. **源站列名待确认**（如 `adj_factor.dividend`）：到 provider 的原始响应里核对列名，"
        "在 `scripts/r31_recon_list.py` 的 `SOURCE_TO_TSP` 补别名，并用该列的真实样本值验证单位；"
        "重跑 `r31_recon_list.py` 后状态自动变 verified。",
        "2. **声明了但未落地**（`not_probed`）：属于数据层缺口，不是映射缺口。"
        "要么补同步，要么在字典里标 `in_panel=false` 并在评估产物里记 `status=not_in_panel`。",
        "3. **中间量列**（`factor_values_mid` 的 99 条 `mid_*`）：它们是派生中间量，"
        "源站无对应字段，正确状态是 derived 而非 blocked —— 若仍留在本清单，说明 `inputs` 缺失，"
        "需要补公式。",
        "",
    ]
    OUT_MD.write_text("\n".join(L) + "\n", encoding="utf-8")

    print(f"写入 {OUT_MD.relative_to(PROJECT)}")
    print(f"blocked {n_blocked} / pending {n_pending} / 表 {len(by_table)}")
    print("有实证的条目:", sum(1 for items in by_table.values()
                           for i in items if i["probe"]["status"] == "probed"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
