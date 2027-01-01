#!/usr/bin/env python
"""R22 — 纯因子暴露与收益分解（Fama-MacBeth 两阶段），自实现。

来源：通读 alphapurify 1.0.6 的 Exposures.py / APr_utils.py 后重写，**不引入该包**。

与 alphapurify 的三处刻意不同（都是因为它那样做会出错）：

1. **前瞻收益方向**
   alphapurify `PureExposures.calc_stats`：
       price_fut = price.shift(1).over(symbol)      # polars 正 shift = 取历史
       fut_ret   = price_fut / price - 1            # = -(price[t]/price[t-1] - 1)
   它的 __init__ 已经把面板按 [symbol, trade_date] 升序排过，所以 shift(1) 拿到的是
   **前一日**价格 —— fut_ret 是「昨日→今日」收益的相反数，却与**当日**因子配对。
   本实现坚持 fwd_ret[t] = close[t+h] / close[t] - 1，并用
   `test_fwd_return_uses_future_price` 锁死方向。

2. **分箱/权重方向**
   alphapurify 用 `rank(descending=False)` → 第 1 组是最小值（其教程写反了）。
   本实现对因子先做截面 z-score，组合权重 w = z / Σ|z|，方向由因子自身符号决定，
   不做隐式翻转。

3. **A 股可交易性**
   alphapurify 全文没有 涨停/停牌 过滤（grep `涨停|limit_up|停牌|tradable` 命中 0）。
   本实现提供 `--tradable`：剔除 entry 日涨停（买不进）与停牌（volume=0）。

分解数学（与 alphapurify 一致，这部分是对的）：
    第二阶段（逐日截面回归）: fwd_ret = a + Σ_k b_k·style_k + e
        a   = 纯 alpha
        b_k = 风格 k 的纯因子收益
    组合侧:  w = z_f / Σ|z_f| ;  exposure_k = Σ w·style_k
    贡献:    portfolio_ret = a + Σ_k exposure_k·b_k
    残差 = portfolio_ret - a - Σ exposure·b 应 ≈ 0（用于自校验分解是否闭合）

用法（在 hermes_bridge 目录）:
  ../backend/.venv/bin/python scripts/r22_pure_exposure.py \
      --factor uf_gtja_001 --years 2024 2025 --horizon 1 \
      --styles size,vol,mom --out out/r22_pure_uf_gtja_001.json
  # 体检：只打印面板可用风格列
  ../backend/.venv/bin/python scripts/r22_pure_exposure.py --list-styles
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import polars as pl

HERE = Path(__file__).resolve().parents[1]
PROJECT = HERE.parent
FV = PROJECT / "data" / "factor_values"
OUT = HERE / "out"

# 面板里可直接当风格暴露的列（已确认存在于 factor_values）
STYLE_PRESETS: dict[str, list[str]] = {
    "size": ["log_float_mv"],                      # 规模
    "vol": ["annual_vol_20d"],                     # 波动率
    "mom": ["momentum_20d"],                       # 动量
    "liq": ["turnover_rate", "amihud_20d"],        # 流动性
    "rsi": ["rsi_14"],                             # 超买超卖
}
# 一次分解最常用的组合
DEFAULT_STYLES = ["size", "vol", "mom"]


# ── 工具 ────────────────────────────────────────────────────────────────

def resolve_styles(spec: str) -> list[str]:
    """'size,vol,mom' → ['log_float_mv','annual_vol_20d','momentum_20d']"""
    cols: list[str] = []
    for name in (s.strip() for s in spec.split(",") if s.strip()):
        if name in STYLE_PRESETS:
            cols.extend(STYLE_PRESETS[name])
        else:                     # 也允许直接写列名
            cols.append(name)
    # 去重保序
    seen: set[str] = set()
    return [c for c in cols if not (c in seen or seen.add(c))]


def load_panel(years: list[int], factor: str, style_cols: list[str]) -> pl.DataFrame:
    """读取多年 factor_values 并拼成一张面板。缺列直接报错，不静默降级。"""
    need = ["symbol", "date", "close", "volume", "consecutive_limit_ups",
            "prev_close", factor, *style_cols]
    seen: set[str] = set()
    need = [c for c in need if not (c in seen or seen.add(c))]   # 因子可能同时是风格，去重
    frames = []
    for y in years:
        p = FV / f"{y}.parquet"
        if not p.is_file():
            raise FileNotFoundError(f"缺面板: {p}")
        have = pl.scan_parquet(p).collect_schema().names()
        missing = [c for c in need if c not in have]
        if missing:
            raise KeyError(f"{p.name} 缺列: {missing}")
        frames.append(pl.read_parquet(p, columns=need))
    df = pl.concat(frames, how="vertical_relaxed")
    return df.sort(["symbol", "date"])


def add_forward_return(df: pl.DataFrame, horizon: int) -> pl.DataFrame:
    """fwd_ret[t] = close[t+h] / close[t] - 1（按 symbol 取未来）。

    这是**评估**用的前瞻收益，必须用未来价格；与 alphapurify 的 shift(1) 相反。
    """
    return df.with_columns(
        (pl.col("close").shift(-horizon).over("symbol") / pl.col("close") - 1.0)
        .alias("fwd_ret")
    )


def mad_winsorize(df: pl.DataFrame, col: str, n: float = 3.0) -> pl.DataFrame:
    """截面 MAD 去极值：clip(median ± n·MAD)。照搬 alphapurify 的 mad_winsorize。"""
    f = pl.col(col)
    stats = df.group_by("date").agg(
        f.median().alias("_med"),
        (f - f.median()).abs().median().alias("_mad"),
    )
    return (
        df.join(stats, on="date", how="left")
        .with_columns(
            f.clip(pl.col("_med") - n * pl.col("_mad"),
                   pl.col("_med") + n * pl.col("_mad")).alias(col)
        )
        .drop(["_med", "_mad"])
    )


def xs_zscore(df: pl.DataFrame, col: str) -> pl.DataFrame:
    """截面 z-score。std 为 0 或 null 的截面整列置 null（不静默填 0）。"""
    f = pl.col(col)
    return df.with_columns(
        pl.when(f.std().over("date") > 0)
        .then((f - f.mean().over("date")) / f.std().over("date"))
        .otherwise(None)
        .alias(col)
    )


def tradable_mask(df: pl.DataFrame) -> pl.Expr:
    """A 股可买入性：剔除停牌（volume=0）与 entry 日涨停。

    涨停判定用 consecutive_limit_ups >= 1（面板已算好），比用价格推算稳。
    """
    return (pl.col("volume") > 0) & (pl.col("consecutive_limit_ups").fill_null(0) == 0)


# ── 核心：纯暴露分解 ────────────────────────────────────────────────────

def pure_exposure(df: pl.DataFrame, factor: str, styles: list[str]) -> dict:
    """逐日：截面回归 + 组合暴露 + 贡献分解。

    返回 {'per_date': pl.DataFrame, 'summary': dict}
    """
    work = df.drop_nulls([factor, "fwd_ret", *styles]).sort(["date", "symbol"])

    # 组合权重（截面归一，方向由因子符号决定）
    work = work.with_columns(
        (pl.col(factor) / pl.col(factor).abs().sum().over("date")).alias("_w")
    )

    dates = work.select("date").unique().sort("date").to_series().to_list()

    rows = []
    for d in dates:
        sub = work.filter(pl.col("date") == d)
        if sub.height < len(styles) + 5:      # 样本太少，回归无意义
            continue
        y = sub["fwd_ret"].to_numpy()
        xs = sub.select(styles).to_numpy()    # (n, k)
        x_mat = np.column_stack([np.ones(len(y)), xs])

        # 共线保护：lstsq（内部 SVD），不用 inv
        beta, *_ = np.linalg.lstsq(x_mat, y, rcond=None)
        a = float(beta[0])
        b = beta[1:]

        w = sub["_w"].to_numpy()
        expo = xs.T @ w                       # 组合对每个风格的暴露 (k,)
        port_ret = float(w @ y)

        # 精确恒等式（w 的净暴露 Σw 一般 ≠ 0，不能省这一项）：
        #   port_ret = a·(Σw) + Σ_k expo_k·b_k + w·e
        net = float(w.sum())
        alpha_contrib = a * net
        style_contrib = float(expo @ b)
        resid_contrib = float(w @ (y - x_mat @ beta))
        recon = alpha_contrib + style_contrib + resid_contrib

        ss_res = float(((y - x_mat @ beta) ** 2).sum())
        ss_tot = float(((y - y.mean()) ** 2).sum())
        r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else float("nan")

        rows.append({
            "date": d,
            "portfolio_ret": port_ret,
            "net_exposure": net,
            "alpha_contrib": alpha_contrib,
            "style_contrib": style_contrib,
            "resid_contrib": resid_contrib,
            "recon_gap": port_ret - recon,
            "r2": r2,
            "n": int(sub.height),
            **{f"expo_{s}": float(v) for s, v in zip(styles, expo, strict=True)},
            **{f"beta_{s}": float(v) for s, v in zip(styles, b, strict=True)},
        })

    per_date = pl.DataFrame(rows).sort("date")
    return {"per_date": per_date, "summary": _summarize(per_date, factor, styles)}


def _cum(x: pl.Series) -> float:
    """复利累计。"""
    v = np.asarray(x, dtype=float)
    v = v[np.isfinite(v)]
    return float(np.prod(1.0 + v) - 1.0) if v.size else float("nan")


def _summarize(per_date: pl.DataFrame, factor: str, styles: list[str]) -> dict:
    if per_date.height == 0:
        return {"ok": False, "reason": "无有效截面"}
    tot = _cum(per_date["portfolio_ret"])
    alp = _cum(per_date["alpha_contrib"])
    sty = _cum(per_date["style_contrib"])
    res = _cum(per_date["resid_contrib"])
    gap = per_date["recon_gap"].abs().max()

    def _share(part: float) -> float:
        return part / tot if np.isfinite(tot) and abs(tot) > 1e-12 else float("nan")

    # 算术和（可加）：几何累计无法按 1+a+1+b 拆开，所以占比必须用算术和算。
    def _s(col: str) -> float:
        return float(np.nansum(np.asarray(per_date[col].to_list(), dtype=float)))

    p_sum, a_sum, st_sum, rs_sum = (_s("portfolio_ret"), _s("alpha_contrib"),
                                    _s("style_contrib"), _s("resid_contrib"))

    return {
        "ok": True,
        "factor": factor,
        "styles": styles,
        "n_dates": int(per_date.height),
        "portfolio_cum": tot,
        "alpha_contrib_cum": alp,
        "style_contrib_cum": sty,
        "resid_contrib_cum": res,
        # 核心判据：风格贡献占比高 → 因子是风格的复刻；
        # 个股残差占比高 → 真有特异 alpha。
        "style_share": _share(sty),
        "resid_share": _share(res),
        # 可加的算术和：port_sum == alpha_sum + style_sum + resid_sum（精确）
        "portfolio_sum": p_sum,
        "alpha_sum": a_sum,
        "style_sum": st_sum,
        "resid_sum": rs_sum,
        "style_share_arith": (st_sum / p_sum) if abs(p_sum) > 1e-12 else float("nan"),
        "resid_share_arith": (rs_sum / p_sum) if abs(p_sum) > 1e-12 else float("nan"),
        "mean_r2": float(np.nanmean(np.asarray(per_date["r2"].to_list(), dtype=float))),
        "max_recon_gap": float(gap),
        "mean_net_exposure": float(np.nanmean(
            np.asarray(per_date["net_exposure"].to_list(), dtype=float))),
        "mean_exposure": {s: float(np.nanmean(np.asarray(per_date[f"expo_{s}"].to_list(),
                                                   dtype=float))) for s in styles},
    }


# ── CLI ────────────────────────────────────────────────────────────────

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--factor", help="因子列名，如 uf_gtja_001")
    ap.add_argument("--years", nargs="+", type=int, default=[2025])
    ap.add_argument("--horizon", type=int, default=1, help="前瞻收益天数")
    ap.add_argument("--styles", default=",".join(DEFAULT_STYLES))
    ap.add_argument("--tradable", action="store_true", help="剔除停牌/涨停（A股可交易性）")
    ap.add_argument("--winsorize", type=float, default=3.0, help="MAD 倍数，0=不做")
    ap.add_argument("--list-styles", action="store_true")
    ap.add_argument("--out")
    a = ap.parse_args()

    if a.list_styles:
        print(json.dumps(STYLE_PRESETS, ensure_ascii=False, indent=1))
        return 0
    if not a.factor:
        ap.error("需要 --factor")

    styles = resolve_styles(a.styles)
    if a.factor in styles:
        # 因子不能同时当自己的风格暴露：回归里会完全共线，分解失去意义。
        ap.error(f"因子 {a.factor} 同时出现在 styles 里；请从 --styles 中移除它")

    df = load_panel(a.years, a.factor, styles)

    if a.tradable:
        before = df.height
        df = df.filter(tradable_mask(df))
        print(f"[tradable] {before} → {df.height} 行")

    df = add_forward_return(df, a.horizon)
    if a.winsorize > 0:
        df = mad_winsorize(df, a.factor, a.winsorize)
    for s in [a.factor, *styles]:
        df = xs_zscore(df, s)

    res = pure_exposure(df, a.factor, styles)
    summary = res["summary"]
    print(json.dumps(summary, ensure_ascii=False, indent=1))

    if a.out:
        p = Path(a.out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({
            "summary": summary,
            "config": {"years": a.years, "horizon": a.horizon,
                       "tradable": a.tradable, "winsorize": a.winsorize},
        }, ensure_ascii=False, indent=1), encoding="utf-8")
        res["per_date"].write_parquet(p.with_suffix(".per_date.parquet"))
        print(f"[out] {p}")
    return 0 if summary.get("n_dates") else 4


if __name__ == "__main__":
    raise SystemExit(main())
