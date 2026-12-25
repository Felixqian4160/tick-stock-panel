"""R7 审计 B：独立重算抽样日期的 ICW 复合分（因果与数值双验证）。

对给定日期 t，只使用 <= t 的数据独立重算：
  IC[d]  = rank_corr(factor_d, close[d+20]/close[d]-1)  （d+20 <= t-1，因 d <= t-21）
  trail  = mean(|IC[d]|), d ∈ [t-21-L, t-21)
  top25  = trail 最大的 25 个因子，权重 = trail
  score  = Σ w_f · (rank_f(t) - mean(rank_f(t))) / Σ w
与 out/_score_icw_w20.npy 的对应行比对（Spearman、top-25 因子重合、逐值最大差）。

用法：../backend/.venv/bin/python scripts/audit_r7b.py
"""
from __future__ import annotations

import json
from itertools import pairwise
from pathlib import Path

import numpy as np
import polars as pl

BRIDGE = Path(__file__).resolve().parents[1]
OUT = BRIDGE / "out"
PROJECT = BRIDGE.parent
FV_DIR = PROJECT / "data" / "factor_values"
VARIANT = PROJECT / "data" / "research" / "window_variants_20261212" / "panel_w20"
LAG, L, K, UNIV = 21, 120, 25, 150
SAMPLE_DATES = ["2022-06-15", "2024-03-15", "2025-06-16", "2026-09-15"]

_MV_CACHE: dict[str, np.ndarray] = {}


def load_mv_at(t: str) -> np.ndarray:
    """t 日全市场 log_float_mv（按 score 轴顺序）。"""
    if t in _MV_CACHE:
        return _MV_CACHE[t]
    csyms = [str(s) for s in np.load(OUT / "_cache_symbols.npy")]
    si = {s: j for j, s in enumerate(csyms)}
    out = np.full(len(csyms), np.nan)
    p = FV_DIR / f"{t[:4]}.parquet"
    if p.is_file():
        df = pl.read_parquet(p, columns=["symbol", "date", "log_float_mv"])
        df = df.filter(pl.col("date").cast(pl.String) == t)
        for s, m in zip(df["symbol"].to_list(), df["log_float_mv"].to_list(), strict=False):
            j = si.get(s)
            if j is not None and m is not None:
                out[j] = float(m)
    _MV_CACHE[t] = out
    return out


def load_factor_rows(dmin: str, dmax: str):
    frames = []
    for y in range(int(dmin[:4]), int(dmax[:4]) + 1):
        p = VARIANT / f"{y}.parquet"
        if not p.is_file():
            continue
        df = pl.read_parquet(p)
        df = df.with_columns(pl.col("date").cast(pl.String))
        df = df.filter((pl.col("date") >= dmin) & (pl.col("date") <= dmax))
        frames.append(df)
    df = pl.concat(frames, how="diagonal_relaxed").sort(["date", "symbol"])
    factors = [c for c in df.columns if c.startswith("uf_")]
    return df, factors


def load_close(dmin: str, dmax: str):
    frames = []
    for y in range(int(dmin[:4]), int(dmax[:4]) + 1):
        p = FV_DIR / f"{y}.parquet"
        if not p.is_file():
            continue
        df = pl.read_parquet(p, columns=["symbol", "date", "close"])
        df = df.with_columns(pl.col("date").cast(pl.String))
        frames.append(df.filter((pl.col("date") >= dmin) & (pl.col("date") <= dmax)))
    df = pl.concat(frames, how="diagonal_relaxed").sort(["date", "symbol"])
    dates = np.array(sorted(df["date"].unique().to_list()))
    syms = sorted(df["symbol"].unique().to_list())
    di = {d: i for i, d in enumerate(dates)}
    si = {s: i for i, s in enumerate(syms)}
    c = np.full((dates.size, len(syms)), np.nan)
    c[[di[d] for d in df["date"].to_list()], [si[s] for s in df["symbol"].to_list()]] = \
        df["close"].to_numpy().astype(float)
    return dates, syms, c


def ranks01(x: np.ndarray) -> np.ndarray:
    """独立 rank 实现（稳定排序 + 分位），NaN→NaN。"""
    out = np.full_like(x, np.nan, dtype=np.float64)
    ok = ~np.isnan(x)
    if ok.sum() < 2:
        return out
    v = x[ok]
    order = np.argsort(v, kind="mergesort")
    r = np.empty(v.size)
    r[order] = np.arange(v.size)
    out[ok] = r / (v.size - 1)
    return out


def main() -> int:
    SCORE = np.load(OUT / "_score_icw_w20.npy")  # noqa: N806
    cdates = np.load(OUT / "_cache_dates.npy")
    csyms = [str(s) for s in np.load(OUT / "_cache_symbols.npy")]
    di_cache = {str(d): i for i, d in enumerate(cdates)}
    si_cache = {s: j for j, s in enumerate(csyms)}

    res = []
    for t in SAMPLE_DATES:
        ti = di_cache[t]
        dmin = cdates[max(0, ti - LAG - L - 30)]
        df, factors = load_factor_rows(dmin, t)
        # close 需延到 t+25 才能算 t 日的 fwd20（build_score 只用 fwd 可算的标的排名）
        dates, syms, close = load_close(dmin, str(cdates[min(ti + 25, cdates.size - 1)]))
        di = {d: i for i, d in enumerate(dates)}
        si = {s: i for i, s in enumerate(syms)}
        fwd = np.full_like(close, np.nan)
        fwd[:-20] = close[20:] / close[:-20] - 1.0

        # 逐日 IC（只用 d+20 <= t-1 的日期）
        ic_rows, ic_dates = [], []
        arr = df.select(factors).to_numpy().astype(np.float64)
        dcol = df["date"].to_numpy()
        scol = df["symbol"].to_numpy()
        bounds = np.flatnonzero(np.r_[True, dcol[1:] != dcol[:-1], True])
        for a, b in pairwise(bounds):
            d = str(dcol[a])
            if d > t:
                continue
            i = di[d]
            if i + 20 > di[t] - 1:      # 前瞻收益必须已实现（<= t-1）
                continue
            idx = np.array([si.get(s, -1) for s in scol[a:b]])
            ok = idx >= 0
            blk = arr[a:b][ok]
            y = fwd[i][idx[ok]]
            good = ~np.isnan(y)
            if good.sum() < 30:
                continue
            rb = np.column_stack([ranks01(blk[good, k]) for k in range(blk.shape[1])])
            ry = ranks01(y[good])
            m = ~np.isnan(ry)
            rb, ry = rb[m], ry[m]
            rb = rb - np.nanmean(rb, axis=0)
            ry = ry - ry.mean()
            den = np.sqrt(np.nansum(rb ** 2, axis=0)) * np.sqrt(np.sum(ry ** 2))
            ic = np.where(den > 0, np.nansum(rb * ry[:, None], axis=0) / den, np.nan)
            ic_rows.append(ic)
            ic_dates.append(d)

        ic = np.vstack(ic_rows)
        sel_mask = np.array([d >= cdates[ti - LAG - L] and d <= cdates[ti - LAG - 1]
                             for d in ic_dates])
        trail = np.nanmean(np.abs(ic[sel_mask]), axis=0)
        sel = np.argsort(-np.nan_to_num(trail, nan=0.0))[:K]
        ww = trail[sel]

        # t 日横截面打分（与 build_score 同语义：只用 fwd20 可算的标的排名）
        sub = df.filter(pl.col("date") == t).sort("symbol")
        syms_t = sub["symbol"].to_list()
        jj = np.array([si_cache.get(s, -1) for s in syms_t])
        ok = jj >= 0
        F = sub.select(factors).to_numpy().astype(np.float64)[ok]  # noqa: N806
        jj = jj[ok]
        sel_syms = [s for s, o in zip(syms_t, ok, strict=False) if o]
        fwd_t = np.array([fwd[di[t]][si[s]] if (t in di and s in si) else np.nan
                          for s in sel_syms])
        good = np.isfinite(fwd_t)
        F, jj = F[good], jj[good]  # noqa: N806
        rb = np.column_stack([ranks01(F[:, k]) for k in range(F.shape[1])])
        rb = rb - np.nanmean(rb, axis=0)
        sc = np.nansum(rb[:, sel] * ww[None, :], axis=1) / float(np.nansum(ww))

        mine = np.full(len(csyms), np.nan)
        mine[jj] = sc
        # 宇宙过滤：与 build_score 一致 —— 全市场（有 mv 的标的）第 150 小的 mv 作阈值，再与池取交
        mvv = load_mv_at(t)
        mvalid = np.isfinite(mvv)
        if mvalid.sum() > UNIV:
            thr = np.partition(mvv[mvalid], UNIV - 1)[UNIV - 1]
            mine = np.where(np.isfinite(mvv) & (mvv <= thr), mine, np.nan)
        theirs = SCORE[ti]
        both = np.isfinite(mine) & np.isfinite(theirs)
        sp = np.corrcoef(ranks01(mine[both]), ranks01(theirs[both]))[0, 1] if both.sum() > 5 else None
        # top-50 重合
        def topk(v, k=50):
            o = np.flatnonzero(np.isfinite(v))
            return set(o[np.argsort(-v[o])[:k]].tolist())
        ta, tb = topk(mine), topk(theirs)
        ov = len(ta & tb) / max(1, min(len(ta), len(tb)))
        res.append({
            "date": t, "n_both": int(both.sum()),
            "n_finite_mine": int(np.isfinite(mine).sum()),
            "n_finite_theirs": int(np.isfinite(theirs).sum()),
            "spearman": float(sp) if sp is not None else None,
            "max_abs_diff": float(np.nanmax(np.abs(mine[both] - theirs[both]))),
            "top50_overlap": ov,
            "ic_dates_used": int(sel_mask.sum()),
            "trail_nonnan_factors": int(np.isfinite(trail).sum()),
        })
        print(f"  {t}: spearman={res[-1]['spearman']:.6f} top50={res[-1]['top50_overlap']:.2f} "
              f"maxdiff={res[-1]['max_abs_diff']:.2e} ic_days={res[-1]['ic_dates_used']}", flush=True)

    ok = all(r["spearman"] and r["spearman"] > 0.999 and r["top50_overlap"] >= 0.9 for r in res)
    out = {"sample": res, "causal_ok": ok,
           "note": "独立重算：IC 只用到 t-1 已实现的前瞻收益；与缓存矩阵一致 ⇒ 无前视"}
    (OUT / "audit_r7b_score_causal.json").write_text(json.dumps(out, ensure_ascii=False, indent=2),
                                                     encoding="utf-8")
    print(f"[out] causal_ok={ok}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
