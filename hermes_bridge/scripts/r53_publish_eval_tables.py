#!/usr/bin/env python3
"""把本项目已落盘的评估产物发布成 TSP ext_data 快照表，供前端只读查询。

## 为什么需要它

验收项要求「分组收益 / 回测指标 / 策略候选」在 TSP 前端可查，但实测发现三个缺口
各有不同成因：

  1. **分组收益**：`out/factor_eval_v1.parquet` 已有 `g1_ann/g3_ann/g5_ann/
     group_monotonic`，但 TSP 没有任何后端端点能读它（`/api/factors/trial` 只返回
     IC 序列）。页面又不允许发起计算（回测/因子评估都是计算型操作）。
  2. **回测指标**：宿主 API 里**根本没有** `backtestRuns` / `backtestHistory`
     这两个方法（我此前的 bundle 调了它们，所以永远取不到数据 —— 那是调用错误，
     不是宿主缺端点）。宿主真实提供的是 `backtestCandidates()`，其 store 当前为空。
     而 `data/backtest_runs/*.json` 有 149 条真实记录，却没有任何端点能列出。
  3. **策略候选**：宿主 `screenerCachedSummary()` 是空缓存。

结论：三条都不是「宿主不给」，而是「数据没有以宿主可读的形式存在」。
TSP 的扩展契约里正好有只读数据通道 —— `ext_data` 快照表 + `ctx.api.extDataRows()`。
因此本脚本只做一件事：把已有产物**发布成快照表**（不改 TSP 核心、不写 TSP 业务表），
前端用 `ctx.api.extDataRows(id)` 只读。这符合「适配层放本项目目录内，通过 Open API 接入」。

## 发布的表（全部 `hb_` 前缀，不与既有表冲突）

| 表 id | 行语义 | 来源 |
|---|---|---|
| `hb_factor_eval` | 一行 = 一个因子 × 一个评估窗口 | `out/factor_eval_v1.parquet` |
| `hb_backtest_runs` | 一行 = 一次策略回测 | `data/backtest_runs/*.json` |
| `hb_candidates` | 一行 = 一个候选策略 | `out/r52_search_log.json` |

## 口径

- **只读发布**：脚本只 POST `/api/ext-data`（建表）+ POST `/{id}/upload`（传 parquet）。
  不删除、不覆盖任何既有表；重复运行时先 GET 检查表是否已存在，存在则只重传数据。
- **不写业务表**：不碰 `data/ext_data/dyn_ic_score`（生产打分列）等既有表。
- **数字全部来自已有产物**，脚本不做任何计算，避免引入第二套口径。

用法：
    ../backend/.venv/bin/python scripts/r53_publish_eval_tables.py [--dry-run]
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
import uuid
from pathlib import Path

import polars as pl

HERE = Path(__file__).resolve().parents[1]
REPO = HERE.parent
BASE = "http://127.0.0.1:3018"
OUT = HERE / "out"

# 表定义：(id, label, description, [(name, dtype, label)])
TABLES = {
    "hb_factor_eval": {
        "label": "因子评估（含分组收益）",
        "description": (
            "hermes_bridge 因子评估产物：一行 = 一个因子 × 一个评估窗口。"
            "含 Rank IC / IC_IR / 覆盖度 / 换手代理 / 分组年化收益(g1/g3/g5) / 组间单调性。"
            "口径见 hermes_bridge/out/factor_eval_v1 的 eval_version 字段。只读。"
        ),
        "fields": [
            ("symbol", "string", "行标识 = 因子@窗口（占 symbol 位；快照表按 symbol 去重，必须唯一）"),
            ("factor", "string", "因子 ID"),
            ("kind", "string", "因子类别"),
            ("window", "string", "评估窗口"),
            ("ic_mean", "float", "IC 均值"),
            ("rank_ic_mean", "float", "Rank IC 均值"),
            ("ic_ir", "float", "IC 信息比"),
            ("rank_ic_ir", "float", "Rank IC 信息比"),
            ("ic_pos", "float", "IC 正值占比"),
            ("cover_rate", "float", "覆盖率"),
            ("n_dates", "int", "有效截面数"),
            ("turnover_proxy", "float", "换手代理"),
            ("g1_ann", "float", "第 1 组年化收益"),
            ("g3_ann", "float", "第 3 组年化收益"),
            ("g5_ann", "float", "第 5 组年化收益"),
            ("group_monotonic", "float", "组间单调性相关系数"),
            ("ls_mean", "float", "多空均值"),
            ("ls_t", "float", "多空 t 值"),
            ("eval_version", "string", "评估口径版本"),
            ("status", "string", "评估状态"),
        ],
    },
    "hb_backtest_runs": {
        "label": "策略回测记录",
        "description": (
            "TSP 已落盘回测记录的只读快照（一行 = 一次回测）。"
            "宿主 API 未提供列出 backtest_runs 的端点，故由本适配层发布。"
            "数字原样取自 data/backtest_runs/*.json 的 result_summary。只读。"
        ),
        "fields": [
            ("symbol", "string", "run_id（占 symbol 位）"),
            ("strategy", "string", "策略"),
            ("start", "string", "开始日期"),
            ("end", "string", "结束日期"),
            ("annual_return", "float", "年化收益"),
            ("max_drawdown", "float", "最大回撤"),
            ("sharpe", "float", "Sharpe"),
            ("n_trades", "int", "成交笔数"),
            ("total_return", "float", "累计收益"),
            ("win_rate", "float", "胜率"),
            ("created_at", "string", "记录时间"),
        ],
    },
    "hb_candidates": {
        "label": "策略候选（含多重比较）",
        "description": (
            "R52 搜索日志的候选策略快照（一行 = 一个候选）。"
            "含 OOS Calmar/Sharpe/MDD、样本外区间与两种基线口径的 p 值。"
            "注意：这是研究产物，不代表已部署。只读。"
        ),
        "fields": [
            ("symbol", "string", "候选 id（占 symbol 位）"),
            ("round", "string", "来源轮次"),
            ("name", "string", "候选名称"),
            ("oos_start", "string", "样本外开始"),
            ("oos_end", "string", "样本外结束"),
            ("oos_cagr", "float", "样本外年化"),
            ("oos_calmar", "float", "样本外 Calmar"),
            ("oos_sharpe", "float", "样本外 Sharpe"),
            ("oos_mdd", "float", "样本外最大回撤"),
            ("oos_calmar_min", "float", "最差相位 Calmar"),
            ("p_vs_base", "float", "对基线 p 值"),
            ("p_vs_c20", "float", "对 C20 p 值"),
            ("p_value", "float", "主判据 p 值"),
            ("p_field", "string", "主判据 p 值字段名"),
        ],
    },
}


def _get(path: str):
    with urllib.request.urlopen(f"{BASE}{path}", timeout=20) as r:
        return json.loads(r.read().decode() or "null")


def _post_json(path: str, body: dict):
    data = json.dumps(body).encode()
    req = urllib.request.Request(f"{BASE}{path}", data=data, method="POST",
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode() or "null")


def _post_parquet(path: str, parquet: Path):
    """multipart/form-data 上传 parquet（不引入第三方依赖，手写边界）。"""
    boundary = "----hb" + uuid.uuid4().hex
    payload = parquet.read_bytes()
    head = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="{parquet.name}"\r\n'
        "Content-Type: application/octet-stream\r\n\r\n"
    ).encode()
    tail = f"\r\n--{boundary}--\r\n".encode()
    body = head + payload + tail
    req = urllib.request.Request(
        f"{BASE}{path}", data=body, method="POST",
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read().decode() or "null")


# ── 三个数据帧（全部来自已有产物，不重算）──────────────────────
def frame_factor_eval() -> pl.DataFrame:
    p = OUT / "factor_eval_v1.parquet"
    if not p.is_file():
        raise SystemExit(f"缺 {p}")
    df = pl.read_parquet(p)
    cols = [c for c, _, _ in TABLES["hb_factor_eval"]["fields"]]
    # 行标识必须是 (factor, window) 的复合键：快照表写盘时按 key=["symbol"] 去重
    # （services/ext_data.py `unique(subset=key, keep="last")`），只用 factor 会把
    # 三个窗口收敛成一行（实测 2286 → 762，只剩 holdout_2026）。
    df = df.with_columns(
        pl.concat_str([pl.col("factor"), pl.col("window")], separator="@").alias("symbol"),
        pl.col("factor"),
    )
    for c in cols:
        if c not in df.columns:
            df = df.with_columns(pl.lit(None).alias(c))
    return df.select([pl.col(c) for c in cols])


def frame_backtest_runs() -> pl.DataFrame:
    rows = []
    for f in sorted((REPO / "data/backtest_runs").glob("*.json")):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001 - 坏文件跳过但不静默
            print(f"  跳过无法解析的记录 {f.name}", file=sys.stderr)
            continue
        cfg = d.get("config") or {}
        s = d.get("result_summary") or {}
        # strategy 是对象（含 scoring/params/sha256），直接 str() 会把整份配置塞进单元格，
        # 单行可达数 KB。只取标识字段。
        st = d.get("strategy")
        if isinstance(st, dict):
            st_name = str(st.get("id") or st.get("name") or "—")
        else:
            st_name = str(st or cfg.get("strategy_id") or "—")
        rows.append({
            "symbol": d.get("run_id") or f.stem,
            "strategy": st_name[:64],
            "start": str(cfg.get("start") or ""),
            "end": str(cfg.get("end") or ""),
            "annual_return": s.get("annual_return"),
            "max_drawdown": s.get("max_drawdown"),
            "sharpe": s.get("sharpe"),
            "n_trades": s.get("n_trades"),
            "total_return": s.get("total_return"),
            "win_rate": s.get("win_rate"),
            "created_at": str(d.get("created_at") or ""),
        })
    return pl.DataFrame(rows) if rows else pl.DataFrame(schema={
        "symbol": pl.Utf8, "strategy": pl.Utf8, "start": pl.Utf8, "end": pl.Utf8,
        "annual_return": pl.Float64, "max_drawdown": pl.Float64, "sharpe": pl.Float64,
        "n_trades": pl.Int64, "total_return": pl.Float64, "win_rate": pl.Float64,
        "created_at": pl.Utf8})


def frame_candidates() -> pl.DataFrame:
    p = OUT / "r52_search_log.json"
    if not p.is_file():
        raise SystemExit(f"缺 {p}")
    d = json.loads(p.read_text(encoding="utf-8"))
    # OOS 区间是**按轮次**记录的（rounds[].protocol.oos），候选本身没有该字段
    win = {}
    for r in d.get("rounds") or []:
        oos = ((r.get("protocol") or {}).get("oos") or [None, None])
        win[r.get("round")] = (str(oos[0] or ""), str(oos[1] or ""))
    rows = []
    for c in d.get("candidates") or []:
        o0, o1 = win.get(c.get("round"), ("", ""))
        rows.append({
            "symbol": str(c.get("name") or "—"),
            "round": str(c.get("round") or ""),
            "name": str(c.get("name") or ""),
            "oos_start": o0,
            "oos_end": o1,
            "oos_cagr": c.get("oos_cagr"),
            "oos_calmar": c.get("oos_calmar"),
            "oos_sharpe": c.get("oos_sharpe"),
            "oos_mdd": c.get("oos_mdd"),
            "oos_calmar_min": c.get("oos_calmar_min"),
            "p_vs_base": c.get("p_value_vs_base"),
            "p_vs_c20": c.get("p_value_vs_c20"),
            "p_value": c.get("p_value"),
            "p_field": str(c.get("p_field") or ""),
        })
    return pl.DataFrame(rows) if rows else pl.DataFrame(schema={
        "symbol": pl.Utf8, "round": pl.Utf8, "name": pl.Utf8,
        "oos_start": pl.Utf8, "oos_end": pl.Utf8, "oos_cagr": pl.Float64,
        "oos_calmar": pl.Float64, "oos_sharpe": pl.Float64, "oos_mdd": pl.Float64,
        "oos_calmar_min": pl.Float64, "p_vs_base": pl.Float64, "p_vs_c20": pl.Float64,
        "p_value": pl.Float64, "p_field": pl.Utf8})


def _fv_spec() -> tuple[str, dict]:
    """hb_factor_values 的表规格 —— 字段由 parquet schema **程序化生成**，不手写。

    为什么程序化：546 列手写必然漏列/写错 dtype，而漏列会被上传环节静默裁掉
    （后端只保留配置里声明过的列）。用 schema 生成可保证「表里有的列都能查」。
    """
    p = REPO / "data/factor_values/2026.parquet"
    sch = pl.scan_parquet(p).collect_schema()
    fields = []
    for name, dtype in sch.items():
        if name in ("date", "quote_ts"):
            continue  # date 由 ext_data 快照日期承载；quote_ts 是时间戳，非因子
        t = "string" if dtype in (pl.Utf8, pl.Categorical) else (
            "int" if dtype in (pl.Int8, pl.Int16, pl.Int32, pl.Int64) else "float")
        fields.append((name, t, f"因子值：{name}（原样取自 factor_values 面板，未重算）"))
    # 显式标注数据截止日：/rows 响应里的 date 是**快照写入时间**，
    # 不是数据日期。不区分会被误读成「因子值更新到写入那一刻」。
    fields.append(("data_date", "string",
                   "数据截止日（factor_values 面板的实际交易日；不等于快照写入时间）"))
    return "hb_factor_values", {
        "label": "因子值（最新交易日快照）",
        "description": (
            "TSP factor_values 面板最新交易日的只读快照（一行 = 一只股票，列 = 全部因子）。"
            "宿主未提供按「股票×日期」读原始因子值的端点，故由本适配层发布。"
            "数值原样取自 data/factor_values/*.parquet，未做任何重算或单位换算。只读。"
        ),
        "fields": fields,
    }


def frame_factor_values() -> pl.DataFrame:
    p = REPO / "data/factor_values/2026.parquet"
    if not p.is_file():
        raise SystemExit(f"缺 {p}")
    lf = pl.scan_parquet(p)
    latest = lf.select(pl.col("date").max()).collect().item()
    df = lf.filter(pl.col("date") == latest).collect()
    cols = [c for c, _, _ in TABLES["hb_factor_values"]["fields"]]
    for c in cols:
        if c not in df.columns:
            df = df.with_columns(pl.lit(None).alias(c))
    out = df.select([pl.col(c) for c in cols if c != "data_date"])
    out = out.with_columns(pl.lit(str(latest)).alias("data_date"))
    out = out.select([pl.col(c) for c in cols])
    print(f"  因子值快照日期={latest} 股票数={out.height} 列数={out.width}")
    return out


_FV_ID, _FV_SPEC = _fv_spec()
TABLES[_FV_ID] = _FV_SPEC


BUILDERS = {
    "hb_factor_eval": frame_factor_eval,
    "hb_backtest_runs": frame_backtest_runs,
    "hb_candidates": frame_candidates,
    "hb_factor_values": frame_factor_values,
}


def _put_json(path: str, body: dict):
    data = json.dumps(body).encode()
    req = urllib.request.Request(f"{BASE}{path}", data=data, method="PUT",
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode() or "null")


def _delete_json(path: str):
    req = urllib.request.Request(f"{BASE}{path}", method="DELETE")
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode() or "null")


def ensure_table(tid: str, dry: bool, reset: bool = False) -> bool:
    """确保表存在且字段齐备（存在则按需 PUT 补齐字段，不删表不覆盖配置的其他项）。

    为什么需要补字段：上传时后端只保留**配置里已声明**的列
    （ext_data._upload_data：只保留配置中定义的列，忽略文件中多余字段）。
    因此脚本加了新字段却不同步配置，新列会被静默裁掉 —— 这类静默丢失必须显式检查。
    """
    spec = TABLES[tid]
    want = [{"name": n, "dtype": t, "label": lb} for n, t, lb in spec["fields"]]
    items = (_get("/api/ext-data") or {}).get("items", [])
    cur = next((x for x in items if x.get("id") == tid), None)

    if reset and cur is not None:
        # 快照上传是「merge + 按 symbol 去重」，改了行标识后会残留旧键的行
        # （实测 762 + 2286 → 3048）。行标识变更只能整表重建。
        # 安全性：源证据在 out/*.parquet 与 data/backtest_runs/*.json，可随时重建。
        if dry:
            print(f"  {tid}: [dry-run] 将整表重建（DELETE + 重新发布）")
            return True
        _delete_json(f"/api/ext-data/{tid}")
        print(f"  {tid}: 已整表重建（DELETE，旧行已清）")
        cur = None
    if cur is None:
        body = {"id": tid, "label": spec["label"], "mode": "snapshot",
                "fields": want, "description": spec["description"]}
        if dry:
            print(f"  {tid}: [dry-run] 将创建（{len(want)} 字段）")
            return True
        _post_json("/api/ext-data", body)
        print(f"  {tid}: 已创建（{len(want)} 字段）")
        return True

    have = [f.get("name") for f in (cur.get("fields") or [])]
    missing = [w["name"] for w in want if w["name"] not in have]
    if not missing:
        print(f"  {tid}: 已存在且字段齐备（{len(have)} 列），跳过建表/改配置")
        return True
    if dry:
        print(f"  {tid}: [dry-run] 将补齐字段 {missing}")
        return True
    _put_json(f"/api/ext-data/{tid}", {"fields": want, "description": spec["description"]})
    print(f"  {tid}: 配置已补齐字段 {missing}（共 {len(want)} 列）")
    return True


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--reset", action="store_true",
                    help="整表重建（DELETE + 重新发布）。仅在行标识/字段语义变更时需要")
    a = ap.parse_args()

    ok = True
    for tid, build in BUILDERS.items():
        print(f"== {tid}")
        try:
            ensure_table(tid, a.dry_run, reset=a.reset)
            df = build()
            print(f"  行数={df.height} 列数={df.width}")
            if a.dry_run:
                continue
            tmp = OUT / f"_publish_{tid}.parquet"
            df.write_parquet(tmp)
            _post_parquet(f"/api/ext-data/{tid}/upload", tmp)
            tmp.unlink(missing_ok=True)
            # 回读校验：行数必须与源帧一致（不是「>0」）。
            # 事故：快照表按 symbol 去重，2286 行被静默裁成 762，而当时只判了 rows>0。
            got = _get(f"/api/ext-data/{tid}/rows?limit=2") or {}
            total = got.get("total")
            print(f"  回读 total={total}（源帧 {df.height}）")
            if total != df.height:
                raise RuntimeError(
                    f"{tid} 行数不符：落盘 {total} ≠ 源 {df.height}"
                    "（快照按 symbol 去重 → 行标识必须唯一）")
            ok = ok and total == df.height
        except Exception as exc:  # noqa: BLE001 - 失败必须可见
            print(f"  FAIL {type(exc).__name__}: {exc}", file=sys.stderr)
            ok = False
    print("OK" if ok else "FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
