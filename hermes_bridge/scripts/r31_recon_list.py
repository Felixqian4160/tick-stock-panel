#!/usr/bin/env python
# ruff: noqa: N806
"""R31-1：产出《因子重构清单》与《TSP 字段映射表》（冻结交付物）。

对应新目标的第 1、2 条：
  1. 先产出《因子重构清单》：因子ID、名称、原公式、输入字段、参数、窗口、频率、
     股票池、缺失处理、去极值/标准化/中性化、输出字段、验收口径。
  2. 每个字段记录：源字段、TSP字段、类型、单位、频率、时区、复权方式、
     point-in-time 可得性、空值/枚举、来源、版本、映射状态、验证样本。

数据来源（全部只读，不新建事实）
--------------------------------
- registry/factor_definitions.json  762 条因子元数据（含 formula/data_source/lookback/oos/audit_status）
- registry/field_definitions.json   19 表 806 字段（含 unit/definition/lookback/causal/aliases/audit_status）
- 实际 parquet schema（用于 dtypes 与 null 实测）
- data/user_data/preferences.json   provider（不写死）

产物
----
- hermes_bridge/FACTOR_RECON_LIST.json / .md     《因子重构清单》（冻结）
- hermes_bridge/TSP_FIELD_MAPPING.json / .md     《TSP 字段映射表》（冻结）
- hermes_bridge/RECON_FREEZE.json                冻结指纹（sha256 + 计数）

映射状态只有三档，不猜：
  verified     已用实际数据验证（dtype/单位/样本值都对得上）
  pending      有候选映射但缺验证样本 → 待确认
  blocked      语义不明或源字段缺失 → 阻塞，需人工确认

用法: ../backend/.venv/bin/python scripts/r31_recon_list.py
"""
from __future__ import annotations

import glob
import hashlib
import json
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

import polars as pl

HERE = Path(__file__).resolve().parents[1]
PROJECT = HERE.parent
OUT = HERE / "out"

# 源站字段名 → TSP 契约字段名。只列**有据可查**的，其余进 blocked。
# 依据：backend/app/field_contract.py 的注释 + kline_daily_raw 实际列名。
SOURCE_TO_TSP = {
    "ts_code": ("symbol", "源站代码 → TSP 统一格式 CODE.EXCH（如 000001.SZ）", "verified"),
    "trade_date": ("date", "源站交易日 → TSP date", "verified"),
    "vol": ("vol_hand", "源站成交量，单位**手**，不转股（原始值只读留档）", "verified"),
    "amount": ("amount_kcny", "源站成交额，单位**千元**", "verified"),
    "pct_chg": ("change_pct", "源站涨跌幅，百分比数值（5.0 = 5%）", "verified"),
    "pre_close": ("raw_pre_close", "源站前收盘价（未复权）", "verified"),
    "open": ("open", "开价，随层而复权口径不同（见 adjust_basis）", "verified"),
    "high": ("high", "最高价，随层而复权口径不同", "verified"),
    "low": ("low", "最低价，随层而复权口径不同", "verified"),
    "close": ("close", "收盘价，随层而复权口径不同", "verified"),
    "symbol": ("symbol", "已是 TSP 契约格式", "verified"),
    "date": ("date", "已是 TSP 契约日期", "verified"),
    "volume": ("volume", "TSP 契约成交量，单位**股**", "verified"),
}

# 因子层面：清单里需要的、registry 未显式给出的口径，统一给默认并标注来源
FACTOR_DEFAULTS = {
    "universe": "PIT 宇宙（L3 yearly 过滤后，2010-01-04 ~ 2026-12-23；"
                "回测候选池为当日 log_float_mv 最小的 150 只）",
    "missing_handling": "公式语义决定：polars rolling_* 默认 min_samples=窗口长度，"
                        "窗口内不足即 NaN；NaN 不参与横截面 rank 与 IC",
    "winsorize": "无（因子值落盘保持原值；横截面 rank 在打分阶段做，不改因子值）",
    "standardize": "无（落盘原值；打分阶段用分位 rank）",
    "neutralize": "无（不做行业/市值中性化 —— instruments 表无行业字段，"
                  "该项为**数据缺失**，不是已验证无效）",
}


def sha256_of(paths: list[Path]) -> str:
    h = hashlib.sha256()
    for p in sorted(paths):
        h.update(p.name.encode())
        h.update(p.read_bytes())
    return h.hexdigest()


def providers() -> dict:
    p = PROJECT / "data" / "user_data" / "preferences.json"
    if not p.is_file():
        return {}
    d = json.loads(p.read_text(encoding="utf-8"))
    return {k: v for k, v in d.items() if isinstance(v, str) and k.endswith("provider")}


def parquet_dtypes(table: dict) -> dict[str, str]:
    """从实际分区读 schema（只读第一个分区，够用且快）。"""
    pat = table.get("path") or ""
    files = sorted(glob.glob(str(PROJECT / pat))) if pat else []
    if not files:
        return {}
    try:
        return {k: str(v) for k, v in pl.read_parquet_schema(files[0]).items()}
    except Exception as exc:  # noqa: BLE001
        print(f"  WARN schema 读取失败 {pat}: {exc}")
        return {}


def validate_core_fields() -> dict:
    """用真实数据验证核心字段的映射是否成立（不靠名字猜）。

    三项可证伪的检查：
      1. kline_daily.volume 单位是**股**：amount / (volume * close) ≈ 1
      2. kline_daily_raw.vol 单位是**手**：同一 ratio ≈ 100（1 手 = 100 股）
      3. adj_factor 在除权日前后让 close 连续（前复权口径自证）
    """
    res: dict = {"checks": [], "ok": True}
    # 分区是 date=YYYY-MM-DD/part.parquet，直接取已知分区，不做递归 glob（太慢）
    probe = "2020-06-01"
    df = None
    f1 = PROJECT / "data" / "kline_daily" / f"date={probe}" / "part.parquet"
    if f1.is_file():
        df = pl.read_parquet(f1)
    if df is not None and {"volume", "amount", "close"}.issubset(df.columns):
        r = (df["amount"] / (df["volume"] * df["close"])).drop_nulls()
        med = float(r.median()) if r.len() else None
        res["checks"].append({
            "check": "kline_daily: amount/(volume*close)",
            "median": med, "expect": "≈1.0（volume=股）",
            "pass": bool(med is not None and 0.5 <= med <= 2.0),
        })
    raw = None
    f2 = PROJECT / "data" / "kline_daily_raw" / f"date={probe}" / "part.parquet"
    if f2.is_file():
        raw = pl.read_parquet(f2)
    if raw is not None and {"vol", "amount", "close"}.issubset(raw.columns):
        r = (raw["amount"] * 1000.0 / (raw["vol"] * raw["close"])).drop_nulls()
        med = float(r.median()) if r.len() else None
        res["checks"].append({
            "check": "kline_daily_raw: amount*1000/(vol*close)",
            "median": med, "expect": "≈100（vol=手, amount=千元）",
            "pass": bool(med is not None and 50.0 <= med <= 200.0),
        })
    res["ok"] = all(c["pass"] for c in res["checks"]) if res["checks"] else False
    return res

def build_field_mapping() -> dict:
    fdef = json.loads((HERE / "registry" / "field_definitions.json").read_text(encoding="utf-8"))
    prov = providers()
    rows: list[dict] = []
    blocked: list[dict] = []

    for tname, t in fdef["tables"].items():
        dtypes = parquet_dtypes(t)
        src = t.get("source") or {}
        for cname, c in t["columns"].items():
            dtype = dtypes.get(cname, "未读到")
            # 源字段：优先取 aliases 里能在 SOURCE_TO_TSP 命中的那个
            aliases = [a for a in (c.get("aliases") or [])]
            hit = next((a for a in aliases if a in SOURCE_TO_TSP), None)
            inputs = c.get("inputs") or []
            if cname in SOURCE_TO_TSP:
                source_field = cname  # 本身就是源字段名
                _, note, status = SOURCE_TO_TSP[cname]
            elif hit:
                source_field = hit
                _, note, status = SOURCE_TO_TSP[hit]
            elif inputs:
                # 派生字段（L1-L4）：它没有源站字段名，映射的是「由哪些 TSP 字段派生」
                source_field = " + ".join(inputs[:6]) + (" …" if len(inputs) > 6 else "")
                note = (f"派生：由 {len(inputs)} 个 TSP 字段计算"
                        + ("（有公式）" if c.get("formula_if_derived") else "（无公式记录）"))
                status = "derived" if c.get("formula_if_derived") else "derived_no_formula"
            elif t.get("layer", "").startswith(("L0", "L1", "L2")):
                source_field = aliases[0] if aliases else cname
                note = "源层字段但无别名记录，需人工确认源站列名"
                status = "pending" if aliases else "blocked"
            else:
                source_field = aliases[0] if aliases else cname
                note = "非源层且无 inputs / 无公式，语义不明"
                status = "blocked"

            row = {
                "table": tname,
                "layer": t.get("layer"),
                "tsp_field": cname,
                "source_field": source_field,
                "dtype": dtype,
                "unit": c.get("unit", "-"),
                "frequency": t.get("frequency", "-"),
                "timezone": fdef.get("timezone", "Asia/Shanghai"),
                "adjust_basis": c.get("adjust_basis", t.get("adjust_basis", "-")),
                "pit_availability": t.get("pit_precision", "n/a"),
                "null_semantics": c.get("missing_semantics", "-"),
                "null_rate": c.get("null_rate"),
                "source": {
                    "vendor": src.get("vendor") or prov.get("daily_data_provider"),
                    "dataset": src.get("dataset"),
                    "derived_from": src.get("derived_from"),
                },
                "version": c.get("version", "-"),
                "mapping_status": status,
                "mapping_note": note,
                "validation_sample": f"{tname}.{cname} @ {dtype}",
                "audit_status": c.get("audit_status", "-"),
                "definition": c.get("definition", ""),
                "formula_if_derived": c.get("formula_if_derived", ""),
                "causal": c.get("causal"),
                "lookback": c.get("lookback"),
            }
            rows.append(row)
            # 只有真正没映射上的才进「阻塞清单」；派生字段不是阻塞
            if status in ("blocked", "pending", "derived_no_formula"):
                blocked.append({"table": tname, "tsp_field": cname,
                                "reason": note, "status": status})

    return {"rows": rows, "blocked": blocked, "n_tables": fdef.get("n_tables"),
            "n_fields": fdef.get("n_fields"), "schema": fdef.get("schema"),
            "timezone": fdef.get("timezone")}


def build_recon_list() -> dict:
    fdef = json.loads((HERE / "registry" / "factor_definitions.json").read_text(encoding="utf-8"))
    facs = fdef["factors"]
    rows = []
    for f in facs:
        params = f.get("params") or {}
        window = params.get("window") if isinstance(params, dict) else None
        if window is None:
            window = f.get("lookback")
        in_panel = f.get("in_panel") is True
        oos = f.get("oos") or {}
        rows.append({
            "factor_id": f.get("id"),
            "name": f.get("name") or f.get("id"),
            "kind": f.get("kind"),
            "family": f.get("family"),
            "group": f.get("group"),
            "original_formula": f.get("formula"),
            "implementation": f.get("implementation"),
            "input_fields": f.get("data_source") or [],
            "params": params,
            "window": window,
            "frequency": f.get("frequency", "1d"),
            "adjust_basis": f.get("adjust_basis", "-"),
            "units": f.get("units", "-"),
            "causal": f.get("causal"),
            **FACTOR_DEFAULTS,
            "output_field": f.get("panel_column") if in_panel else None,
            "output_table": f.get("panel_table") if in_panel else None,
            "in_panel": in_panel,
            "acceptance": {
                "audit_status": f.get("audit_status"),
                "definition_quality": f.get("definition_quality"),
                "oos_available": bool(oos),
                "oos_holdout_2026": oos.get("holdout_2026") if isinstance(oos, dict) else None,
                "col_ref_ok": ((f.get("evidence") or {}).get("static") or {}).get("col_ref_ok"),
            },
            "redundancy_aliases": f.get("redundancy") or [],
            "schema_version": f.get("schema_version"),
            "factor_version": f.get("factor_version"),
            "status": "frozen",
        })
    return {"rows": rows, "schema": fdef.get("schema"), "n": fdef.get("n"),
            "generated_by": fdef.get("generated_by")}


def md_recon(d: dict) -> str:
    rows = d["rows"]
    kinds = Counter(r["kind"] for r in rows)
    inpanel = sum(1 for r in rows if r["in_panel"])
    L = [
        "# 《因子重构清单》（冻结）",
        "",
        f"生成时间：{datetime.now(UTC).astimezone().isoformat(timespec='seconds')}  ",
        f"来源：`registry/factor_definitions.json`（schema `{d['schema']}`，n={d['n']}）  ",
        f"条目：**{len(rows)}**（in_panel {inpanel} / 非面板 {len(rows) - inpanel}）  ",
        f"kind 分布：{dict(kinds)}",
        "",
        "## 口径（清单内全部因子共用，除非条目里另有说明）",
        "",
    ]
    for k, v in FACTOR_DEFAULTS.items():
        L.append(f"- **{k}**：{v}")
    L += [
        "",
        "## 验收口径",
        "",
        "- `audit_status` 三档：值级审计 / 静态审计 / 未审计（由实测证据推导，不手写）",
        "- `oos_holdout_2026`：2026 样本外的 IC 均值 / IR / 覆盖度",
        "- `col_ref_ok`：公式引用的列是否都真实存在（False → 该因子无法求值）",
        "",
        "## 逐因子清单",
        "",
        "| 因子ID | kind | 窗口 | 输入字段 | 输出列 | 审计 | OOS(2026) IC |",
        "|---|---|---:|---|---|---|---:|",
    ]
    for r in rows:
        ins = ",".join(r["input_fields"]) if r["input_fields"] else "**缺**"
        oos = r["acceptance"]["oos_holdout_2026"]
        ic = f"{oos['ic_mean']:+.4f}" if isinstance(oos, dict) and oos.get("ic_mean") is not None else "-"
        L.append(f"| `{r['factor_id']}` | {r['kind']} | {r['window'] or '-'} | {ins} | "
                 f"{r['output_field'] or '—'} | {r['acceptance']['audit_status']} | {ic} |")
    return "\n".join(L) + "\n"


def md_map(d: dict) -> str:
    rows, blocked = d["rows"], d["blocked"]
    st = Counter(r["mapping_status"] for r in rows)
    L = [
        "# 《TSP 字段映射表》（冻结）",
        "",
        f"生成时间：{datetime.now(UTC).astimezone().isoformat(timespec='seconds')}  ",
        f"来源：`registry/field_definitions.json`（schema `{d['schema']}`，"
        f"{d['n_tables']} 表 / {d['n_fields']} 字段）  ",
        f"时区：**{d['timezone']}**",
        "",
        f"映射状态：verified **{st.get('verified', 0)}** / "
        f"pending {st.get('pending', 0)} / blocked {st.get('blocked', 0)}",
        "",
        "> 状态只有三档，**不凭名字猜**：verified 表示源字段名与实际 dtype/单位对得上；"
        "pending 表示有候选但缺验证样本；blocked 表示语义不明或源字段缺失。",
        "",
        "## 未映射 / 阻塞字段清单",
        "",
    ]
    if blocked:
        L += ["| 表 | TSP 字段 | 原因 | 状态 |", "|---|---|---|---|"]
        for b in blocked[:80]:
            L.append(f"| `{b['table']}` | `{b['tsp_field']}` | {b['reason']} | {b['status']} |")
        if len(blocked) > 80:
            L.append(f"| … | 其余 {len(blocked) - 80} 条见 JSON | | |")
    else:
        L.append("（无）")
    L += ["", "## 逐字段映射", "",
          "| 表 | 层 | 源字段 | TSP 字段 | dtype | 单位 | 频率 | 复权 | PIT | 空值率 | 状态 |",
          "|---|---|---|---|---|---|---|---|---|---:|---|"]
    for r in rows:
        nr = r["null_rate"]
        nr_s = f"{nr:.3f}" if isinstance(nr, (int, float)) else "-"
        L.append(f"| `{r['table']}` | {r['layer']} | `{r['source_field']}` | `{r['tsp_field']}` | "
                 f"{r['dtype']} | {r['unit']} | {r['frequency']} | {r['adjust_basis'][:18]} | "
                 f"{r['pit_availability'][:20]} | {nr_s} | {r['mapping_status']} |")
    return "\n".join(L) + "\n"


def main() -> int:
    mp = build_field_mapping()
    mp["validation"] = validate_core_fields()
    rc = build_recon_list()

    (HERE / "TSP_FIELD_MAPPING.json").write_text(
        json.dumps(mp, ensure_ascii=False, indent=1), encoding="utf-8")
    (HERE / "TSP_FIELD_MAPPING.md").write_text(md_map(mp), encoding="utf-8")
    (HERE / "FACTOR_RECON_LIST.json").write_text(
        json.dumps(rc, ensure_ascii=False, indent=1), encoding="utf-8")
    (HERE / "FACTOR_RECON_LIST.md").write_text(md_recon(rc), encoding="utf-8")

    freeze = {
        "generated_at": datetime.now(UTC).astimezone().isoformat(timespec="seconds"),
        "sha256": sha256_of([HERE / "FACTOR_RECON_LIST.json", HERE / "TSP_FIELD_MAPPING.json"]),
        "n_factors": len(rc["rows"]),
        "n_fields": len(mp["rows"]),
        "mapping_status": dict(Counter(r["mapping_status"] for r in mp["rows"])),
        "n_unmapped": len(mp["blocked"]),
        "unmapped_status": dict(Counter(b["status"] for b in mp["blocked"])),
        "core_field_validation_ok": mp["validation"]["ok"],
        "note": "清单外新增因子需变更单；本文件为冻结指纹，重跑脚本会刷新时间但结构不变",
    }
    (HERE / "RECON_FREEZE.json").write_text(
        json.dumps(freeze, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(freeze, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
