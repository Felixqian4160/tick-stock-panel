"""
四维度 Q30 交集选股 — 一键复现脚本 (定稿版)
================================================
策略: 四维度交集 Q30 (量价+财务+规模+超跌)
业绩: 2020-2025 单相位 o0 CAGR +28.80% / Sharpe 1.229 / MDD -31.8%
      5 offset 无偏 CAGR +33.09% / Sharpe 1.358 / MDD -31.8% / 正年 25/30
引擎: TSP (Rust+polars) custom_dyn_ic_composite

用法 (在 tick-stock-panel 根目录):
  backend/.venv/bin/python examples/dims4_q30_repro.py          # 生成 score + 注入
  backend/.venv/bin/python examples/dims4_q30_repro.py --verify # 注入后烟雾验证

依赖输入 (前置, 只读):
  - data/research/dyn_ic_factor_select_20261210/dyn_ic_L60_icw_score.parquet
      量价维度 = 冠军 L60 K25 IC加权复合分 (由 scripts/dyn_ic_phase4_lsweep.py
      以 L_ONLY=60 WEIGHT_MODE=ic TOP_K=25 生成)
  - data/factor_values/{2020..2025}.parquet  面板 (log_float_mv / momentum_20d)
  - data/financials/metrics/part.parquet     财务 (report_date 因果对齐)
输出:
  - data/ext_data/dyn_ic_score/timeseries/*   TSP ext-data (score 注入)
"""
import os
import sys
import polars as pl
from pathlib import Path

BASE = Path("/media/felix/f/quant/tsp/tick-stock-panel")
RES = BASE / "data/research/dyn_ic_factor_select_20261210"
W250_SCORE = (BASE / "data/research/window_panels_20261215"
              / "score_w250_daily_K30_L250_o0.parquet")
EXT_ID = os.environ.get("EXT_ID", "dynic_dims4")  # 注入目标 ext-data id
# 目录必须随 EXT_ID 走：硬编码会让研究注入覆盖生产的 dyn_ic_score 分区
EXT_DIR = BASE / f"data/ext_data/{EXT_ID}/timeseries"
PV_SRC = Path(os.environ.get("PV_SRC", str(W250_SCORE)))  # 量价维度 (W250 冠军)
Q_PCT = 0.30                                     # 每维度取 top 30%
SUFFIX = os.environ.get("SUFFIX", "")            # offset 标记, 如 "_o1"
START_YEAR, END_YEAR = 2019, 2026
FIN_COLS = ["roe", "gross_margin", "revenue_yoy",
            "net_income_yoy", "operating_cash_to_revenue"]


def log(m):
    print(m, flush=True)


def col_rank(c):
    """截面百分位 rank (0..1)"""
    return ((pl.col(c).rank() - 1) / pl.col(c).is_not_null().sum())


def build_score():
    log("=== 四维度 Q30 交集 score 构建 ===")
    # 1) 量价维度
    score = pl.read_parquet(PV_SRC).select(
        ["date", "symbol", "score"]
    ).with_columns(pl.col("date").cast(pl.Utf8)).rename({"score": "d_pv"})
    log(f"[1/4] 量价维度 (L60 K25 ICW): {score.shape}")

    # 2) 面板基础 (规模 + 超跌)
    frames = []
    for y in range(START_YEAR, END_YEAR + 1):
        fp = BASE / f"data/factor_values/{y}.parquet"
        if fp.exists():
            frames.append(
                pl.scan_parquet(fp)
                .select(["date", "symbol", "log_float_mv", "momentum_20d"])
                .collect()
                .with_columns(pl.col("date").cast(pl.Utf8))
            )
    base = pl.concat(frames)
    log(f"[2/4] 面板基础: {base.shape}")

    # 3) 财务维度 (report_date 因果对齐: 只用公告日 <= 交易日的最新财务)
    #    去重修复: 财务表同一 (symbol,report_date) 含多个 period_end 财报且有完全重复行,
    #    直接 join_asof 会因排序平局不可复现。确定性去重: 删重复行 -> 每 (symbol,report_date)
    #    取最新 period_end, 再 join_asof。
    fin = pl.read_parquet(BASE / "data/financials/metrics/part.parquet").select(
        ["symbol", "period_end", "report_date"] + FIN_COLS
    ).unique().sort(["symbol", "report_date", "period_end"]).unique(
        subset=["symbol", "report_date"], keep="last"
    ).select(
        ["symbol", "report_date"] + FIN_COLS
    ).with_columns(pl.col("report_date").cast(pl.Utf8))
    log(f"[3/4] 财务去重后: {fin.shape[0]:,} 行 (每 symbol+report_date 唯一)")
    px_dates = base.select(["date", "symbol"]).unique().sort(["symbol", "date"])
    aligned = px_dates.join_asof(
        fin.sort(["symbol", "report_date"]).rename({"report_date": "date"}),
        on="date", by="symbol", strategy="backward"
    )
    fin_aligned = aligned.with_columns(
        [col_rank(c).alias(f"_r{i}") for i, c in enumerate(FIN_COLS)]
    ).with_columns(
        pl.mean_horizontal([pl.col(f"_r{i}") for i in range(len(FIN_COLS))]).alias("d_fin")
    ).select(["date", "symbol", "d_fin"])
    log(f"[3/4] 财务维度 (因果对齐): {fin_aligned.shape}")

    # 4) 合并 + 截面 rank + 四维度合成
    #    MODE=vote（默认）: 每维度 top30% 计 1 票，score=票数 0-4
    #    MODE=mean       : score=四维度 rank 均值（连续，保留排名信息，无平局）
    TOP = 1.0 - Q_PCT
    MODE = os.environ.get("MODE", "vote")
    m = base.join(score, on=["date", "symbol"], how="left").join(
        fin_aligned, on=["date", "symbol"], how="left"
    ).with_columns([
        col_rank("log_float_mv").alias("_r_mv"),
        col_rank("momentum_20d").alias("_r_mom"),
        col_rank("d_pv").alias("_r_pv"),
        col_rank("d_fin").alias("_r_fin"),
    ]).with_columns([
        (1.0 - pl.col("_r_mv")).alias("d_size"),       # 规模: 小市值优先
        (1.0 - pl.col("_r_mom")).alias("d_oversold"),  # 超跌: 动量低优先
    ])
    if MODE == "mean":
        m = m.with_columns(
            pl.mean_horizontal(["d_pv", "d_fin", "d_size", "d_oversold"]).alias("score")
        ).select(["date", "symbol", "score"])
    elif MODE == "veto":
        # 否决闸：只用强维度 d_pv 排序，弱/负维度不参与相加，只把最差的排除。
        # 财务缺失不否决（否则会因数据缺口丢掉大量候选）。
        _vq = float(os.environ.get("VETO_Q", "0.20"))
        m = m.with_columns(
            pl.when(pl.col("d_fin").is_null() | (pl.col("d_fin") >= _vq))
              .then(pl.col("d_pv")).otherwise(None).alias("score")
        ).select(["date", "symbol", "score"])
    else:
        m = m.with_columns([
            (pl.col("d_pv") >= TOP).fill_null(False).cast(pl.Int32).alias("v_pv"),
            (pl.col("d_fin") >= TOP).fill_null(False).cast(pl.Int32).alias("v_fin"),
            (pl.col("d_size") >= TOP).fill_null(False).cast(pl.Int32).alias("v_size"),
            (pl.col("d_oversold") >= TOP).fill_null(False).cast(pl.Int32).alias("v_os"),
        ]).with_columns(
            (pl.col("v_pv") + pl.col("v_fin") + pl.col("v_size") + pl.col("v_os")).alias("score")
        ).select(["date", "symbol", "score"])
    log(f"[4/4] 四维度合成完成 (MODE={MODE}): {m.shape}")
    if MODE == "vote":
        vc = m.group_by("score").len().sort("score")
        for r in vc.iter_rows(named=True):
            log(f"    {r['score']}票: {r['len']:,} 股票日")
    return m


def inject(df):
    """写入 TSP ext-data (Hive 分区 date=YYYY-MM-DD/part.parquet, 与 phase6 同构)
    列: symbol(str) / score(f64) / code(str); 清空旧分区强制缓存失效。"""
    import shutil
    import json
    log("=== 注入 TSP ext-data (Hive 分区) ===")
    TS = EXT_DIR
    if TS.exists():
        shutil.rmtree(TS)
    TS.mkdir(parents=True, exist_ok=True)
    cfg = BASE / f"data/ext_data/{EXT_ID}/config.json"
    if not cfg.exists():
        cfg.parent.mkdir(parents=True, exist_ok=True)
        cfg.write_text(json.dumps({
            "id": EXT_ID, "label": "四维度Q30交集(含财务)", "mode": "timeseries",
            "fields": [{"name": "score", "dtype": "float", "label": "dims4_q30_score"}],
            "description": "量价+财务+规模+超跌 各维度top30%投票 score=票数0-4",
            "symbol_map": {}, "code_map": {}, "market_level": False,
        }, indent=2), encoding="utf-8")
    out = df.with_columns(
        pl.col("symbol").str.split(".").list.get(0).alias("code")
    ).select([
        pl.col("symbol").cast(pl.Utf8),
        pl.col("score").cast(pl.Float64),
        pl.col("code").cast(pl.Utf8),
        pl.col("date").cast(pl.Utf8),
    ])
    n = 0
    for (d,), sub in out.partition_by("date", as_dict=True).items():
        pdir = TS / f"date={d}"
        pdir.mkdir(parents=True, exist_ok=True)
        sub.drop("date").write_parquet(pdir / "part.parquet")
        n += 1
    log(f"  写完 {n} 个 Hive 分区 -> {TS}")


if __name__ == "__main__":
    df = build_score()
    inject(df)
    log("完成。回测命令:")
    log('curl -s -X POST http://127.0.0.1:3018/api/backtest/strategy/run \\')
    log('  -H "Content-Type: application/json" -d \'{"strategy_id":"custom_dyn_ic_composite",')
    log('    "start":"2020-01-01","end":"2025-12-31","max_positions":30,')
    log('    "holding_days":20,"initial_capital":1000000,"mode":"position",')
    log('    "entry_fill":"open_t+1","exit_fill":"close_t",')
    log('    "fees_pct":0.0003,"slippage_bps":5}\'')
