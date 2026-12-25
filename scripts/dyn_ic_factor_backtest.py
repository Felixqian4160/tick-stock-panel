"""
滚动 IC 动态选因子回测引擎
方法论：不预判 regime，每期用滚动 IC 让数据自证哪些因子当期有效
- 每 20 交易日调仓
- 对全部 505 因子算滚动 120 日 IC
- 动态选 IC 为正的 top-K 因子（K 浮动，上限 50）
- 等权打分选 top20 股票，持 20 日
- 费用：3bps 佣金 + 5bps 滑点 = 8bps 单边
"""
import polars as pl
import numpy as np
from pathlib import Path
from datetime import datetime
import json

BASE = Path("/media/felix/f/quant/tsp/tick-stock-panel")
OUT_DIR = BASE / "data/research/dyn_ic_factor_select_20261210"
OUT_DIR.mkdir(parents=True, exist_ok=True)

# ===== 参数 =====
IC_LOOKBACK = 120      # 滚动 IC 回看窗口（交易日）
REBAL_FREQ = 20        # 调仓频率（交易日）
HOLDING = 20           # 持有期（交易日）
TOP_STOCKS = 20        # 选股数
MAX_FACTORS = 50       # 最多选 K 个因子
MIN_IC = 0.0           # IC 阈值（只选正 IC 因子）
FEE_BPS = 8            # 单边费用（bps）
START_YEAR, END_YEAR = 2020, 2025

def log(msg):
    ts = datetime.now().strftime("%H:%M:%S")
    print(f"[{ts}] {msg}", flush=True)

# ===== 加载面板（分年） =====
log("加载因子面板 2020-2025 ...")
frames = []
for y in range(START_YEAR, END_YEAR + 1):
    f = BASE / f"data/factor_values/{y}.parquet"
    lf = pl.scan_parquet(f)
    cols = lf.collect_schema().names()
    uf = [c for c in cols if c.startswith("uf_")]
    frames.append(lf.select(["date","symbol","close"] + uf)
                    .with_columns(pl.col("date").cast(pl.Utf8)))
    log(f"  {y}: {len(uf)} 因子")
df = pl.concat(frames).collect().sort(["symbol","date"])
log(f"总行数: {len(df):,}")

# ===== 计算未来 20 日收益 =====
log("计算 fwd20 收益 ...")
df = df.with_columns(
    (pl.col("close").shift(-20).over("symbol") / pl.col("close") - 1).alias("fwd20")
)
df = df.filter(pl.col("fwd20").is_not_null())

facs = [c for c in df.collect_schema().names() if c.startswith("uf_")]
log(f"可用因子: {len(facs)}")

# ===== 转换为按日期分组的 numpy 数组（节省内存） =====
log("转换为日期索引结构 ...")
dates_all = df.select("date").unique().sort("date").to_series().to_list()
date_to_idx = {d: i for i, d in enumerate(dates_all)}
N_DATES = len(dates_all)
log(f"交易日数: {N_DATES}")

# 每个日期的股票列表和因子矩阵
# 为节省内存，按年分块存储
log("构建日期 → (symbols, factor_matrix, fwd20) 映射 ...")
date_data = {}
for d in dates_all:
    day_df = df.filter(pl.col("date") == d).sort("symbol")
    syms = day_df.select("symbol").to_series().to_list()
    mat = day_df.select(facs).to_numpy().astype(np.float32)  # shape: (n_stocks, n_factors)
    fwd = day_df.select("fwd20").to_numpy().astype(np.float32).ravel()
    date_data[d] = (syms, mat, fwd)

log(f"日期数据就绪: {len(date_data)} 天")

# ===== 滚动 IC 动态选因子回测 =====
log(f"\n开始回测: IC_LOOKBACK={IC_LOOKBACK}, REBAL={REBAL_FREQ}, TOP={TOP_STOCKS}, MAX_K={MAX_FACTORS}")

rebal_dates = dates_all[IC_LOOKBACK::REBAL_FREQ]
log(f"调仓日数: {len(rebal_dates)}")

portfolio_value = 1.0
portfolio_history = [(dates_all[0], 1.0)]
trades_log = []

for rebal_i, t_date in enumerate(rebal_dates):
    t_idx = date_to_idx[t_date]
    lookback_dates = dates_all[t_idx - IC_LOOKBACK : t_idx]

    # 1) 计算每个因子过去 IC_LOOKBACK 日的平均 IC
    factor_ics = np.zeros(len(facs), dtype=np.float32)
    valid_days = 0
    for ld in lookback_dates:
        if ld not in date_data:
            continue
        syms, mat, fwd = date_data[ld]
        # 当日截面 rank 相关
        n = len(fwd)
        if n < 30:
            continue
        # forward 20d return 的 rank（当日的 fwd 已经是 t+20 的）
        fwd_rank = np.argsort(np.argsort(fwd)).astype(np.float32)
        for fi in range(len(facs)):
            fac_vals = mat[:, fi]
            valid = ~np.isnan(fac_vals) & ~np.isnan(fwd)
            if valid.sum() < 30:
                continue
            fv = fac_vals[valid]
            fr = fwd[valid]
            fv_rank = np.argsort(np.argsort(fv)).astype(np.float32)
            fr_rank = np.argsort(np.argsort(fr)).astype(np.float32)
            # Pearson on ranks = Spearman
            fv_c = fv_rank - fv_rank.mean()
            fr_c = fr_rank - fr_rank.mean()
            denom = (np.sqrt((fv_c**2).sum()) * np.sqrt((fr_c**2).sum()))
            if denom > 0:
                factor_ics[fi] += (fv_c * fr_c).sum() / denom
        valid_days += 1

    if valid_days > 0:
        factor_ics /= valid_days

    # 2) 选 top-K 因子（IC > MIN_IC 且最高的）
    ic_series = [(facs[i], factor_ics[i]) for i in range(len(facs))]
    pos_factors = [(n, ic) for n, ic in ic_series if ic > MIN_IC and not np.isnan(ic)]
    pos_factors.sort(key=lambda x: x[1], reverse=True)
    selected = pos_factors[:MAX_FACTORS]
    K = len(selected)
    if K == 0:
        log(f"  {t_date}: 无有效因子，跳过")
        continue

    sel_names = [n for n, _ in selected]
    sel_idx = [facs.index(n) for n in sel_names]

    # 3) 用选中的因子等权打分当前截面
    if t_date not in date_data:
        continue
    syms, mat, _ = date_data[t_date]
    sel_mat = mat[:, sel_idx]  # (n_stocks, K)

    # 每个因子截面 rank → 归一化到 [0,1]（numpy 实现，避免 scipy 依赖）
    scores = np.zeros(len(syms), dtype=np.float32)
    for k in range(K):
        col = sel_mat[:, k]
        valid = ~np.isnan(col)
        if valid.sum() < 10:
            continue
        r = np.argsort(np.argsort(col[valid])).astype(np.float32)  # 0-based rank
        r_norm = r / (len(r) - 1) if len(r) > 1 else r * 0
        scores[valid] += r_norm / K  # 等权累加

    # 4) 选 top-20 股票
    valid_scores = ~np.isnan(scores)
    if valid_scores.sum() < TOP_STOCKS:
        continue
    top_idx = np.argsort(-scores)[:TOP_STOCKS]
    picked = [syms[i] for i in top_idx]

    # 5) 模拟持有 20 日收益（等权买入，扣双边费用）
    hold_dates = dates_all[t_idx : min(t_idx + HOLDING, N_DATES)]
    if len(hold_dates) < 5:
        continue
    # 找持有期末的 fwd20（用起始日的 fwd 即可，因为已经算了）
    _, _, fwd_at_t = date_data[t_date]
    stock_fwd = fwd_at_t[top_idx]  # 每只股票未来 20 日收益
    gross = np.nanmean(stock_fwd)
    if np.isnan(gross):
        continue
    fee_cost = 2 * FEE_BPS / 10000  # 双边
    net = gross - fee_cost
    portfolio_value *= (1 + net)

    cur_date = dates_all[min(t_idx + HOLDING - 1, N_DATES - 1)]
    portfolio_history.append((cur_date, portfolio_value))
    trades_log.append({
        "date": t_date, "K_factors": K, "n_stocks": len(picked),
        "gross_return": float(gross), "net_return": float(net),
        "portfolio_value": float(portfolio_value),
        "top_factors": [(n, float(ic)) for n, ic in selected[:10]]
    })

    if rebal_i % 10 == 0 or rebal_i == len(rebal_dates) - 1:
        log(f"  调仓 {rebal_i+1}/{len(rebal_dates)} @ {t_date}: K={K}, net={net:+.4f}, NAV={portfolio_value:.4f}")

# ===== 计算绩效指标 =====
log("\n===== 绩效汇总 =====")
nav_arr = np.array([v for _, v in portfolio_history])
rets = np.diff(nav_arr) / nav_arr[:-1]
total_ret = nav_arr[-1] - 1
n_years = N_DATES / 244
ann_ret = (nav_arr[-1]) ** (1 / n_years) - 1 if nav_arr[-1] > 0 else -1
peak = np.maximum.accumulate(nav_arr)
dd = nav_arr / peak - 1
mdd = dd.min()
sharpe = (rets.mean() / (rets.std() + 1e-9)) * np.sqrt(252 / REBAL_FREQ)
win_trades = sum(1 for t in trades_log if t["net_return"] > 0)
win_rate = win_trades / len(trades_log) if trades_log else 0
avg_K = np.mean([t["K_factors"] for t in trades_log]) if trades_log else 0

print(f"总收益: {total_ret:+.2%}")
print(f"年化:   {ann_ret:+.2%}")
print(f"MDD:    {mdd:.2%}")
print(f"Sharpe: {sharpe:.3f}")
print(f"Calmar: {ann_ret/abs(mdd):.3f}" if mdd != 0 else "Calmar: N/A")
print(f"胜率:   {win_rate:.2%} ({win_trades}/{len(trades_log)})")
print(f"平均K:  {avg_K:.1f} 因子")

# ===== 保存结果 =====
result = {
    "strategy": "rolling_ic_dynamic_factor_select",
    "params": {"IC_LOOKBACK":IC_LOOKBACK,"REBAL_FREQ":REBAL_FREQ,"TOP_STOCKS":TOP_STOCKS,
               "MAX_FACTORS":MAX_FACTORS,"MIN_IC":MIN_IC,"FEE_BPS":FEE_BPS},
    "metrics": {"total_return":float(total_ret),"annual_return":float(ann_ret),
                "max_drawdown":float(mdd),"sharpe":float(sharpe),
                "calmar":float(ann_ret/abs(mdd)) if mdd != 0 else 0,
                "win_rate":float(win_rate),"n_trades":len(trades_log),"avg_K":float(avg_K)},
    "nav_history": portfolio_history,
    "trades": trades_log
}
out_file = OUT_DIR / "result.json"
with open(out_file, "w", encoding="utf-8") as f:
    json.dump(result, f, ensure_ascii=False, indent=2)
log(f"结果已保存: {out_file}")
log(f"NAV 历史点数: {len(portfolio_history)}, 交易记录: {len(trades_log)}")
