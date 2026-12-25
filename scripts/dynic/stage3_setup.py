#!/usr/bin/env python3
"""Stage 3 — 把 score/rank 装配成 TSP 原生资产。

产出三样（全部由 TSP 引擎消费）:
  1. ext 表: data/ext_data/{cfg}/timeseries/date=*/part.parquet  (symbol/score/rank/code)
  2. 自定义信号: 每个 M 一对 entry(rank<=M) / exit(rank>M)
  3. 自定义策略: data/strategies/custom/custom_{cfg}_rank_m{M}.py

守卫（历史事故固化）:
  - ext 必须覆盖**全池**股票：rank 为 null 会让 `rank > M` 恒为 False → 退出永不触发
  - entry 信号不可省：ext 无数据时引擎会按宇宙顺序回退选股（曾买入 000001/000002...）

用法:
    python -m dynic.stage3_setup --w 60 --k 15 --l 250 --m 20,30,40 [--force]
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

import polars as pl

from .stage2_score import score_path

PROJ = Path(__file__).resolve().parents[2]


def cfg_name(w: int, k: int, l: int, offset: int, smooth: int, regime_ma: int = 0,
             regime_min_off: int = 1, dir_mode: str = "trailing",
             dir_window: int = 500, ic_regime: str = "all",
             bear_ma: int = 120, veto_q: float = 0.0,
             fin_tilt: float = 0.0, rebal: int = 20) -> str:
    tag = f"_s{smooth}" if smooth > 1 else ""
    rtag = f"_r{regime_ma}" if regime_ma > 0 else ""
    if regime_ma > 0 and regime_min_off > 1:
        rtag += f"m{regime_min_off}"
    dtag = "" if dir_mode == "trailing" else f"_d{dir_mode}"
    if dir_mode == "long":
        dtag += f"{dir_window}"
    btag = f"_rb{bear_ma}" if ic_regime == "bear" else ""
    vtag = f"_vf{int(round(veto_q * 100))}" if veto_q > 0 else ""
    ttag = f"_ft{int(round(fin_tilt * 100))}" if fin_tilt > 0 else ""
    retag = f"_re{rebal}" if rebal != 20 else ""
    return f"w{w}_K{k}L{l}_o{offset}{tag}{rtag}{dtag}{btag}{vtag}{ttag}{retag}"


def log(m: str) -> None:
    print(m, flush=True)


STRATEGY_TMPL = '''"""滚动IC动态选因子 + 排名进出 (TSP 原生, {cfg}, M={M})

执行合同:
  - T 日收盘打分 -> T+1 开盘买入（entry_fill=open_t+1）
  - 入场: rank <= {M}（与退出同口径）
  - 退出: rank > {M}（T+1 开盘卖）
  - MAX_HOLD_DAYS = {MH}: 仅作停牌/流动性枯竭的硬性兜底
  - 仓位: position_sizing=policy / position_policy=up_rank_weight

数据来源: ext 表 {cfg} 的 score / rank 两列（离线生成，仅输入数据）
"""
import polars as pl

_DYN = "ext_{cfg}_score"

# 声明必需字段：不声明会让引擎判定为"动态依赖"并回退到全量特征计算
# （617 列 → worker RSS 超 24GiB 被终止，表现为 HTTP 500）。
# 本策略只用 OHLCV + 注入的 ext score 列。
REQUIRED_FEATURES = ["open", "high", "low", "close", "volume", "amount"]

SCORING = {{_DYN: 1.0}}

META = {{
    "id": "custom_{cfg}_rank_m{M}",
    "name": "排名进出动态选因子({cfg} M={M})",
    "description": "rank<={M} 买入, rank>{M} 卖出, 排名加权仓位",
    "tags": ["因子打分", "动态选因子", "排名退出"],
    "asset_types": ["stock"],
    "timeframes": ["1d"],
    "scoring": SCORING,
    "basic_filter": {{
        "price_min": 3,
        "price_max": 300,
        "market_cap_min": None,
        "float_cap_min": None,
        "float_cap_max": None,
        "amount_min": 0.5e8,
        "amount_max": None,
        "turnover_min": None,
        "turnover_max": None,
        "exclude_st": True,
        "exclude_new_days": 30,
        "boards": ["沪主板", "深主板", "创业板", "科创板", "北交所"],
    }},
    "params": [],
}}

ENTRY_SIGNALS = ["{eid}"]
EXIT_SIGNALS = ["{sid}"]

MAX_HOLD_DAYS = {MH}
STOP_LOSS = None
TAKE_PROFIT = None
TRAILING_STOP = None

RULES = """
1. 候选层: 全部满足基础过滤的 (symbol, date)。
2. 打分: ext_{cfg}_score。
3. 入场: rank <= {M} 时按 score 从高到低买满 max_positions。
4. 持有: rank <= {M} 就一直持有。
5. 退出: rank > {M} 时卖出（T 日信号 -> T+1 开盘卖）。
6. 兜底: MAX_HOLD_DAYS={MH}，仅用于停牌/流动性枯竭，不参与正常换手。
"""


def filter_history(df: pl.DataFrame, params: dict) -> pl.DataFrame:
    if df.is_empty() or "date" not in df.columns:
        return df
    keep = [c for c in ("symbol", "date", "open", "high", "low", "close", "volume", "amount")
            if c in df.columns]
    return df.select(keep)
'''


def run(w: int, k: int, l: int, offset: int, smooth: int, ms: list[int],
        max_hold: int = 60, force: bool = False, regime_ma: int = 0,
        regime_min_off: int = 1, dir_mode: str = "trailing",
        dir_window: int = 500, ic_regime: str = "all",
        bear_ma: int = 120, veto_q: float = 0.0, fin_tilt: float = 0.0,
        rebal: int = 20) -> int:
    cfg = cfg_name(w, k, l, offset, smooth, regime_ma, regime_min_off,
                   dir_mode, dir_window, ic_regime, bear_ma, veto_q, fin_tilt, rebal)
    src = score_path(w, k, l, offset, smooth, regime_ma, regime_min_off,
                     dir_mode, dir_window, ic_regime, bear_ma, veto_q, fin_tilt, rebal)
    if not src.exists():
        log(f"[stage3] 缺少 score: {src.name}，请先跑 stage2")
        return 2

    # ── 1. ext 表 ──────────────────────────────────────────
    df = pl.read_parquet(src).with_columns(pl.col("date").cast(pl.Utf8))
    miss = {"symbol", "date", "score", "rank"} - set(df.columns)
    if miss:
        log(f"[stage3] {src.name} 缺列 {sorted(miss)}：这不是本流水线的产物"
            f"（旧脚本不输出 rank）。请先跑 stage2 --w {w} --k {k} --l {l} 重建")
        return 2
    if "code" not in df.columns:
        df = df.with_columns(pl.col("symbol").str.split(".").list.get(0).alias("code"))
    cols = [
        pl.col("symbol").cast(pl.Utf8),
        pl.col("score").cast(pl.Float64),
        pl.col("rank").cast(pl.Float64),
        pl.col("code").cast(pl.Utf8),
        pl.col("date")]
    has_gate = "gate" in df.columns
    if has_gate:
        cols.insert(3, pl.col("gate").cast(pl.Float64))
    df = df.select(cols)

    ts = PROJ / f"data/ext_data/{cfg}/timeseries"
    if ts.exists():
        shutil.rmtree(ts)      # 必须清旧分区，否则 _frame_cache 按签名返回旧数据
    ts.mkdir(parents=True, exist_ok=True)
    n = 0
    for (d,), sub in df.partition_by("date", as_dict=True).items():
        pdir = ts / f"date={d}"
        pdir.mkdir(parents=True, exist_ok=True)
        sub.drop("date").write_parquet(pdir / "part.parquet")
        n += 1
    log(f"[stage3] ext {cfg}: {n} 个日分区 / {df.height:,} 行")

    now = datetime.now().isoformat()
    json.dump({
        "id": cfg,
        "label": f"{cfg} score+rank",
        "mode": "timeseries",
        "fields": [
            {"name": "score", "dtype": "float", "label": f"{cfg}_score"},
            {"name": "rank", "dtype": "float", "label": f"{cfg}_rank"},
            *([{"name": "gate", "dtype": "float", "label": f"{cfg}_gate",
                "description": "1=市场 regime 开启可建仓, 0=关闭只禁新建仓"}]
              if has_gate else []),
        ],
        "description": f"W={w} K={k} L={l} offset={offset} smooth={smooth} 的滚动IC合成分与当日排名",
        "symbol_map": {}, "code_map": {}, "market_level": False,
        "created_at": now, "updated_at": now,
    }, open(PROJ / f"data/ext_data/{cfg}/config.json", "w", encoding="utf-8"),
        ensure_ascii=False, indent=2)

    # ── 2. 信号 + 3. 策略 ──────────────────────────────────
    sig_dir = PROJ / "data/user_data/custom_signals"
    strat_dir = PROJ / "data/strategies/custom"
    sig_dir.mkdir(parents=True, exist_ok=True)
    strat_dir.mkdir(parents=True, exist_ok=True)
    lc = cfg.lower()

    for M in ms:
        eid = f"{lc}_rank_entry_m{M}"
        sid = f"{lc}_rank_exit_m{M}"
        for jid, kind, op, label in ((eid, "entry", "<=", f"排名进入 top{M}"),
                                     (sid, "exit", ">", f"跌出 top{M}")):
            conds = [{"left": f"ext_{cfg}_rank", "op": op,
                      "right": str(M), "leftDays": 0, "rightDays": 0}]
            # 入场额外 AND gate>=1：闸门关闭日只禁止新建仓，不影响已有持仓退出。
            if kind == "entry" and has_gate:
                conds.append({"left": f"ext_{cfg}_gate", "op": ">=", "right": "1",
                              "leftDays": 0, "rightDays": 0})
            json.dump({
                "id": jid, "name": f"{cfg} {label}", "kind": kind,
                "timeframe": "daily", "enabled": True,
                "conditions": conds,
                "column": f"signal_{jid}",
            }, open(sig_dir / f"{jid}.json", "w", encoding="utf-8"),
                ensure_ascii=False, indent=2)
        (strat_dir / f"custom_{cfg}_rank_m{M}.py").write_text(
            STRATEGY_TMPL.format(cfg=cfg, M=M, MH=max_hold, eid=eid, sid=sid),
            encoding="utf-8")
        log(f"  M={M}: entry={eid} exit={sid}")

    log(f"[stage3] 装配完成: {cfg}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Stage3: ext + 信号 + 策略")
    ap.add_argument("--w", type=int, required=True, choices=[20, 60, 120, 250])
    ap.add_argument("--k", type=int, required=True)
    ap.add_argument("--l", type=int, required=True)
    ap.add_argument("--offset", type=int, default=0)
    ap.add_argument("--smooth", type=int, default=1)
    ap.add_argument("--m", default="20,30,40")
    ap.add_argument("--max-hold", type=int, default=60)
    ap.add_argument("--regime-ma", type=int, default=0)
    ap.add_argument("--regime-min-off", type=int, default=1)
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    ms = [int(x) for x in a.m.split(",")]
    return run(a.w, a.k, a.l, a.offset, a.smooth, ms, a.max_hold, a.force,
               a.regime_ma, a.regime_min_off)


if __name__ == "__main__":
    sys.exit(main())
