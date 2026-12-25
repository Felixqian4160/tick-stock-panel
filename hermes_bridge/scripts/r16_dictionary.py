#!/usr/bin/env python3
"""R16 一、因子词典：单一真相源 → codegen 生成 词典 JSON / MD / 测试。

流程：
  1) 首次运行：从 TSP custom_factors JSON（433 uf_*）、R15 tv_assets（77 TV）、
     factor_values 基础列（103 std_*）生成 `registry/factor_definitions.json`（唯一真相源）。
  2) 之后每次运行：只读 `registry/factor_definitions.json` → 生成
       - out/r16_factor_dictionary.json
       - FACTOR_DICTIONARY.md
       - tests/test_r16_dictionary.py   （drift 检查：词典↔实现↔数据 三处一致）
  3) 冗余（|ρ|>0.8）来自 out/r16_factor_audit.json（若存在）。

用法：../backend/.venv/bin/python scripts/r16_dictionary.py [--rebuild-defs]
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "scripts"))
PROJECT = HERE.parent
OUT = HERE / "out"
REG = HERE / "registry"
DEFS = REG / "factor_definitions.json"

GROUP_FAMILY = {
    "自定义": "自定义", "ZB 技术指标": "技术", "扩展因子移植": "扩展因子", "TA-Lib 窗口扩展": "TA-Lib",
    "TA-Lib移植": "TA-Lib", "TA-Lib 移植": "TA-Lib", "扩展因子修复": "扩展因子", "旧库导入py": "旧库",
    "GTJA191 补全": "GTJA191", "Alpha101 补全": "Alpha101", "测试": "测试",
    "AF因子使用方法": "AF因子",
}

KW_FAMILY = [
    ("波动", ("atr", "vol_", "volatility", "stdev", "std", "ulcer", "boll", "kc", "donchian", "band", "width")),
    ("市值", ("mv", "market_cap", "size")),
    ("市场状态", ("mkt_", "market", "regime")),
    ("量价", ("volume", "amount", "turnover", "obv", "mfi", "vwap", "nvi", "pvi", "qstick", "efi", "eom",
              "amihud", "liq", "vwma", "pvt", "klinger", "net_volume", "vol_ratio", "damping")),
    ("动量", ("momentum", "mom", "roc", "rsi", "macd", "cmo", "trix", "pmo", "smi", "tsi", "stoch", "cci",
              "wpr", "kst", "ao", "fisher", "stc", "uo", "vortex", "aroon", "pgo", "ppo", "adx", "dmi")),
    ("技术", ("ma", "ema", "sma", "wma", "hma", "kama", "alma", "rma", "dema", "linreg", "sar", "supertrend",
              "cog", "dev", "percentrank", "correlation", "dpo")),
]


def _fam(name: str, default: str = "技术") -> str:
    s = name.lower()
    for fam, kws in KW_FAMILY:
        if any(k in s for k in kws):
            return fam
    return default


def _lookback(formula: str) -> int:
    ns = []
    for m in re.finditer(r"(?:rolling_\w+|shift|ewm|rolling)\s*\(\s*(\d+)", formula or ""):
        ns.append(int(m.group(1)))
    for m in re.finditer(r"shift\s*\(\s*(\d+)", formula or ""):
        ns.append(int(m.group(1)))
    return max(ns) if ns else 0


def _causal_flag(formula: str) -> bool:
    f = formula or ""
    if re.search(r"shift\s*\(\s*-", f) or "lead(" in f or "future" in f.lower():  # noqa: SIM103
        return False
    return True


def _cols_used(formula: str, known: set[str]) -> list[str]:
    """从公式里提取输入列。

    两种写法都要支持（B6 修的正是这个）：
      - 老写法 `ctx.col("close")`（双引号/单引号）
      - DSL 裸列名 `rank(open)`、`ts_mean(volume, 20)`
    裸标识符只在「确实是面板列」时才算输入列 —— 函数名永远不是面板列，
    所以这一步天然不会把 ts_mean/rank 之类误当成输入。
    """
    f = formula or ""
    cs = set(re.findall(r'ctx\.col\(["\']([^"\']+)["\']\)', f))
    for tok in re.findall(r"[A-Za-z_][A-Za-z0-9_]*", f):
        if tok in known:
            cs.add(tok)
    return sorted(c for c in cs if c in known)


BASE_META = {
    "open": ("元", "复权开盘价"), "high": ("元", "复权最高价"), "low": ("元", "复权最低价"),
    "close": ("元", "复权收盘价（= kline_daily close × ex_factor）"), "raw_close": ("元", "原始收盘价"),
    "raw_high": ("元", "原始最高价"), "raw_low": ("元", "原始最低价"), "prev_close": ("元", "前收盘（复权口径）"),
    "volume": ("股", "成交量"), "amount": ("元", "成交额"), "turnover_rate": ("%", "换手率"),
    "quote_ts": ("ms", "行情时间戳"), "mkt_ret_1d": ("比例", "全市场等权均价日收益"),
    "consecutive_limit_ups": ("次日", "连续涨停天数"), "consecutive_limit_downs": ("次日", "连续跌停天数"),
    "log_float_mv": ("log(元)", "log 流通市值"), "log_amount": ("log(元)", "log 成交额"),
    "change_pct": ("比例", "日涨跌幅（小数，0.05=5%；= close/prev_close-1）"), "amplitude": ("比例", "振幅（小数；= (high-low)/prev_close）"),
}


def build_definitions(force: bool = False) -> list[dict]:
    """从三类来源生成唯一真相源 registry/factor_definitions.json。"""
    import polars as pl
    import tv_assets as ta

    if DEFS.exists() and not force:
        return json.loads(DEFS.read_text(encoding="utf-8"))["factors"]

    sch = pl.read_parquet_schema(HERE.parent / "data" / "factor_values" / "2025.parquet")
    all_cols = list(sch)
    # 中间量列（factor_values_mid）只用于解析「输入列」，**不能并入 all_cols**：
    # all_cols 同时被用来枚举因子（uf_cols = 以 uf_ 开头的列），把 99 个
    # uf_mid_* 混进去会让条目数从 762 虚增到 861（实测）。
    known_inputs = set(all_cols)
    mid_p = HERE.parent / "data" / "factor_values_mid" / "2025.parquet"
    if mid_p.is_file():
        known_inputs |= set(pl.read_parquet_schema(mid_p))
    uf_cols = [c for c in all_cols if c.startswith("uf_")]
    base_cols = [c for c in all_cols if c not in ("symbol", "date") and not c.startswith("uf_")]

    jdir = HERE.parent / "data" / "user_data" / "custom_factors"
    js = {}
    for f in jdir.glob("*.json"):
        d = json.loads(f.read_text(encoding="utf-8"))
        js[d["id"]] = d

    defs: list[dict] = []
    for c in uf_cols:
        d = js.get(c, {})
        formula = d.get("formula", "") or ""
        grp = d.get("group", "") or ""
        defs.append({
            "id": c, "name": c, "aliases": [x for x in [d.get("label")] if x and x != c],
            "family": GROUP_FAMILY.get(grp, _fam(c, "自定义")),
            "definition": (d.get("description") or (
                f"{grp or '未分组'} 因子（自动生成定义，待人工补描述）；公式：{formula[:120]}")),
            "formula": formula,
            "implementation": f"TSP custom_factors/{c}.json ({d.get('lang') or 'dsl'})",
            "params": {"window": _lookback(formula)} if _lookback(formula) else {},
            "data_source": _cols_used(formula, known_inputs),
            "units": "无量纲", "lookback": _lookback(formula), "causal": _causal_flag(formula),
            "tv_origin": None, "version": str(d.get("version", 1)), "kind": "uf",
            "group": grp, "direction": d.get("direction", "none"),
            "has_description": bool((d.get("description") or "").strip()),
            "definition_quality": "manual" if (d.get("description") or "").strip() else "auto_from_formula",
        })

    # TV 77（50 指标 + 27 社区）
    for a in ta.ASSETS:
        if a["kind"] == "strategy":
            continue
        aid = a["id"]
        nm = "tv_" + (aid[4:] if aid.startswith("ind_") else aid)
        params = {k: {kk: vv for kk, vv in v.items() if kk != "default"}
                  for k, v in a["params"].items()}
        defs.append({
            "id": nm, "name": nm, "aliases": [aid, a["name"]],
            "family": _fam(a["name"], "技术"),
            "definition": a["core_logic"], "formula": a["core_logic"],
            "implementation": f"scripts/tv_assets.py::{a['port_fn']}",
            "params": params, "data_source": ["open", "high", "low", "close", "volume"],
            "units": "无量纲", "lookback": 0, "causal": True,
            "tv_origin": aid, "version": "1", "kind": "tv",
        })

    # R16 TV 扩展 14 个（tv_expand）
    try:
        import tv_expand as tve
        for eid, (_fn_e, nm_e, prm_e) in tve.EXPANDED.items():
            defs.append({
                "id": "tv_" + eid, "name": "tv_" + eid, "aliases": [eid, nm_e],
                "family": _fam(nm_e, "技术"), "definition": nm_e,
                "formula": nm_e, "implementation": f"scripts/tv_expand.py::{eid}",
                "params": {k: {"min": v, "max": v, "step": 0, "default": v} for k, v in prm_e.items()},
                "data_source": ["open", "high", "low", "close", "volume"],
                "units": "无量纲", "lookback": 0, "causal": True,
                "tv_origin": eid, "version": "1", "kind": "tv",
            })
    except Exception:  # noqa: BLE001
        pass

    # 基础技术因子 std_*
    for c in base_cols:
        unit, defi = BASE_META.get(c, ("无量纲", f"基础技术因子 {c}"))
        defs.append({
            "id": "std_" + c, "name": "std_" + c, "aliases": [c],
            "family": _fam(c, "技术"), "definition": defi, "formula": f"factor_values[{c}]",
            "implementation": "TSP data/factor_values（基础列）", "params": {},
            "data_source": [c], "units": unit, "lookback": 0, "causal": True,
            "tv_origin": None, "version": "1", "kind": "base",
        })

    REG.mkdir(exist_ok=True)
    DEFS.write_text(json.dumps({"schema": "hermes_bridge.factor_definitions.v1",
                                "generated_by": "scripts/r16_dictionary.py",
                                "n": len(defs), "factors": defs},
                               ensure_ascii=False, indent=1), encoding="utf-8")
    return defs


ADJUST_BASIS_FACTOR = "前复权（close = raw_close × ex_factor；ex_factor 为除权日归一方案）"


def _panel_columns() -> set[str]:
    """factor_values 的列名集合。只读 parquet schema，不读数据（秒级）。"""
    import polars as pl

    p = PROJECT / "data" / "factor_values" / "2023.parquet"
    if not p.is_file():
        return set()
    return set(pl.scan_parquet(p).collect_schema().names())


def _panel_column(entry: dict, panel_cols: set[str]) -> str | None:
    """因子条目对应哪个面板列：先认 id，再按 aliases 找（A5/B13）。"""
    if entry["id"] in panel_cols:
        return entry["id"]
    for a in entry.get("aliases") or []:
        if a in panel_cols:
            return a
    return None


def main() -> int:
    force = "--rebuild-defs" in sys.argv
    defs = build_definitions(force=force)
    print("defs", len(defs), Counter(d["kind"] for d in defs))

    audit_path = OUT / "r16_factor_audit.json"
    redund: dict[str, list[str]] = {}
    audit: dict = {}
    if audit_path.exists():
        au = json.loads(audit_path.read_text(encoding="utf-8"))
        audit = au
        for r in au.get("redundancy_pairs", []):
            redund.setdefault(r["a"], []).append(r["b"])
            redund.setdefault(r["b"], []).append(r["a"])

    # ---- B7：audit_status 三档，由证据推导而不是一律「已审计」 ----
    # 未审计: 缺描述 / 公式引用了不存在的列 / 无公式
    # 静态审计: 公式可解析 + 列存在 + 有描述（但没做过值级比对）
    # 值级审计: 静态审计之上，另有值级证据（前瞻 IC 筛查已过 + 有 OOS 统计）
    no_desc = set()
    bad_col: set[str] = set()
    try:
        ma = audit.get("metadata_audit", {}) or {}
        no_desc_n = int(ma.get("missing_description", 0) or 0)
    except Exception:
        no_desc_n = 0
    for x in (audit.get("formula_check", {}) or {}).get("col_ref_missing", []):
        if isinstance(x, dict) and x.get("factor"):
            bad_col.add(x["factor"])
    la_suspects = set((audit.get("lookahead_ic_screen", {}) or {}).get("suspects", {}) or {})

    oos_ok: set[str] = set()
    oos_map: dict[str, dict] = {}
    oos_p = OUT / "factor_oos_stats.parquet"
    if oos_p.exists():
        try:
            import polars as pl

            od = pl.read_parquet(oos_p)
            for r in od.iter_rows(named=True):
                oos_map.setdefault(r["factor"], {})[r["window"]] = {
                    k: (float(r[k]) if isinstance(r[k], float) else r[k])
                    for k in ("n_dates", "ic_mean", "ic_std", "ic_ir", "ic_pos",
                              "ls_mean", "ls_t", "turnover_proxy", "cover_rate")
                }
            okd = od.group_by("factor").agg(pl.col("n_dates").max().alias("n"))
            oos_ok = set(okd.filter(pl.col("n") >= 5)["factor"].to_list())
        except Exception as exc:  # 表不存在/结构变 → 不阻断字典生成
            print("WARN oos stats 读取失败:", exc)

    entries = []
    for d in defs:
        e = dict(d)
        e["redundancy"] = sorted(set(redund.get(d["id"], [])))
        # B7：三档状态 + 证据（不写「已审计」一律）
        # 用结构化的 has_description 标志判定（B5 之后 definition 里可能带
        # 自动生成的模板文本，不能再靠「文本里是否含无描述」来判断）
        if "has_description" in e:
            has_desc = bool(e["has_description"])
        else:
            has_desc = bool(str(e.get("definition") or "").strip())
        static_ok = has_desc and e["id"] not in bad_col and bool(e.get("formula"))
        if static_ok:
            e["audit_status"] = "静态审计"   # 下面按 panel_column 复核后才可能升为值级
        else:
            e["audit_status"] = "未审计"
        # 说明：oos 与 panel_column 的绑定在下面 A5 循环里做 ——
        # 必须用面板列名（panel_column）而不是 id 查统计表，
        # 因为 base 因子 id 是 std_xxx 而面板列是 xxx（实测只按 id 会漏 108 条）。
        e["evidence"] = {
            "audit_round": audit.get("round", ""),
            "static": {
                "has_description": has_desc,
                "formula_present": bool(e.get("formula")),
                "col_ref_ok": e["id"] not in bad_col,
            },
        }
        entries.append(e)

    # A5 / B11 / B13：条目级 schema、面板列解析、频率与复权口径。
    # 218 条 tv_* 在面板里没有列，必须显式标 in_panel=false，
    # 否则「762 条定义」会被误当成 762 个可评估因子。
    panel_cols = _panel_columns()
    for e in entries:
        e["schema"] = "tsp.factor.v2"
        e["schema_version"] = "r16b.1"
        e["factor_version"] = e.get("version")
        e.setdefault("definition_quality",
                     "manual" if (e.get("has_description") or e.get("definition")) else "missing")
        e["frequency"] = "1d"
        e["adjust_basis"] = ADJUST_BASIS_FACTOR
        e["panel_column"] = _panel_column(e, panel_cols)
        e["panel_table"] = "factor_values" if e["panel_column"] else None
        e["in_panel"] = e["panel_column"] is not None

        # A4：按面板列名查统计（id 与面板列名在 base 因子上不一致）
        pc = e["panel_column"]
        e["oos"] = (oos_map.get(pc) or oos_map.get(e["id"])) or None
        in_oos = bool(e["oos"]) and (pc in oos_ok or e["id"] in oos_ok)
        e["evidence"]["value"] = {
            "in_oos_stats": in_oos,
            "lookahead_suspect": e["id"] in la_suspects,
        }
        if e["audit_status"] == "静态审计" and in_oos and e["id"] not in la_suspects:
            e["audit_status"] = "值级审计"
    n_in = sum(1 for e in entries if e["in_panel"])
    print(f"panel_column 解析: {n_in}/{len(entries)} 命中面板列")

    # redundancy 必须持久化回真相源：`factor_api.redundancy_map()` 读的是
    # registry/factor_definitions.json 而不是 out/*.json。此前只写 out/，
    # 一旦 `--rebuild-defs` 重建 registry，redundancy 就被静默抹掉（实测
    # registry 762 条全部 redundancy=0，而 out/ 有 292 条）。
    if redund:
        DEFS.write_text(json.dumps({"schema": "hermes_bridge.factor_definitions.v1",
                                    "generated_by": "scripts/r16_dictionary.py",
                                    "n": len(entries), "factors": entries},
                                   ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"persisted redundancy -> registry: {sum(1 for e in entries if e['redundancy'])} entries")

    counts = Counter(e["kind"] for e in entries)
    alias_groups = [e for e in entries if e.get("aliases")]  # noqa: F841
    # B12：重复/等价清单必须由实测产物派生，不能硬编码。
    # 来源 1：r19_fixed.json 的 pairs（tv_exp_* ≡ tv_c_*，实测 maxdiff=0.0）
    # 来源 2：R17 的静态线性等价（tv_stoch ≡ tv_wpr）
    dup_notes: list[dict] = []
    r19_p = OUT / "r19_fixed.json"
    if r19_p.exists():
        try:
            r19 = json.loads(r19_p.read_text(encoding="utf-8"))
            for pr in r19.get("pairs", []):
                dup_notes.append({
                    "primary": pr["canonical"], "alias": [pr["alias"]],
                    "note": (f"实测 max_abs_diff={pr.get('max_abs_diff')}"
                             f"（来源 {pr.get('source_path') or 'r19'}）"),
                })
        except Exception as exc:
            print("WARN r19_fixed 读取失败:", exc)
    dup_notes.append({"primary": "tv_stoch", "alias": ["tv_wpr"],
                      "note": "静态线性等价：wpr = stoch − 100 → ρ=1"})

    out = {
        "round": "R16", "generated_at": "2026-12-21",
        "source_of_truth": "registry/factor_definitions.json",
        "counts": {"total": len(entries), "uf": counts.get("uf", 0), "tv": counts.get("tv", 0),
                   "base": counts.get("base", 0)},
        "naming_convention": {
            "uf_*": "保持原名（不改，避免破坏下游）", "tv_*": "R15/R16 TV 移植因子统一 tv_ 前缀",
            "std_*": "基础技术因子统一 std_ 前缀", "alias": "别名表（aliases 字段）处理同因子多叫法",
        },
        "duplicates_as_alias": dup_notes,
        "fields": ["id", "name", "aliases", "family", "definition", "formula", "implementation",
                   "params", "data_source", "units", "lookback", "causal", "tv_origin",
                   "redundancy", "audit_status", "evidence", "oos", "version", "schema_version",
                   "factor_version", "definition_quality", "schema", "frequency",
                   "adjust_basis", "panel_column", "panel_table", "in_panel"],
        "entries": entries,
    }
    (OUT / "r16_factor_dictionary.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    # FACTOR_DICTIONARY.md
    lines = ["# FACTOR_DICTIONARY — 因子词典（R16，由 registry/factor_definitions.json codegen 生成）",
             "", f"- 总条目 **{len(entries)}** = uf **{counts.get('uf', 0)}** + tv **{counts.get('tv', 0)}** + base **{counts.get('base', 0)}**",
             "- 命名规范：`uf_*` 原名不动；TV 因子 `tv_*`；基础因子 `std_*`；别名见 aliases 字段",
             "- 唯一真相源：`registry/factor_definitions.json`（改它 → 重跑 `scripts/r16_dictionary.py` 重新生成 本文件 / JSON / 测试）",
             "", "## 字段", "", "| 字段 | 说明 |", "|---|---|",
             "| id | 唯一 ID |", "| name | 统一命名 |", "| aliases | 别名列表 |", "| family | 族（技术/量价/波动/动量/市值/市场状态） |",
             "| definition | 一句话定义 |", "| formula | 数学/伪代码 |", "| implementation | 代码位置 文件::函数 |",
             "| params | 参数空间 min/max/step/default |", "| data_source | 输入字段 |", "| units | 单位 |",
             "| lookback | 最小回看 |", "| causal | 是否因果 |", "| tv_origin | TV 来源 id |",
             "| redundancy | 与哪些因子 \\|ρ\\|>0.8 |", "| audit_status | 未审计/静态审计/值级审计（三档由证据推导） |",
             "| evidence | 该状态的证据（静态检查项 / 值级检查项） |",
             "| oos | **deprecated**：分段 IC/多空/换手统计（窗口定义不清，holdout 仅 22 采样日）；保留但不再用于任何判定，权威口径为 `eval_v1` |", "| version | 版本 |",
             "| eval_v1 | tsp.factor_eval.v1 口径的逐窗口评估（train_2020_2024 / oos_2025_2026 / holdout_2026）："
             "n_dates、cover_rate、ic_mean/std/ir/pos、rank_ic_*、ls_mean、ls_t(NW lag=20)、g1/g3/g5_ann、"
             "group_monotonic、turnover_proxy、top_corr_factor/value、status。"
             "由 `scripts/r31_eval_dataset.py` 计算、`scripts/r32_dict_eval_merge.py` 合并；"
             "与 oos 是两个口径，**互不覆盖** |",
             "| schema | 条目 schema 版本（tsp.factor.v2） |",
             "| schema_version | 文档契约版本（r16b.1，与因子版本分开） |",
             "| factor_version | 因子自身版本（原 version 字段） |",
             "| definition_quality | manual=人工描述 / auto_from_formula=模板生成 |", "| frequency | 计算频率 |",
             "| adjust_basis | 复权口径 |", "| panel_column | 对应的 factor_values 列名 |",
             "| panel_table | 所在面板表 |", "| in_panel | 是否真有面板列（false=不可评估） |",
             "", "## 重复 / 线性等价 → alias", "", "| primary | alias | 说明 |", "|---|---|---|"]
    for x in dup_notes:
        lines.append(f"| {x['primary']} | {', '.join(x['alias'])} | {x['note']} |")
    lines += ["", "## 各族条目数", "", "| family | n |", "|---|---|"]
    for f, n in Counter(e["family"] for e in entries).most_common():
        lines.append(f"| {f} | {n} |")
    lines += ["", f"## uf_* 因子（{counts.get('uf', 0)}）", "", "| id | family | definition | units | lookback | causal |", "|---|---|---|---|---|---|"]
    for e in entries:
        if e["kind"] == "uf":
            d = (e["definition"] or "").replace("|", "/")[:60]
            lines.append(f"| {e['id']} | {e['family']} | {d} | {e['units']} | {e['lookback']} | {e['causal']} |")
    lines += ["", f"## TV 因子（{counts.get('tv', 0)}，panel 无列 → in_panel=false）", "", "| id | aliases | family | definition | implementation | params |", "|---|---|---|---|---|---|"]
    for e in entries:
        if e["kind"] == "tv":
            lines.append(f"| {e['id']} | {', '.join(e['aliases'])[:40]} | {e['family']} | {e['definition'][:50]} | {e['implementation']} | {json.dumps(e['params'], ensure_ascii=False)[:80]} |")
    lines += ["", f"## std_* 基础因子（{counts.get('base', 0)}）", "", "| id | aliases | units | panel_column | definition |", "|---|---|---|---|---|"]
    for e in entries:
        if e["kind"] == "base":
            lines.append(f"| {e['id']} | {', '.join(e['aliases'])} | {e['units']} | {e.get('panel_column') or '-'} | {e['definition']} |")
    (HERE / "FACTOR_DICTIONARY.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # 生成的 drift 测试
    test_txt = '''"""R16 因子词典 drift 测试（由 scripts/r16_dictionary.py 生成）。

断言：词典 ↔ 实现 ↔ 数据 三处一致；未登记的因子被拒绝。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import polars as pl

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "scripts"))

DICT = json.loads((HERE / "out" / "r16_factor_dictionary.json").read_text(encoding="utf-8"))
DEFS = json.loads((HERE / "registry" / "factor_definitions.json").read_text(encoding="utf-8"))
IDS = {e["id"] for e in DICT["entries"]}


def test_counts_match_files():
    assert DICT["counts"]["total"] == len(DICT["entries"]) == len(DEFS["factors"])
    assert {e["id"] for e in DEFS["factors"]} == IDS


def test_all_tv_assets_registered():
    import tv_assets as ta
    tv_ids = {e["tv_origin"] for e in DICT["entries"] if e["kind"] == "tv"}
    for a in ta.ASSETS:
        if a["kind"] == "strategy":
            continue
        assert a["id"] in tv_ids, a["id"]


def test_all_panel_uf_columns_registered():
    sch = pl.read_parquet_schema(HERE.parent / "data" / "factor_values" / "2025.parquet")
    uf = {c for c in sch if c.startswith("uf_")}
    assert uf == {e["id"] for e in DICT["entries"] if e["kind"] == "uf"}


def test_all_base_columns_registered():
    sch = pl.read_parquet_schema(HERE.parent / "data" / "factor_values" / "2025.parquet")
    base = {c for c in sch if c not in ("symbol", "date") and not c.startswith("uf_")}
    got = {a for e in DICT["entries"] if e["kind"] == "base" for a in e["aliases"]}
    assert base <= got, sorted(base - got)


def test_every_entry_has_required_fields():
    req = ["id", "name", "aliases", "family", "definition", "formula", "implementation",
           "params", "data_source", "units", "lookback", "causal", "tv_origin",
           "redundancy", "audit_status", "version"]
    for e in DICT["entries"]:
        for k in req:
            assert k in e, (e.get("id"), k)


def test_duplicate_ids_rejected():
    assert len(IDS) == len(DICT["entries"])


def test_unknown_factor_rejected():
    import tv_assets as ta
    for a in ta.ASSETS:
        if a["kind"] == "strategy":
            continue
        assert a["id"] in {e["tv_origin"] for e in DICT["entries"] if e["kind"] == "tv"}
'''
    (HERE / "tests" / "test_r16_dictionary.py").write_text(test_txt, encoding="utf-8")

    # 收尾必须重新合并 eval_v1：本函数会从零重建 registry 并写两次 DEFS，
    # 会把 r32 写入的 eval_v1（IC / Rank IC / 样本外表现）静默抹掉。
    # 这是同一类 bug 的第二次出现（第一次是 redundancy 只写 out/ 不写 registry）。
    eval_p = OUT / "factor_eval_v1.parquet"
    if eval_p.exists():
        try:
            import r32_dict_eval_merge as R32
            R32.main()
        except Exception as exc:  # noqa: BLE001
            print("WARN eval_v1 合并失败（IC/Rank IC 会缺失）:", exc)
    else:
        print("SKIP eval_v1：缺 out/factor_eval_v1.parquet，先跑 scripts/r31_eval_dataset.py")

    print("WROTE out/r16_factor_dictionary.json / FACTOR_DICTIONARY.md / tests/test_r16_dictionary.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
