#!/usr/bin/env python3
"""Stage 2 — 滚动 IC 选因子 → 每日 score + rank 双列。

只生成**输入数据**；选股/成交/业绩由 TSP 引擎执行。

因果合同（不可修改）:
    LAG = 21。IC 第 d 行需 close_{d+20}，到 d+20 才可知；决策日 r 最多用 r-21 行。

rank 语义（入场/退出必须同口径）:
    - score 只给可交易股票  → 入场只在可交易池内选
    - rank 也在可交易池内算 → 退出阈值 M 与入场 top-M 完全一致
    - 不可交易股票 forward_fill 继承最后已知 rank（跨年不重置）
      → 避免 rank=null 导致退出信号永不触发（曾致 001227.SZ 被持 470 天）

用法:
    python -m dynic.stage2_score --w 60 --k 15 --l 250 --offset 0 --smooth 1 [--force]
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import polars as pl

PROJ = Path(__file__).resolve().parents[2]
RES = PROJ / "data" / "research" / "window_panels_20261215"
# 财务否决闸用的 5 个指标（与历史四维度实现一致）
FIN_COLS = ["roe", "gross_margin", "revenue_yoy",
            "net_income_yoy", "operating_cash_to_revenue"]

REBAL = 20
LAG = 21                 # = FWD(20) + 1，见因果合同
PRICE_MIN, PRICE_MAX = 3.0, 300.0
AMOUNT_MIN = 0.5e8
NEW_DAYS = 30
# 闸门日的 rank 平移量。必须 > 股票池规模（~800），且不能大到让引擎
# 把它当成"无效/哨兵"值（1e9 会触发仓位 policy 退化）。
GATE_SHIFT = 1000.0


def score_path(w: int, k: int, l: int, offset: int, smooth: int, regime_ma: int = 0,
               regime_min_off: int = 1, dir_mode: str = "trailing",
               dir_window: int = 500, ic_regime: str = "all",
               bear_ma: int = 120, veto_q: float = 0.0,
               fin_tilt: float = 0.0, rebal: int = REBAL) -> Path:
    tag = f"_s{smooth}" if smooth > 1 else ""
    rtag = f"_r{regime_ma}" if regime_ma > 0 else ""
    if regime_ma > 0 and regime_min_off > 1:
        rtag += f"m{regime_min_off}"
    # 方向估计方式必须进文件名：否则 expand/long 的产物会被当 trailing 缓存复用
    dtag = "" if dir_mode == "trailing" else f"_d{dir_mode}"
    if dir_mode == "long":
        dtag += f"{dir_window}"
    # 熊市条件化因子选择也必须进文件名，否则会复用全期选因子的缓存
    btag = f"_rb{bear_ma}" if ic_regime == "bear" else ""
    vtag = f"_vf{int(round(veto_q * 100))}" if veto_q > 0 else ""
    ttag = f"_ft{int(round(fin_tilt * 100))}" if fin_tilt > 0 else ""
    retag = f"_re{rebal}" if rebal != REBAL else ""
    return RES / (f"score_w{w}_daily_K{k}_L{l}_o{offset}{tag}{rtag}{dtag}"
                  f"{btag}{vtag}{ttag}{retag}.parquet")


def log(m: str) -> None:
    print(m, flush=True)


def market_bear_mask(ic_dates: list[str], w: int, ma: int = 120) -> np.ndarray:
    """熊市日掩码：等权净值 < MA(ma)。MA 用 shift(1)，保证决策日只用昨日及以前。

    数据源：研究面板的 `mkt_ret_1d` 列（全市场等权日收益）。
    返回与 ic_dates 对齐的 bool 数组；缺失日按 False（视为非熊）。
    """
    frames = []
    for y in range(2019, 2027):
        p = RES / f"panel_w{w}" / f"{y}.parquet"
        if p.exists():
            frames.append(pl.read_parquet(p, columns=["date", "mkt_ret_1d"]))
    if not frames:
        return np.zeros(len(ic_dates), dtype=bool)
    mkt = (pl.concat(frames).unique(subset=["date"], keep="first")
           .drop_nulls("mkt_ret_1d").sort("date"))
    mkt = mkt.with_columns((1 + pl.col("mkt_ret_1d")).cum_prod().alias("nav"))
    mkt = mkt.with_columns(
        (pl.col("nav") < pl.col("nav").rolling_mean(ma).shift(1)).alias("bear"))
    mapping = dict(zip(mkt["date"].cast(pl.Utf8).to_list(), mkt["bear"].to_list()))
    return np.array([bool(mapping.get(d, False)) for d in ic_dates])


def apply_fin_tilt(df: pl.DataFrame, w: float) -> pl.DataFrame:
    """财务小权重倾斜：score = (1-w)*rank(原分) + w*rank(-财务分)。

    为什么是 -财务分：d_fin 对 20 日前瞻收益的 rank IC 在训练期为负（约 -0.039,
    t=-6.56），方向反过来才与收益正相关。权重刻意取小（≤0.3），避免像等权混合
    那样把 +0.129 的量价强信号稀释掉。
    """
    fin_p = PROJ / "data" / "financials" / "metrics" / "part.parquet"
    if w <= 0 or not fin_p.exists():
        return df
    fin = (pl.read_parquet(fin_p)
           .select(["symbol", "period_end", "report_date"] + FIN_COLS).unique()
           .sort(["symbol", "report_date", "period_end"])
           .unique(subset=["symbol", "report_date"], keep="last")
           .select(["symbol", "report_date"] + FIN_COLS)
           .with_columns(pl.col("report_date").cast(pl.Utf8)))
    px = df.select(["date", "symbol"]).unique().sort(["symbol", "date"])
    al = px.join_asof(
        fin.sort(["symbol", "report_date"]).rename({"report_date": "date"}),
        on="date", by="symbol", strategy="backward")
    al = al.with_columns([
        ((pl.col(c).rank() - 1) / pl.col(c).is_not_null().sum()).alias(f"_r{i}")
        for i, c in enumerate(FIN_COLS)
    ]).with_columns(
        pl.mean_horizontal([pl.col(f"_r{i}") for i in range(len(FIN_COLS))]).alias("_d_fin")
    ).select(["date", "symbol", "_d_fin"])
    out = df.join(al, on=["date", "symbol"], how="left")
    out = out.with_columns([
        ((pl.col("score").rank() - 1) / pl.col("score").is_not_null().sum()
         ).over("date").alias("_r_score"),
        # 财务分取负再排名：IC 为负 ⇒ 低财务分反而好
        (((-pl.col("_d_fin")).rank() - 1) / pl.col("_d_fin").is_not_null().sum()
         ).over("date").alias("_r_finv"),
    ]).with_columns(
        pl.when(pl.col("_r_finv").is_null())
          .then(pl.col("_r_score"))
          .otherwise((1 - w) * pl.col("_r_score") + w * pl.col("_r_finv")).alias("score")
    ).drop(["_d_fin", "_r_score", "_r_finv"])
    print(f"[stage2] 财务倾斜 w={w}: 已与反向财务分合成", flush=True)
    return out


def apply_financial_veto(df: pl.DataFrame, q: float) -> pl.DataFrame:
    """财务否决闸：财务综合分落在截面后 q 的股票从候选中剔除。

    做法与 regime 闸门一致——score=null（不进候选）+ rank=1e9（触发退出）。
    财务用 report_date 因果对齐（只用公告日 <= 交易日的最新一期）。
    财务缺失不否决（否则数据缺口会误杀大量候选）。
    """
    fin_p = PROJ / "data" / "financials" / "metrics" / "part.parquet"
    if q <= 0 or not fin_p.exists():
        return df
    fin = (pl.read_parquet(fin_p)
           .select(["symbol", "period_end", "report_date"] + FIN_COLS).unique()
           .sort(["symbol", "report_date", "period_end"])
           .unique(subset=["symbol", "report_date"], keep="last")
           .select(["symbol", "report_date"] + FIN_COLS)
           .with_columns(pl.col("report_date").cast(pl.Utf8)))
    px = df.select(["date", "symbol"]).unique().sort(["symbol", "date"])
    al = px.join_asof(
        fin.sort(["symbol", "report_date"]).rename({"report_date": "date"}),
        on="date", by="symbol", strategy="backward")
    al = al.with_columns([
        ((pl.col(c).rank() - 1) / pl.col(c).is_not_null().sum()).alias(f"_r{i}")
        for i, c in enumerate(FIN_COLS)
    ]).with_columns(
        pl.mean_horizontal([pl.col(f"_r{i}") for i in range(len(FIN_COLS))]).alias("_d_fin")
    ).select(["date", "symbol", "_d_fin"])
    out = df.join(al, on=["date", "symbol"], how="left").with_columns(
        pl.when(pl.col("_d_fin").is_null() | (pl.col("_d_fin") >= q))
          .then(pl.col("score")).otherwise(None).alias("score")
    ).with_columns(
        pl.when(pl.col("score").is_null()).then(pl.lit(1e9))
          .otherwise(pl.col("rank")).alias("rank")
    ).drop("_d_fin")
    n = df.height - out.filter(pl.col("score").is_not_null()).height
    print(f"[stage2] 财务否决闸 q={q}: 剔除 {n:,} 股票日 "
          f"({n / max(df.height, 1) * 100:.1f}%)", flush=True)
    return out


def build_schedule(ic: pl.DataFrame, k: int, l: int, offset: int,
                   dir_mode: str = "trailing", dir_window: int = 500,
                   bear_mask: np.ndarray | None = None, min_bear: int = 20,
                   rebal: int = REBAL
                   ) -> tuple[list[str], list[str], dict[str, tuple[list[str], np.ndarray]]]:
    facs = [c for c in ic.columns if c != "date"]
    ic_dates = ic["date"].cast(pl.Utf8).to_list()
    ic_np = ic.select(facs).to_numpy().astype(np.float64)
    schedule: dict[str, tuple[list[str], np.ndarray]] = {}
    for r in range(l + offset, len(ic_dates), rebal):
        if r - LAG - l < 0:
            continue
        win = ic_np[r - LAG - l: r - LAG]
        # regime 条件化：决策日处于熊市时，只用窗口内的熊市日估计因子有效性。
        # 熊市日不足 min_bear 时退回全窗口（小样本的 IC 估计噪声过大）。
        sel = win
        if bear_mask is not None and bear_mask[r]:
            bw = win[bear_mask[r - LAG - l: r - LAG]]
            if bw.shape[0] >= min_bear:
                sel = bw
        with np.errstate(all="ignore"):
            mean_ic = np.nanmean(sel, axis=0)
        valid = np.isfinite(mean_ic)
        if not valid.any():
            continue
        strength = np.where(valid, np.abs(mean_ic), -np.inf)
        top = np.argsort(-strength)[:k]
        top = top[np.isfinite(strength[top])]
        if len(top) == 0:
            continue
        mag = np.abs(mean_ic[top])
        den = mag.sum()
        if den <= 0:
            continue
        # 权重**幅度**用 trailing |IC|（已验证：|trailing IC| 与当期 |IC| 正相关
        # +0.145~+0.201）。但**方向不能**用 trailing IC 的符号：IC 方向 lag20
        # 自相关为 -0.02~-0.046，符号会系统性反着来。
        # 2026 实测（s2526）：策略 -38.1% vs 基准 -6.0%，超额 -32.1pp，即此因。
        if dir_mode == "trailing":
            direction = np.sign(mean_ic[top])
        elif dir_mode == "expand":
            with np.errstate(all="ignore"):
                direction = np.sign(np.nanmean(ic_np[: r - LAG], axis=0)[top])
        elif dir_mode == "long":
            lo = max(0, r - LAG - dir_window)
            with np.errstate(all="ignore"):
                direction = np.sign(np.nanmean(ic_np[lo: r - LAG], axis=0)[top])
        else:
            raise ValueError(f"unknown dir_mode: {dir_mode!r}")
        # 历史不足或无 IC → 方向未知，退回 trailing 符号
        bad = ~np.isfinite(direction) | (direction == 0)
        if bad.any():
            direction = np.where(bad, np.sign(mean_ic[top]), direction)
        schedule[ic_dates[r]] = ([facs[i] for i in top], direction * mag / den)
    return facs, ic_dates, schedule


def run(w: int, k: int, l: int, offset: int, smooth: int, force: bool = False,
        regime_ma: int = 0, regime_min_off: int = 1,
        dir_mode: str = "trailing", dir_window: int = 500,
        ic_regime: str = "all", bear_ma: int = 120, veto_q: float = 0.0,
        fin_tilt: float = 0.0, rebal: int = REBAL) -> int:
    out = score_path(w, k, l, offset, smooth, regime_ma, regime_min_off,
                     dir_mode, dir_window, ic_regime, bear_ma, veto_q, fin_tilt, rebal)
    need_cols = {"date", "symbol", "score", "rank"}
    if regime_ma > 0:
        need_cols.add("gate")   # 带闸门的产物必须有 gate 列，否则视为旧缓存
    if out.exists() and not force:
        cols = set(pl.scan_parquet(out).collect_schema().names())
        miss = need_cols - cols
        meta = out.with_suffix(".meta.json")
        lag_ok = True
        if meta.exists():
            try:
                m = json.loads(meta.read_text())
                # regime 参数必须一致，否则"带闸门的缓存"会被"无闸门请求"复用
                lag_ok = (m.get("lag") == LAG
                          and m.get("regime_ma", 0) == regime_ma
                          and m.get("regime_min_off", 1) == regime_min_off
                          and m.get("dir_mode", "trailing") == dir_mode
                          and m.get("ic_regime", "all") == ic_regime
                          and float(m.get("veto_q", 0.0)) == float(veto_q)
                          and float(m.get("fin_tilt", 0.0)) == float(fin_tilt)
                          and int(m.get("rebal", REBAL)) == int(rebal))
            except Exception:  # noqa: BLE001
                lag_ok = False
        if not miss and lag_ok:
            log(f"[stage2] 已存在且契约完整, 跳过: {out.name}  (--force 可重算)")
            return 0
        why = f"缺列 {sorted(miss)}" if miss else "LAG 与当前契约不符"
        log(f"[stage2] 已有文件不可用（{why}）→ 重建")
    ic_file = RES / f"ic_matrix_w{w}_433.parquet"
    if not ic_file.exists():
        log(f"[stage2] 缺少 IC 矩阵 {ic_file.name}，请先跑 stage1 --w {w}")
        return 2
    if k > l and l > 0:
        pass  # L<K 由调用方保证；此处不强制，允许 L>=K 的实验

    ic = pl.read_parquet(ic_file).sort("date")
    _mask = None
    if ic_regime == "bear":
        _mask = market_bear_mask(ic["date"].cast(pl.Utf8).to_list(), w, bear_ma)
        log(f"[stage2] 熊市条件化选因子: 熊市日 {int(_mask.sum())}/{len(_mask)} "
            f"(nav < MA{bear_ma})")
    facs, ic_dates, schedule = build_schedule(ic, k, l, offset, dir_mode, dir_window,
                                              _mask, rebal=rebal)
    log(f"[stage2] W={w} K={k} L={l} off={offset} smooth={smooth} rebal={rebal} "
        f"因子 {len(facs)} 调仓期 {len(schedule)}")
    if not schedule:
        log("[stage2] 无有效调仓期（暖机不足 L+LAG）")
        return 3

    panel = RES / f"panel_w{w}"
    sched_dates = sorted(schedule)
    last_pick = None
    si_global = 0
    out_frames: list[pl.DataFrame] = []
    bars_seen: dict[str, int] = {}
    mkt_rows: list[pl.DataFrame] = []

    for year in range(2019, 2027):
        p = panel / f"{year}.parquet"
        if not p.exists():
            continue
        df = pl.read_parquet(p, columns=["symbol", "date", "close", "amount", *facs])
        df = df.with_columns(pl.col("date").cast(pl.Utf8)).sort(["symbol", "date"])
        if regime_ma > 0:
            mkt_rows.append(
                df.select(["symbol", "date", "close"])
                  .with_columns((pl.col("close") / pl.col("close").shift(1).over("symbol")
                                 - 1).alias("r"))
                  .drop_nulls("r").group_by("date").agg(pl.col("r").mean().alias("mkt_ret")))
        df = df.with_columns(pl.int_range(pl.len()).over("symbol").alias("_bar_local"))
        if bars_seen:
            df = df.with_columns(
                pl.col("symbol").replace_strict(bars_seen, default=0).alias("_bar_prev"))
            df = df.with_columns((pl.col("_bar_local") + pl.col("_bar_prev")).alias("_bar"))
        else:
            df = df.with_columns(pl.col("_bar_local").alias("_bar"))
        all_dates = sorted(df["date"].unique().to_list())

        assignments = []
        si = si_global
        for d in all_dates:
            while si < len(sched_dates) and sched_dates[si] <= d:
                last_pick = schedule[sched_dates[si]]
                si += 1
            if last_pick is None:
                continue
            assignments.append((d, last_pick[0], last_pick[1]))
        si_global = si
        if not assignments:
            log(f"  [{year}] 暖机未完成, 跳过")
            continue

        need = sorted({f for _, fs, _ in assignments for f in fs})
        ranked = df.select(["symbol", "date", "close", "amount", "_bar", *need]).with_columns([
            (pl.col(c).rank().over("date") / pl.col(c).count().over("date")).alias(c)
            for c in need])

        rows = []
        for d, fs, ww0 in assignments:
            sub = ranked.filter(pl.col("date") == d)
            if sub.height == 0:
                continue
            mat = sub.select(fs).to_numpy().astype(np.float64)
            ww = np.array([ww0[fs.index(f)] for f in fs])
            mat = np.where(np.isfinite(mat), mat, 0.5)
            tradeable = (
                (sub["close"] >= PRICE_MIN) & (sub["close"] <= PRICE_MAX)
                & (sub["amount"] >= AMOUNT_MIN) & (sub["_bar"] >= NEW_DAYS))
            rows.append(pl.DataFrame({
                "date": [d] * sub.height,
                "symbol": sub["symbol"],
                "score": mat @ ww,
                "tradeable": tradeable}))
        if rows:
            y = pl.concat(rows)
            y = y.with_columns(
                pl.when(pl.col("tradeable")).then(pl.col("score")).otherwise(None).alias("score"))
            if smooth > 1:
                y = y.sort(["symbol", "date"]).with_columns(
                    pl.col("score").forward_fill().over("symbol").alias("_sf"))
                y = y.with_columns(
                    pl.col("_sf").rolling_mean(smooth, min_samples=1).over("symbol").alias("_sm"))
                y = y.with_columns(
                    pl.when(pl.col("score").is_not_null()).then(pl.col("_sm"))
                    .otherwise(None).alias("score"))
                y = y.drop(["_sf", "_sm"])
            y = y.with_columns(
                pl.col("score").rank("ordinal", descending=True)
                .over("date").cast(pl.Float64).alias("rank"))
            y = y.drop(["tradeable"])
            out_frames.append(y)

        per_sym = df.group_by("symbol").agg(pl.col("_bar").max().alias("_n"))
        for r in per_sym.iter_rows(named=True):
            bars_seen[r["symbol"]] = int(r["_n"]) + 1
        log(f"  [{year}] {len(rows)} 日 / {sum(len(r) for r in rows):,} 行 / 因子并集 {len(need)}")

    if not out_frames:
        log("[stage2] 没有产出")
        return 3
    out_df = pl.concat(out_frames).sort(["date", "symbol"])

    # 财务小权重倾斜：必须在 forward_fill 之前，且要重算 rank 保持与 score 反序一致。
    if fin_tilt > 0:
        out_df = apply_fin_tilt(out_df, fin_tilt)
        out_df = out_df.with_columns(
            pl.col("score").rank(method="ordinal", descending=True).over("date").alias("rank"))

    out_df = out_df.sort(["symbol", "date"]).with_columns(
        pl.col("rank").forward_fill().over("symbol")).sort(["date", "symbol"])

    # 财务否决闸：必须在 forward_fill 之后（否则 rank 会被补回）。
    if veto_q > 0:
        out_df = apply_financial_veto(out_df, veto_q)

    # regime 闸门：必须在 forward_fill 之后应用，否则会被补回历史 rank。
    # 关闭日 → score=null（不进候选）+ rank=1e9（触发退出，强制清仓）。
    if regime_ma > 0 and mkt_rows:
        mkt = pl.concat(mkt_rows).sort("date")
        mkt = mkt.with_columns((1 + pl.col("mkt_ret")).cum_prod().alias("nav"))
        mkt = mkt.with_columns(
            (pl.col("nav") > pl.col("nav").rolling_mean(regime_ma).shift(1)).alias("_raw"))
        if regime_min_off > 1:
            # 迟滞：必须连续 regime_min_off 天关闭才真正停机；一旦满足开启条件立即恢复。
            # 否则 1~3 天的短坑会触发"清仓 → 次日买回"的纯磨损
            # （实测 s2324 中位关闭长度仅 1 天，中位持仓从 9 天塌到 4 天）。
            n = regime_min_off
            mkt = mkt.with_columns(
                (pl.col("_raw").cast(pl.Int8).fill_null(1) == 0).cast(pl.Int8).alias("_off"),
                (pl.col("_raw").cast(pl.Int8).fill_null(1) == 1).cast(pl.Int8).alias("_up"))
            mkt = mkt.with_columns(
                (pl.col("_off").rolling_sum(n, min_samples=n) == n).alias("_sust_off"),
                (pl.col("_up").rolling_sum(n, min_samples=n) == n).alias("_sust_on"))
            mkt = mkt.with_columns(
                pl.when(pl.col("_sust_off")).then(pl.lit(0))
                  .when(pl.col("_sust_on")).then(pl.lit(1))
                  .otherwise(None).cast(pl.Int8).alias("_st"))
            mkt = mkt.with_columns(
                pl.col("_st").forward_fill().fill_null(1).alias("_on_b"))
            mkt = mkt.with_columns((pl.col("_on_b") == 1).alias("_on")).drop(
                ["_off", "_up", "_sust_off", "_sust_on", "_st", "_on_b"])
        else:
            mkt = mkt.with_columns(pl.col("_raw").alias("_on"))
        n_off = mkt.filter(~pl.col("_on").fill_null(False)).height
        log(f"[stage2] regime 闸门 nav>MA{regime_ma} 连续{regime_min_off}天: "
            f"{n_off}/{mkt.height} 天关闭 ({n_off / mkt.height * 100:.1f}%)")
        out_df = out_df.join(mkt.select(["date", "_on"]), on="date", how="left")
        # 方案 B：只输出 gate 列，不动 score/rank。
        # 入场条件 AND gate>=1 → 闸门关闭日不新建仓；已有持仓照常按 rank>M 退出，
        # 不再强制清仓。这样避免"清仓 → 一次性买满 M 只"触发引擎的
        # 单票上限 equity/max_positions，把排名加权抹平成 1/M 等权。
        out_df = out_df.with_columns(
            pl.when(pl.col("_on").fill_null(False)).then(1.0)
              .otherwise(0.0).alias("gate")).drop("_on")
    out.parent.mkdir(parents=True, exist_ok=True)
    out_df.write_parquet(out)
    # 溯源 sidecar：记录生成参数与因果契约版本。
    # 没有它就无法区分"本流水线产物"与"旧脚本遗留文件"——
    # 曾因此把缺 rank 列的旧文件当成有效缓存，导致 stage3 崩溃。
    out.with_suffix(".meta.json").write_text(json.dumps({
        "w": w, "k": k, "l": l, "offset": offset, "smooth": smooth,
        "regime_ma": regime_ma,
        "regime_min_off": regime_min_off,
        "dir_mode": dir_mode, "dir_window": dir_window,
        "ic_regime": ic_regime, "bear_ma": bear_ma, "veto_q": veto_q,
        "fin_tilt": fin_tilt,
        "lag": LAG, "rebal": rebal, "rows": out_df.height,
        "days": out_df["date"].n_unique(),
        "built_at": datetime.now().isoformat(timespec="seconds"),
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    log(f"[stage2] {out_df.height:,} 行 / {out_df['date'].n_unique()} 日 -> {out.name}")
    log(f"[stage2] 单日股票中位={int(out_df.group_by('date').len()['len'].median())} "
        f"rank空值={out_df['rank'].null_count():,}（应为从未可交易的股票）")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Stage2: 滚动IC选因子 → score/rank")
    ap.add_argument("--w", type=int, required=True, choices=[20, 60, 120, 250])
    ap.add_argument("--k", type=int, required=True)
    ap.add_argument("--l", type=int, required=True)
    ap.add_argument("--offset", type=int, default=0)
    ap.add_argument("--smooth", type=int, default=1)
    ap.add_argument("--regime-ma", type=int, default=0,
                    help="市场 regime 闸门：等权净值 > MA(regime_ma) 才允许持仓；0=关闭")
    ap.add_argument("--regime-min-off", type=int, default=1,
                    help="迟滞：连续关闭 N 天才真正停机（1=无迟滞，短坑会造成清仓磨损）")
    ap.add_argument("--dir-mode", default="trailing",
                    choices=["trailing", "expand", "long"],
                    help="因子方向估计：trailing=用当期滚动窗口 IC 符号（已被证伪，"
                         "IC 方向 lag20 自相关为负）；expand=用决策日之前全部历史；"
                         "long=用长窗口 dir_window")
    ap.add_argument("--dir-window", type=int, default=500,
                    help="dir-mode=long 时的方向估计窗口（交易日）")
    ap.add_argument("--ic-regime", default="all", choices=["all", "bear"],
                    help="因子选择的数据范围：all=全期 IC（默认）；"
                         "bear=决策日为熊市时只用窗口内熊市日估因子")
    ap.add_argument("--bear-ma", type=int, default=120,
                    help="熊市定义：等权净值 < MA(N)")
    ap.add_argument("--veto-fin-q", type=float, default=0.0,
                    help="财务否决闸：财务综合分落在截面后 Q（如 0.2）的股票剔除")
    ap.add_argument("--fin-tilt", type=float, default=0.0,
                    help="财务小权重倾斜（0-0.3）：score=(1-w)*原分+w*反向财务分")
    ap.add_argument("--rebal", type=int, default=REBAL,
                    help=f"调仓间隔（交易日，默认 {REBAL}）；决定 score 刷新频率")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    return run(a.w, a.k, a.l, a.offset, a.smooth, a.force, a.regime_ma,
               a.regime_min_off, a.dir_mode, a.dir_window, a.ic_regime,
               a.bear_ma, a.veto_fin_q, a.fin_tilt, a.rebal)


if __name__ == "__main__":
    sys.exit(main())
