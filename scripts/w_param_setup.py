#!/usr/bin/env python3
"""为一个 (W,K,L,OFFSET) 配置装配全部 TSP 原生产物。

产出（全部是 TSP 自己的机制，不做任何引擎外计算）:
  1. ext 表 data/ext_data/{cfg}/timeseries/date=*/part.parquet  列 symbol/score/rank/code
  2. 退出信号 data/user_data/custom_signals/{cfg}_rank_exit_m{M}.json  (rank > M)
  3. 策略   data/strategies/custom/custom_{cfg}_rank_m{M}.py
      - EXIT_SIGNALS = [退出信号]  → 跌出 top-M 即卖出
      - MAX_HOLD_DAYS = None       → 完全靠信号退出，无到期换手
      - SCORING = {ext_{cfg}_score: 1.0}
仓位由 TSP position_policy=up_rank_weight 在回测请求里指定（排名加权）。

用法: python w_param_setup.py <W> <K> <L> <OFFSET> [M列表,逗号分隔]
"""
from __future__ import annotations

import json
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path

import polars as pl

BASE = Path("/media/felix/f/quant/tsp/tick-stock-panel")
RES = BASE / "data" / "research" / "window_panels_20261215"


def log(m: str) -> None:
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {m}", flush=True)


def main() -> int:
    if len(sys.argv) < 5:
        print(__doc__)
        return 2
    W, K, L, OFF = (int(x) for x in sys.argv[1:5])
    ms = [int(x) for x in (sys.argv[5].split(",") if len(sys.argv) > 5 else ["20", "30", "40"])]

    cfg = f"w{W}_K{K}L{L}_o{OFF}"
    # score 平滑窗口（与 w_param_score_rank.py 的 SCORE_SMOOTH 一致）
    SM = int(os.environ.get("SCORE_SMOOTH", "1"))
    _tag = f"_s{SM}" if SM > 1 else ""
    cfg = cfg + _tag
    # 硬性兜底持有天数：排名退出为主，MH 只用来兜住长期不可交易/停牌的持仓
    MH = int(os.environ.get("MAX_HOLD", "60"))
    src = RES / f"score_w{W}_daily_K{K}_L{L}_o{OFF}{_tag}.parquet"
    if not src.exists():
        log(f"缺少 score 文件: {src}")
        return 2

    # ── 1. ext 表 ────────────────────────────────────────────
    df = pl.read_parquet(src).with_columns(pl.col("date").cast(pl.Utf8))
    if "code" not in df.columns:
        df = df.with_columns(pl.col("symbol").str.split(".").list.get(0).alias("code"))
    df = df.select([
        pl.col("symbol").cast(pl.Utf8),
        pl.col("score").cast(pl.Float64),
        pl.col("rank").cast(pl.Float64),
        pl.col("code").cast(pl.Utf8),
        pl.col("date"),
    ])
    ts = BASE / f"data/ext_data/{cfg}/timeseries"
    if ts.exists():
        shutil.rmtree(ts)          # 必须清旧分区, 否则 _frame_cache 按签名返回旧数据
    ts.mkdir(parents=True, exist_ok=True)
    n = 0
    for (d,), sub in df.partition_by("date", as_dict=True).items():
        pdir = ts / f"date={d}"
        pdir.mkdir(parents=True, exist_ok=True)
        sub.drop("date").write_parquet(pdir / "part.parquet")
        n += 1
    log(f"ext 表 {cfg}: {n} 个日分区 / {df.height:,} 行")

    cfgp = BASE / f"data/ext_data/{cfg}/config.json"
    now = datetime.now().isoformat()
    json.dump({
        "id": cfg,
        "label": f"{cfg} score+rank",
        "mode": "timeseries",
        "fields": [
            {"name": "score", "dtype": "float", "label": f"{cfg}_score"},
            {"name": "rank", "dtype": "float", "label": f"{cfg}_rank"},
        ],
        "description": f"W={W} K={K} L={L} offset={OFF} 的滚动IC合成分与当日排名",
        "symbol_map": {}, "code_map": {}, "market_level": False,
        "created_at": now, "updated_at": now,
    }, open(cfgp, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    log(f"表配置 -> {cfgp}")

    # ── 2. 退出信号 + 3. 策略 ────────────────────────────────
    sig_dir = BASE / "data/user_data/custom_signals"
    strat_dir = BASE / "data/strategies/custom"
    sig_dir.mkdir(parents=True, exist_ok=True)
    for M in ms:
        # 信号 id 必须全小写（TSP 校验 ^[a-z0-9_]{1,40}$）
        sid = f"{cfg.lower()}_rank_exit_m{M}"
        json.dump({
            "id": sid,
            "name": f"{cfg} 跌出 top{M}",
            "kind": "exit",
            "timeframe": "daily",
            "enabled": True,
            "conditions": [{
                "left": f"ext_{cfg}_rank",
                "op": ">",
                "right": str(M),
                "leftDays": 0,
                "rightDays": 0,
            }],
            "column": f"signal_{sid}",
        }, open(sig_dir / f"{sid}.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)

        # 入场信号: rank <= M。作用有二:
        #   ① 与退出阈值同口径（top-M 进, 跌出 top-M 出）
        #   ② 关键守卫: ext 无数据的日期 rank 为 null, 比较恒为 False → 不选股。
        #      否则引擎在全体同分时会按宇宙顺序回退选股
        #      （实测 2019 段买入 000001/000002/000007... 即代码顺序前 30 只）。
        eid = f"{cfg.lower()}_rank_entry_m{M}"
        json.dump({
            "id": eid,
            "name": f"{cfg} 排名进入 top{M}",
            "kind": "entry",
            "timeframe": "daily",
            "enabled": True,
            "conditions": [{
                "left": f"ext_{cfg}_rank",
                "op": "<=",
                "right": str(M),
                "leftDays": 0,
                "rightDays": 0,
            }],
            "column": f"signal_{eid}",
        }, open(sig_dir / f"{eid}.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)

        strat = f'''"""滚动IC动态选因子 + 排名退出策略 (TSP 原生, {cfg}, M={M})

执行合同:
  - T 日收盘打分 -> T+1 开盘买入
  - 持有条件: 当日 rank <= {M}（仍在 top{M} 内就继续持有）
  - 卖出条件: rank > {M}（跌出 top{M} 即卖出）
  - MAX_HOLD_DAYS = None: 没有到期换手，完全由排名信号驱动
  - 仓位: 由回测请求 position_sizing=policy / position_policy=up_rank_weight 指定
    （排名加权，权重 ∝ (M - rank + 1)，总和归一化到 100%）

数据来源: ext 表 {cfg} 的 score / rank 两列（离线生成，仅输入数据）
"""
import polars as pl

_DYN = "ext_{cfg}_score"

SCORING = {{_DYN: 1.0}}

META = {{
    "id": "custom_{cfg}_rank_m{M}",
    "name": "排名退出动态选因子({cfg} M={M})",
    "description": "跌出 top{M} 即卖出, 排名加权仓位, 无到期换手",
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

MAX_HOLD_DAYS = {MH}      # 排名信号为主退出；MH 为停牌/流动性枯竭的硬性兜底（防孤儿持仓）
STOP_LOSS = None
TAKE_PROFIT = None
TRAILING_STOP = None

RULES = """
1. 候选层: 全部满足基础过滤的 (symbol, date)。
2. 打分: ext_{cfg}_score。
3. 选股: 按 score 从高到低买满 max_positions。
4. 持有: 只要 rank <= {M} 就继续持有。
5. 卖出: rank > {M} 时卖出（T 日信号 -> T+1 开盘卖）。
"""


def filter_history(df: pl.DataFrame, params: dict) -> pl.DataFrame:
    if df.is_empty() or "date" not in df.columns:
        return df
    keep = [c for c in ("symbol", "date", "open", "high", "low", "close", "volume", "amount")
            if c in df.columns]
    return df.select(keep)
'''
        (strat_dir / f"custom_{cfg}_rank_m{M}.py").write_text(strat, encoding="utf-8")
        log(f"信号 + 策略 -> {sid} / custom_{cfg}_rank_m{M}")

    log("装配完成")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
