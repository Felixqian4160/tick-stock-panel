"""扫描 TSP 字段逻辑链: 源站字段 → 翻译 → 面板存储 → 指标/因子计算 → 消费方。

产出 data/research/field_lineage_20261213/{FIELD_LINEAGE.md, field_lineage.json}

设计:
  - 五层: L0 源站 / L1 翻译 / L2 存储 / L3 计算 / L4 消费
  - 每个字段一条记录: 层、面板、名称、dtype、来源(上游字段或公式)、消费方、断点判定
  - 断点判定程序化: 无生产者 / 无消费者 / 全空 / 常量 / 单位链断裂
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import polars as pl

REPO = Path("/media/felix/f/quant/tsp/tick-stock-panel")
DATA = REPO / "data"
OUT = DATA / "research" / "field_lineage_20261213"


# ── L0: 源站 → 翻译 的映射 (从 provider / normalizer 代码提取) ────────────
def extract_provider_maps() -> dict:
    """提取每个 provider 的 '源站字段 → TSP 字段' 映射。"""
    maps = {}

    tu = REPO / "backend/app/plugins/tushare/provider.py"
    if tu.exists():
        text = tu.read_text(encoding="utf-8", errors="replace")
        m = {}
        # rename 块: "ts_code": "symbol" 形式
        for src, dst in re.findall(r'"([a-z_]+)":\s*"([a-z_]+)"', text):
            if src in {"ts_code", "trade_date", "vol", "amount", "amt", "datetime", "timestamp"}:
                m.setdefault(src, dst)
        maps["tushare"] = m

    fu = REPO / "backend/app/plugins/fuyao/provider.py"
    if fu.exists():
        text = fu.read_text(encoding="utf-8", errors="replace")
        m = {}
        for src, dst in re.findall(r'"([a-z_]+)":\s*"([a-z_]+)"', text):
            if src in {"ts_code", "trade_date", "vol", "amount", "amt", "datetime", "timestamp"}:
                m.setdefault(src, dst)
        maps["fuyao"] = m

    return maps


def extract_normalizer_map() -> dict:
    """normalizer 的 rename 映射 —— 按函数分别提取, 不混用。

    文件里有两个 rename_map: normalize_daily (源站→契约) 和
    normalize_adj_factors (adj 专用)。合并提取会产出
    `date→trade_date` 这种假映射。
    """
    p = REPO / "packages/tivelo-data/src/tivelo_data/legacy/normalizer.py"
    if not p.exists():
        return {}
    text = p.read_text(encoding="utf-8", errors="replace")
    out: dict[str, dict] = {}
    # 按 def 切块
    blocks = re.split(r"^def\s+(\w+)\(", text, flags=re.M)
    for i in range(1, len(blocks), 2):
        fname, body = blocks[i], blocks[i + 1]
        m = re.search(r"rename_map\s*=\s*\{(.*?)\}", body, re.S)
        if not m:
            continue
        pairs = dict(re.findall(r'"([a-z_]+)":\s*"([a-z_]+)"', m.group(1)))
        if pairs:
            out[fname] = pairs
    return out


# ── L1: 契约换算 ──────────────────────────────────────────
def extract_contract() -> dict:
    p = REPO / "backend/app/field_contract.py"
    if not p.exists():
        return {}
    text = p.read_text(encoding="utf-8", errors="replace")
    out = {"factors": {}, "raw_fields": [], "contract_fields": []}
    for name, val in re.findall(r"(HAND_TO_SHARE|KCNY_TO_YUAN|WAN_TO_YUAN)\s*=\s*([0-9_.]+)", text):
        out["factors"][name] = val
    for name in re.findall(r"^R_(\w+)\s*=\s*\"(\w+)\"", text, re.M):
        out["raw_fields"].append(name[1])
    for name in re.findall(r"^F_(\w+)\s*=\s*\"(\w+)\"", text, re.M):
        out["contract_fields"].append(name[1])
    return out


# ── L3: pipeline 计算列 (alias 名 + 表达式) ────────────────
def extract_pipeline_computed() -> dict[str, str]:
    """从 pipeline.py 提取计算列的释义。

    优先用 ENRICHED_COLUMNS 里人写的中文描述（权威、干净）；
    缺失时才退回从 .alias(...) 反推表达式片段（会是代码碎片，仅兜底）。
    """
    p = REPO / "backend/app/indicators/pipeline.py"
    text = p.read_text(encoding="utf-8", errors="replace")

    out: dict[str, str] = {}

    # 1) ENRICHED_COLUMNS 字典里的 "字段": "中文释义"
    m = re.search(r"ENRICHED_COLUMNS[^=]*=\s*\{(.*?)\n\}", text, re.S)
    if m:
        for name, desc in re.findall(r'"([a-zA-Z_][a-zA-Z0-9_]*)":\s*"([^"]{2,80})"', m.group(1)):
            out[name] = desc

    # 2) 兜底: alias 前的表达式片段（只补 ENRICHED_COLUMNS 没覆盖的）
    for mm in re.finditer(r'\.alias\(\s*"([a-zA-Z_][a-zA-Z0-9_]*)"\s*\)', text):
        name = mm.group(1)
        if name in out:
            continue
        start = max(0, mm.start() - 120)
        snippet = " ".join(text[start:mm.start()].split())
        out[name] = f"表达式: …{snippet[-90:]}"
    return out


# ── L4: 因子定义 (custom + builtin) ───────────────────────
def extract_custom_factors() -> dict[str, dict]:
    out = {}
    d = DATA / "user_data" / "custom_factors"
    if not d.exists():
        return out
    for f in sorted(d.glob("*.json")):
        try:
            j = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        fid = j.get("id")
        if not fid:
            continue
        out[fid] = {
            "label": j.get("label", ""),
            "group": j.get("group", ""),
            "lang": j.get("lang"),
            "direction": j.get("direction"),
            "formula": (j.get("formula") or "").replace("\n", " ")[:300],
            "status": j.get("status"),
            "archived": j.get("archived", False),
        }
    return out


# ── 面板清单与字段 ────────────────────────────────────────
LAYOUTS = {
    "kline_daily_raw": ("hive", "trade_date"),
    "kline_daily": ("hive", "date"),
    "kline_daily_enriched": ("hive", "date"),
    "kline_index_daily": ("hive", "date"),
    "kline_index_enriched": ("hive", "date"),
    "kline_etf_daily": ("hive", "date"),
    "kline_etf_enriched": ("hive", "date"),
    "kline_minute": ("hive", "date"),
    "kline_adj_minute": ("hive", "date"),
    "financials": ("subdir", "report_date"),
    "instruments": ("single", "as_of"),
    "adj_factor": ("single", "trade_date"),
    "adj_factor_etf": ("single", "trade_date"),
    "yearly": ("yearly", "date"),
    "factor_values": ("yearly", "date"),
    "universe_pit": ("single", "snapshot_date"),
    "dragon_tiger": ("hive", "date"),
}


def scan_panels() -> dict:
    """扫描所有面板: 字段 / dtype / null% / nuniq / 行数 / 日期范围。"""
    panels = {}
    for name, (kind, date_col) in LAYOUTS.items():
        base = DATA / name
        if not base.exists():
            continue
        frames = []
        try:
            if kind == "hive":
                parts = sorted(base.glob("date=*/part.parquet"))
                if not parts:
                    continue
                # 采样最新分区做 null 审计 —— 首年(2010)天然缺长窗口暖机,
                # 用它会制造一批假的「全空」因子。
                for p in [parts[-1], parts[len(parts) // 2]]:
                    try:
                        frames.append(pl.read_parquet(p))
                    except Exception:
                        # 单分区损坏/漂移不应拖垮整面板审计: 记一条空帧继续。
                        continue
            elif kind == "yearly":
                files = sorted(base.glob("*.parquet"))
                if not files:
                    continue
                for p in files:
                    frames.append(pl.read_parquet(p))
            elif kind == "single":
                files = sorted(base.glob("*.parquet"))
                if not files:
                    continue
                for p in files:
                    frames.append(pl.read_parquet(p))
            elif kind == "subdir":
                for sub in sorted(base.iterdir()):
                    p = sub / "part.parquet"
                    if p.exists():
                        frames.append(pl.read_parquet(p))
            if not frames:
                continue
            total_rows = sum(f.height for f in frames)
            cols = {}
            for c in frames[0].columns:
                dtype = str(frames[0][c].dtype)
                nulls = 0
                rows = 0
                nu_max = -1
                for f in frames:
                    if c not in f.columns:
                        continue
                    s = f[c]
                    nulls += s.null_count()
                    rows += f.height
                    try:
                        nu_max = max(nu_max, s.n_unique())
                    except Exception:
                        pass
                cols[c] = {
                    "dtype": dtype,
                    "null_pct": round(nulls / max(rows, 1) * 100, 2),
                    "nunique": nu_max,
                }
            panels[name] = {
                "files_sampled": len(frames),
                "rows_sampled": total_rows,
                "columns": cols,
            }
        except Exception as e:  # noqa: BLE001
            panels[name] = {"error": f"{type(e).__name__}: {e}"}
    return panels


def classify_field(panel: str, field: str, meta: dict, ctx: dict) -> dict:
    """给单字段定性: 层 / 来源 / 消费方 / 断点。"""
    # hive 分区键在每个分区里天然单值, 不是「常量列」缺陷
    partition_cols = {"date"} if LAYOUTS.get(panel, ("", ""))[0] == "hive" else set()
    contract = set(ctx["contract"]["contract_fields"])
    raws = set(ctx["contract"]["raw_fields"])
    norm: dict = ctx["normalizer"]
    # 展平: 目标字段 → (来源字段, 所属 normalizer 函数)
    norm_flat = {}
    for fn, pairs in norm.items():
        for src, dst in pairs.items():
            norm_flat.setdefault(dst, (src, fn))
    computed = ctx["computed"]
    factors = ctx["factors"]
    registry = ctx.get("registry", {})
    dynamic = False

    if panel == "kline_daily_raw":
        # 源站原样层: 列名/单位都是数据源给的, 不做任何重命名或换算
        layer = "L0-raw"
        source = "Tushare pro.daily 原样列 (ts_code/trade_date/vol手/amount千元)"
        consumers = ["kline_daily(派生契约层)", "审计"]
    elif field in factors:
        layer = "L4-factor"
        source = f"custom_factors/{field}.json: {factors[field]['formula'][:110]}"
        consumers = ["factor_values", "scoring"]
    elif field in registry:
        # 内置因子: 名字常由 f-string 生成(如 ema{period}_bias), 静态 grep 查不到
        layer = "L3-registry"
        source = f"registry 内置因子: {registry[field].get('formula', '')[:110]}"
        consumers = ["scoring", "factor_values"]
        dynamic = True
    elif panel == "kline_daily" and field in {"open", "high", "low", "close"}:
        # 同名不同义: kline_daily 存源站原始价, enriched 才存前复权价
        layer = "L2-storage"
        source = "源站原始价直存(未复权)"
        consumers = ["compute_indicators(复权输入)"]
    elif field in raws:
        layer = "L0-raw"
        source = "源站原始值, 只读留档"
        consumers = ["量纲自证", "审计"]
    elif field in contract:
        layer = "L1-contract"
        src_raw = {"volume": "vol_hand×100", "amount": "amount_kcny×1000 或 amount_wan×10000",
                   "symbol": "源站代码字符串", "code": "symbol 前 6 位",
                   "turnover_rate": "volume×100/float_shares"}.get(field, "契约字段")
        source = src_raw
        consumers = ["kline_daily", "enriched", "factor_values", "scoring"]
    elif field in norm_flat:
        src, fn = norm_flat[field]
        layer = "L1-normalized"
        source = f"normalizer.{fn}: {src} → {field}"
        consumers = ["所有下游"]
    elif field in computed:
        layer = "L3-computed"
        desc = computed[field]
        source = f"pipeline.compute_indicators: {desc}"[:150]
        consumers = ["kline_daily_enriched", "factor_values"]
    else:
        layer = "L2-storage"
        source = "面板自有字段"
        consumers = []

    d = meta.get("null_pct", 0)
    nu = meta.get("nunique", -1)
    breaks = []
    if d >= 99.99:
        breaks.append("ALL_NULL")
    if nu == 1 and field not in partition_cols:
        breaks.append("CONSTANT")
    if nu == 0:
        breaks.append("EMPTY")

    return {
        "panel": panel,
        "field": field,
        "layer": layer,
        "dtype": meta.get("dtype"),
        "null_pct": d,
        "nunique": nu,
        "source": source,
        "consumers": consumers,
        "breaks": breaks,
        "dynamic": dynamic,
    }


def verify_chains() -> dict:
    """链路级自证: 单位链 / 复权链 / adj 语义 / 面板对齐。"""
    checks = []

    # 1) 单位链 (契约层内部一致 + 与源站层换算精确)
    try:
        d = pl.read_parquet(DATA / "kline_daily" / "date=2026-12-11" / "part.parquet")
        raw = pl.read_parquet(DATA / "kline_daily_raw" / "date=2026-12-11" / "part.parquet")
        r = d.filter((pl.col("volume") > 0) & (pl.col("close") > 0))
        ratio = float((r["amount"] / (r["volume"] * r["close"])).median())
        j = d.join(
            raw.select(pl.col("ts_code").alias("symbol"),
                       pl.col("vol").alias("_vol"), pl.col("amount").alias("_amt")),
            on="symbol", how="inner",
        ).filter((pl.col("_vol") > 0) & (pl.col("_amt") > 0) & (pl.col("volume") > 0))
        vh = float((j["volume"] / j["_vol"]).median()) if j.height else float("nan")
        ak = float((j["amount"] / j["_amt"]).median()) if j.height else float("nan")
        checks.append({
            "chain": "单位链 kline_daily(契约) ↔ kline_daily_raw(源站)",
            "detail": f"amount/(volume×close)={ratio:.6f} (应≈1); volume/vol={vh:.4f} (应=100); amount/amount千元={ak:.4f} (应=1000)",
            "pass": abs(ratio - 1) < 0.05 and abs(vh - 100) < 0.01 and abs(ak - 1000) < 0.01,
        })
    except Exception as e:  # noqa: BLE001
        checks.append({"chain": "单位链", "detail": f"扫描失败: {e}", "pass": False})

    # 2) 复权链
    try:
        rows = []
        for dt in ["2010-01-04", "2018-06-15", "2026-12-11"]:
            d = pl.read_parquet(DATA / "kline_daily_enriched" / f"date={dt}" / "part.parquet")
            r = d.filter((pl.col("raw_close") > 0) & (pl.col("close") > 0))
            rows.append((dt, float((r["close"] / r["raw_close"]).median()),
                         int(d.filter(pl.col("close") <= 0).height)))
        mono = all(rows[i][1] <= rows[i + 1][1] for i in range(len(rows) - 1))
        zero_ok = all(r[2] == 0 for r in rows)
        checks.append({
            "chain": "复权链 enriched",
            "detail": "; ".join(f"{d}: {m:.6f} (close<=0={z})" for d, m, z in rows),
            "pass": mono and zero_ok and abs(rows[-1][1] - 1.0) < 0.01,
        })
    except Exception as e:  # noqa: BLE001
        checks.append({"chain": "复权链", "detail": f"扫描失败: {e}", "pass": False})

    # 3) adj_factor 语义: cum_prod(ex_factor)/total 应等于 adj_factor/adj_last
    try:
        f = pl.read_parquet(DATA / "adj_factor" / "all.parquet")
        probe = f.filter(pl.col("symbol") == "000001.SZ").sort("trade_date")
        cp = probe["ex_factor"].cum_prod()
        got = float(cp[0] / cp[-1])
        want = float(probe["adj_factor"][0] / probe["adj_factor"][-1])
        checks.append({
            "chain": "adj_factor 语义",
            "detail": f"cumprod ratio 首日={got:.8f} vs adj_factor 比={want:.8f}",
            "pass": abs(got - want) < 1e-9,
        })
    except Exception as e:  # noqa: BLE001
        checks.append({"chain": "adj_factor 语义", "detail": f"扫描失败: {e}", "pass": False})

    # 4) yearly ↔ factor_values 对齐
    try:
        bad = []
        for y in range(2010, 2027):
            a = DATA / "yearly" / f"{y}.parquet"
            b = DATA / "factor_values" / f"{y}.parquet"
            if not (a.exists() and b.exists()):
                bad.append(y)
                continue
            ya = pl.read_parquet(a, columns=["symbol", "date"])
            fb = pl.read_parquet(b, columns=["symbol", "date"])
            if ya.height != fb.height or set(ya["symbol"].unique()) != set(fb["symbol"].unique()):
                bad.append(y)
        checks.append({
            "chain": "yearly↔factor_values 对齐",
            "detail": f"不对齐年份: {bad if bad else '无'}",
            "pass": not bad,
        })
    except Exception as e:  # noqa: BLE001
        checks.append({"chain": "面板对齐", "detail": f"扫描失败: {e}", "pass": False})

    return {"checks": checks, "all_pass": all(c["pass"] for c in checks)}


def extract_registry_factors() -> dict[str, dict]:
    """从 registry 枚举内置因子（权威口径）。

    很多因子名是 f-string 动态生成的（如 f"ema{period}_bias"），
    静态 grep 永远查不到 —— 只按字面量判定会把在用因子误判成孤儿。
    registry 必须在 load_into_registry() 之后才完整（否则只报 ~83 个）。
    """
    import sys

    sys.path.insert(0, str(REPO / "backend"))
    try:
        from app.factors.store import load_into_registry
        from app.factors.registry import all_factors

        load_into_registry(DATA)
        facs = all_factors()
        items = facs.items() if isinstance(facs, dict) else ((f.id, f) for f in facs)
        out: dict[str, dict] = {}
        for name, spec in items:
            out[name] = {
                "label": getattr(spec, "label", ""),
                "group": getattr(spec, "group", ""),
                "formula": (getattr(spec, "formula", "") or "")[:200],
                "kind": getattr(spec, "kind", ""),
            }
        return out
    except Exception:  # noqa: BLE001
        return {}


def scan_consumers(field_names: list[str]) -> dict[str, dict]:
    """扫描真实消费方: 每个字段在代码/策略配置里被引用多少次、在哪些文件。

    这是「逻辑链」的最后一环 —— 前面几层都是生产者, 这一层回答
    「谁在用」。只扫代码与策略配置, 不扫 data/ 下的 parquet。
    """
    roots = [
        REPO / "backend" / "app",
        REPO / "packages",
        REPO / "data" / "strategies",
        REPO / "data" / "user_data",
        REPO / "scripts",
    ]
    suffix_ok = {".py", ".json", ".yaml", ".yml"}
    files: list[Path] = []
    for r in roots:
        if not r.exists():
            continue
        for p in r.rglob("*"):
            if not p.is_file() or p.suffix not in suffix_ok:
                continue
            if "__pycache__" in str(p) or ".venv" in str(p):
                continue
            files.append(p)

    contents: dict[Path, str] = {}
    for p in files:
        try:
            contents[p] = p.read_text(encoding="utf-8", errors="replace")
        except Exception:
            continue

    out: dict[str, dict] = {}
    for f in field_names:
        # 用带边界的形式降低误命中: "close" 不应命中 "raw_close"
        pat = re.compile(rf"(?<![A-Za-z0-9_]){re.escape(f)}(?![A-Za-z0-9_])")
        hits = []
        total = 0
        for p, text in contents.items():
            n = len(pat.findall(text))
            if n:
                total += n
                hits.append((str(p.relative_to(REPO)), n))
        hits.sort(key=lambda x: -x[1])
        out[f] = {"total": total, "files": hits[:5]}
    return out


def verify_two_layer() -> dict:
    """三层契约自证: 源站列保留 + 契约列派生 + 下游只读契约列。"""
    checks = []

    # 1) 除权面板: trade_date(源站) 与 date(契约) 必须逐行相等
    try:
        d = pl.read_parquet(DATA / "adj_factor" / "all.parquet", columns=[
            "trade_date", "date", "adj_factor", "ex_factor"])
        same = (d["trade_date"] == d["date"]).all()
        has_both = {"trade_date", "date", "adj_factor", "ex_factor"}.issubset(set(d.columns))
        checks.append({
            "chain": "adj_factor 三层列并存",
            "detail": f"列={d.columns}; trade_date==date: {same}",
            "pass": bool(same) and has_both,
        })
    except Exception as e:  # noqa: BLE001
        checks.append({"chain": "adj_factor 三层列并存", "detail": f"失败: {e}", "pass": False})

    # 2) 日K两层: 源站层原样 + 契约层派生, 且换算精确
    try:
        raw = pl.read_parquet(DATA / "kline_daily_raw" / "date=2026-12-11" / "part.parquet")
        con = pl.read_parquet(DATA / "kline_daily" / "date=2026-12-11" / "part.parquet")
        raw_need = {"ts_code", "trade_date", "vol", "amount", "pre_close", "change", "pct_chg"}
        con_need = {"symbol", "date", "volume", "amount"}
        raw_ok = raw_need.issubset(set(raw.columns))
        con_ok = con_need.issubset(set(con.columns))
        j = con.join(
            raw.select(pl.col("ts_code").alias("symbol"),
                       pl.col("vol").alias("_vol"),
                       pl.col("amount").alias("_amt")),
            on="symbol", how="inner",
        ).filter((pl.col("_vol") > 0) & (pl.col("_amt") > 0) & (pl.col("volume") > 0))
        v = float((j["volume"] / j["_vol"]).median()) if j.height else float("nan")
        a = float((j["amount"] / j["_amt"]).median()) if j.height else float("nan")
        checks.append({
            "chain": "日K两层 (源站原样 → 契约派生)",
            "detail": f"源站列齐={raw_ok}; 契约列齐={con_ok}; volume/vol={v:.4f}; amount/amount千元={a:.4f}",
            "pass": raw_ok and con_ok and abs(v - 100) < 0.01 and abs(a - 1000) < 0.01,
        })
    except Exception as e:  # noqa: BLE001
        checks.append({"chain": "日K两层 (源站原样 → 契约派生)", "detail": f"失败: {e}", "pass": False})

    # 3) 下游消费者只读契约列: 只查真正的列消费写法
    consumer_files = {
        "pipeline._apply_adj_factor": REPO / "backend/app/indicators/pipeline.py",
        "minute_adjust._load_factor_frames": REPO / "backend/app/services/minute_adjust.py",
        "price_basis": REPO / "backend/app/backtest/price_basis.py",
    }
    # 这些才是"把 trade_date 当主键用"; 文档/注释/兼容判断 (in factors.columns) 不算
    consumer_patterns = (
        'pl.col("trade_date")',
        'right_on="trade_date"',
        'left_on="trade_date"',
        'on=["symbol", "trade_date"]',
        '["symbol", "trade_date"]',
        'select("symbol", "trade_date"',
        '.drop("trade_date"',
        'events["trade_date"]',
    )
    offenders = []
    for name, path in consumer_files.items():
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except Exception:
            continue
        for i, line in enumerate(text.splitlines(), 1):
            s = line.strip()
            if s.startswith(("#", '"', "'", "*", ">")) or "in factors.columns" in s:
                continue
            if any(p in line for p in consumer_patterns):
                offenders.append(f"{name}:{i}")
    checks.append({
        "chain": "下游消费者只用契约列",
        "detail": f"违规位置: {offenders if offenders else '无'}",
        "pass": not offenders,
    })

    return {"checks": checks, "all_pass": all(c["pass"] for c in checks)}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    ctx = {
        "providers": extract_provider_maps(),
        "normalizer": extract_normalizer_map(),
        "contract": extract_contract(),
        "computed": extract_pipeline_computed(),
        "factors": extract_custom_factors(),
        "registry": extract_registry_factors(),
    }
    panels = scan_panels()
    chains = verify_chains()
    two_layer = verify_two_layer()

    records = []
    for panel, info in panels.items():
        if "error" in info:
            continue
        for field, meta in info["columns"].items():
            records.append(classify_field(panel, field, meta, ctx))

    # 真实消费方扫描: 只对静态可查的列做
    # (505 个因子名 + registry 动态名都是动态引用, grep 会误报为孤儿)
    base_fields = sorted({
        r["field"] for r in records
        if r["layer"] != "L4-factor" and not r.get("dynamic")
    })
    consumers = scan_consumers(base_fields)
    for r in records:
        if r["layer"] == "L4-factor" or r.get("dynamic"):
            continue
        c = consumers.get(r["field"], {})
        r["consumer_refs"] = c.get("total", 0)
        r["consumer_files"] = [f for f, _ in c.get("files", [])]

    # 断点汇总
    all_null = [r for r in records if "ALL_NULL" in r["breaks"]]
    constant = [r for r in records if "CONSTANT" in r["breaks"]]

    payload = {
        "generated": "2026-12-13",
        "layers": ctx,
        "chains": chains,
        "two_layer": two_layer,
        "panels": {k: {"files_sampled": v.get("files_sampled"),
                       "rows_sampled": v.get("rows_sampled"),
                       "n_fields": len(v.get("columns", {}))} for k, v in panels.items()},
        "records": records,
        "summary": {
            "n_records": len(records),
            "n_all_null": len(all_null),
            "n_constant": len(constant),
            "chains_all_pass": chains["all_pass"],
            "two_layer_all_pass": two_layer["all_pass"],
        },
    }
    (OUT / "field_lineage.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print(f"面板 {len(panels)} 个, 字段记录 {len(records)} 条")
    print(f"全空 {len(all_null)} 条, 常量 {len(constant)} 条")
    print()
    print("链路自证:")
    for c in chains["checks"]:
        print(f"  [{'PASS' if c['pass'] else 'FAIL'}] {c['chain']}: {c['detail']}")
    print()
    print("三层契约自证:")
    for c in two_layer["checks"]:
        print(f"  [{'PASS' if c['pass'] else 'FAIL'}] {c['chain']}: {c['detail']}")
    print()
    print("按层统计:")
    from collections import Counter
    for layer, n in sorted(Counter(r["layer"] for r in records).items()):
        print(f"  {layer:<16} {n:>5}")
    print()
    print("全空字段 (前 30):")
    for r in all_null[:30]:
        print(f"  {r['panel']:<24} {r['field']:<26} {r['layer']}")
    print()
    print("常量字段 (前 20):")
    for r in constant[:20]:
        print(f"  {r['panel']:<24} {r['field']:<26} {r['layer']}")
    print()
    print("normalizer 映射:", ctx["normalizer"])
    print("contract factors:", ctx["contract"].get("factors"))


if __name__ == "__main__":
    main()
