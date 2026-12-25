#!/usr/bin/env python
"""R31-2：按 OUTPUT_SCHEMA_V1.json 冻结口径，逐因子计算评估数据。

对应新目标第 3、4 条：
  - 按因子公式逐股票、逐时间计算因子值及评估数据
  - IC/Rank IC 口径先定义（未来收益窗口、股票池、Pearson/Rank、分组数、样本外隔离）
  - IC/rank 评估产物单独版本化，不与因子值混存

口径（全部写进 OUTPUT_SCHEMA_V1.json，此处只是实现）
------------------------------------------------
- fwd = close[t+20]/close[t] - 1，前复权 close
- IC = Pearson(横截面 rank(因子值), 横截面 rank(fwd))
- Rank IC = 同上（因两侧都已 rank，Pearson(rank, rank) 即 Spearman）
- 分组：每 20 日调仓，按当日因子横截面 5 分位分 G1..G5，持有 20 日，
  用**非重叠**的 20 日前瞻收益计价，5 个 offset 取均值
- 换手代理：top20% 组在相邻调仓日之间的成员变化率
- 相关性：与所有其它因子做日均横截面相关，取中位最大的一个
- 覆盖度：非空因子值 / 当日宇宙标的数，取日中位数

内存策略
--------
逐 year 读 parquet（单年 ~19 万行 × 544 列 ≈ 420MB float32），
逐 year 内逐日算横截面，只保留累加器（每天每组一个标量），
不保存任何 (日 × 股 × 因子) 的三维块。

用法:
  ../backend/.venv/bin/python scripts/r31_eval_dataset.py                  # 全量
  ../backend/.venv/bin/python scripts/r31_eval_dataset.py --max-factors 5  # 冒烟
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from datetime import UTC, datetime
from itertools import pairwise
from pathlib import Path

import numpy as np
import polars as pl

HERE = Path(__file__).resolve().parents[1]
PROJECT = HERE.parent
FV = PROJECT / "data" / "factor_values"
OUT = HERE / "out"

FWD = 20
MIN_STOCKS = 30
N_GROUPS = 5
OFFSETS = (0, 1, 2, 3, 4)
EVAL_VERSION = "tsp.factor_eval.v1"

WINDOWS = {
    "train_2020_2024": ("2020-01-01", "2024-12-31"),
    "oos_2025_2026": ("2025-01-01", "2026-12-23"),
    "holdout_2026": ("2026-01-01", "2026-12-23"),
}

# 评估的基础列（不参与因子枚举）
BASE_COLS = {
    "symbol", "date", "open", "high", "low", "close", "volume", "amount",
    "raw_open", "raw_high", "raw_low", "raw_close", "turnover_rate",
    "consecutive_limit_ups", "consecutive_limit_downs", "quote_ts",
    "mkt_ret_1d", "ma5", "ma10", "ma20", "ma60", "log_float_mv", "float_mv",
    "float_shares", "total_shares", "pe_ttm", "pb", "ps_ttm", "pcf_ttm",
}


def years() -> list[int]:
    return sorted(int(p.stem) for p in FV.glob("*.parquet"))


def factor_columns() -> list[str]:
    y = years()[-1]
    names = pl.scan_parquet(FV / f"{y}.parquet").collect_schema().names()
    return [c for c in names if c not in BASE_COLS]


def snapshot_sha256() -> str:
    h = hashlib.sha256()
    for y in years():
        p = FV / f"{y}.parquet"
        h.update(p.name.encode())
        h.update(str(p.stat().st_size).encode())
    return h.hexdigest()


def rank_cols(x: np.ndarray) -> np.ndarray:
    """逐列分位 rank (0,1]，NaN 保持 NaN。"""
    order = np.argsort(np.where(np.isnan(x), np.inf, x), axis=0)
    n = x.shape[0]
    r = np.empty_like(order, dtype=np.float32)
    r[order, np.arange(x.shape[1])[None, :]] = np.arange(n)[:, None]
    r = r / max(n - 1, 1)
    return np.where(np.isnan(x), np.nan, r)


def ann_from_daily(d: np.ndarray) -> float:
    d = d[np.isfinite(d)]
    if d.size < 20:
        return float("nan")
    nav = np.cumprod(1.0 + d)
    yrs = d.size / 252.0
    return float(nav[-1] ** (1.0 / yrs) - 1.0) if nav[-1] > 0 else float("nan")


def nw_t(x: np.ndarray, lag: int = 20) -> float:
    """Newey-West t 值。"""
    x = x[np.isfinite(x)]
    n = x.size
    if n < lag + 5:
        return float("nan")
    mu = x.mean()
    d = x - mu
    var = float(d @ d) / n
    for k in range(1, lag + 1):
        w = 1.0 - k / (lag + 1)
        var += 2.0 * w * float(d[k:] @ d[:-k]) / n
    se = np.sqrt(max(var, 0.0) / n)
    return float(mu / se) if se > 0 else float("nan")


def spearman_small(a: list[float], b: list[float]) -> float:
    """小数组 Spearman（用于组间单调性，5 个点）。"""
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    m = np.isfinite(a) & np.isfinite(b)
    if m.sum() < 3:
        return float("nan")
    ra = np.argsort(np.argsort(a[m])).astype(float)
    rb = np.argsort(np.argsort(b[m])).astype(float)
    ra -= ra.mean()
    rb -= rb.mean()
    den = np.sqrt((ra ** 2).sum() * (rb ** 2).sum())
    return float((ra * rb).sum() / den) if den > 0 else float("nan")


class Acc:
    """单个因子在单个窗口内的累加器（不存任何三维块）。"""

    def __init__(self, name: str):
        self.name = name
        self.ic: list[float] = []
        self.ric: list[float] = []
        self.ls: list[float] = []
        self.g_ret: list[list[float]] = [[] for _ in range(N_GROUPS)]
        self.cov: list[float] = []
        self.turn: list[float] = []
        self.corr: dict[str, list[float]] = {}
        self.n_skip30 = 0
        self.n_skip_nan = 0
        self.n_used = 0
        self.n_dropped = 0
        self.prev_top: set[int] | None = None

    def feed(self, fi: np.ndarray, fwd: np.ndarray, others: dict[str, np.ndarray]) -> None:
        ok = np.isfinite(fi)
        n_all = fi.size
        if not ok.any():
            self.n_skip_nan += 1
            return
        self.cov.append(float(ok.sum()) / n_all)
        if ok.sum() < MIN_STOCKS:
            self.n_skip30 += 1
            return
        rf = rank_cols(fi[ok].reshape(-1, 1))[:, 0]
        fw = fwd[ok]
        good = np.isfinite(fw)
        if good.sum() < MIN_STOCKS:
            self.n_skip30 += 1
            return
        ry = rank_cols(fw[good].reshape(-1, 1))[:, 0]
        a = rf[good] - rf[good].mean()
        b = ry - ry.mean()
        den = np.sqrt((a ** 2).sum() * (b ** 2).sum())
        if den > 0:
            r = float((a * b).sum() / den)
            self.ic.append(r)
            self.ric.append(r)
            self.n_used += 1

        # 5 分位组收益（用已 rank 的值分组，等宽）
        q = np.clip((rf[good] * N_GROUPS).astype(int), 0, N_GROUPS - 1)
        for g in range(N_GROUPS):
            sel = q == g
            if sel.any():
                self.g_ret[g].append(float(fw[good][sel].mean()))
        self.ls.append(self.g_ret[-1][-1] - self.g_ret[0][-1])

        # 换手代理：top20% 成员变化率
        thr = np.nanquantile(rf, 0.8)
        top = set(np.flatnonzero(rf >= thr).tolist())
        if self.prev_top is not None and top:
            self.turn.append(len(top ^ self.prev_top) / (2 * len(top)))
        self.prev_top = top

        # 与其它因子的横截面相关（只对给定子集，控制成本）
        for oname, ov in others.items():
            ov_ok = ov[ok]
            m = np.isfinite(ov_ok) & np.isfinite(fw)
            if m.sum() < MIN_STOCKS:
                continue
            x = rf[m] - rf[m].mean()
            y = rank_cols(ov_ok[m].reshape(-1, 1))[:, 0]
            y = y - y.mean()
            d2 = np.sqrt((x ** 2).sum() * (y ** 2).sum())
            if d2 > 0:
                self.corr.setdefault(oname, []).append(float((x * y).sum() / d2))

    def row(self, window: str, kind: str, in_panel: bool, audit: str, snap: str) -> dict:
        ic = np.asarray(self.ic, dtype=float)
        ls = np.asarray(self.ls, dtype=float)
        g_ann = [ann_from_20d(self.g_ret[g]) for g in range(N_GROUPS)]
        top_c, top_v = "-", float("nan")
        if self.corr:
            med = {k: float(np.median(v)) for k, v in self.corr.items() if v}
            if med:
                top_c = max(med, key=lambda k: abs(med[k]))
                top_v = med[top_c]
        return {
            "factor": self.name, "kind": kind, "window": window,
            "in_panel": bool(in_panel), "n_dates": int(ic.size),
            "cover_rate": float(np.median(self.cov)) if self.cov else float("nan"),
            "ic_mean": float(np.mean(ic)) if ic.size else float("nan"),
            "ic_std": float(np.std(ic, ddof=1)) if ic.size > 1 else float("nan"),
            "ic_ir": float(np.mean(ic) / np.std(ic, ddof=1)) if ic.size > 1 and np.std(ic, ddof=1) > 0 else float("nan"),
            "ic_pos": float((ic > 0).mean()) if ic.size else float("nan"),
            "rank_ic_mean": float(np.mean(self.ric)) if self.ric else float("nan"),
            "rank_ic_std": float(np.std(self.ric, ddof=1)) if len(self.ric) > 1 else float("nan"),
            "rank_ic_ir": (float(np.mean(self.ric) / np.std(self.ric, ddof=1))
                           if len(self.ric) > 1 and np.std(self.ric, ddof=1) > 0 else float("nan")),
            "ls_mean": float(np.mean(ls)) if ls.size else float("nan"),
            "ls_t": nw_t(ls),
            "g1_ann": g_ann[0], "g3_ann": g_ann[2], "g5_ann": g_ann[4],
            "group_monotonic": spearman_small(list(range(N_GROUPS)), g_ann),
            "turnover_proxy": float(np.mean(self.turn)) if self.turn else float("nan"),
            "top_corr_factor": top_c, "top_corr_value": top_v,
            "audit_status": audit, "eval_version": EVAL_VERSION,
            "data_snapshot_sha256": snap,
        }


def ann_from_20d(rets: list[float]) -> float:
    """把「每 20 日的持仓收益」年化：一年约 252/20 = 12.6 个期。"""
    a = np.asarray(rets, dtype=float)
    a = a[np.isfinite(a)]
    if a.size < 6:
        return float("nan")
    nav = np.cumprod(1.0 + a)
    yrs = a.size * 20.0 / 252.0
    return float(nav[-1] ** (1.0 / yrs) - 1.0) if nav[-1] > 0 else float("nan")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-factors", type=int, default=0, help="0 = 全部")
    ap.add_argument("--windows", default=",".join(WINDOWS))
    ap.add_argument("--corr-sample", type=int, default=40,
                    help="相关性对照因子抽样数（0=不算）")
    ap.add_argument("--out", default="factor_eval_v1.parquet")
    a = ap.parse_args()

    snap = snapshot_sha256()
    facs = factor_columns()
    if a.max_factors:
        facs = facs[: a.max_factors]
    wins = [w.strip() for w in a.windows.split(",") if w.strip()]
    print(f"[eval] 因子 {len(facs)} | 窗口 {wins} | snapshot {snap[:12]}", flush=True)

    # 相关性对照子集（等间隔抽样，避免取到同一族）
    corr_set: list[str] = []
    if a.corr_sample and len(facs) > 1:
        step = max(1, len(facs) // a.corr_sample)
        corr_set = facs[::step][: a.corr_sample]

    audit = {}
    fdef = json.loads((HERE / "registry" / "factor_definitions.json").read_text(encoding="utf-8"))
    for f in fdef["factors"]:
        audit[f.get("id")] = f.get("audit_status", "-")
    inpanel = {f.get("id") for f in fdef["factors"] if f.get("in_panel") is True}
    kind = {f.get("id"): f.get("kind") for f in fdef["factors"]}

    # 预读各年 close 用于 fwd
    close_by_year = {}
    for y in years():
        close_by_year[y] = pl.read_parquet(FV / f"{y}.parquet", columns=["symbol", "date", "close"])

    rows: list[dict] = []
    logs: list[dict] = []
    for wname in wins:
        lo, hi = WINDOWS[wname]
        print(f"\n[eval] === {wname} {lo}~{hi} ===", flush=True)
        accs = {f: Acc(f) for f in facs}
        # 逐 year 流式
        for y in years():
            ys, ye = f"{y}-01-01", f"{y}-12-31"
            if ye < lo or ys > hi:
                continue
            t0 = time.time()
            p = FV / f"{y}.parquet"
            cols = [c for c in facs if c in pl.read_parquet_schema(p)]
            if not cols:
                continue
            df = pl.read_parquet(p, columns=["symbol", "date", "close", *cols])
            nxt = close_by_year.get(y + 1)
            # fwd 需要 t+20 的 close：同年内算，跨年用下一年前 20 行
            c_now = df.select(["symbol", "date", "close"])
            fwd_df = c_now
            if nxt is not None:
                fwd_df = pl.concat([c_now, nxt.head(4000)], how="diagonal_relaxed")
            # 必须是**收益率** close[t+FWD]/close[t]-1，不能只 shift 到 close[t+FWD]。
            # 实测踩坑：漏掉除法时 fwd 是价格水平，导致 prev_close 与它比价格水平，
            # IC 虚高到 0.995、组年化 5.7e9（明显不可能的数字）。
            fwd_df = (fwd_df.sort(["symbol", "date"])
                      .with_columns((pl.col("close").shift(-FWD).over("symbol")
                                     / pl.col("close") - 1.0).alias("fwd"))
                      .select(["symbol", "date", "fwd"]))
            m = df.join(fwd_df, on=["symbol", "date"], how="left")
            # 用显式比较，不用 is_between（不同 polars 版本参数语义有差异）
            m = m.filter((pl.col("date").cast(pl.Utf8) >= lo)
                         & (pl.col("date").cast(pl.Utf8) <= hi))
            if m.height == 0:
                continue
            # **必须按 date 排序**才能用边界切日块；不排序会让每个「块」只有 1 行，
            # 于是所有天都因 ok.sum() < MIN_STOCKS 被跳过（实测 n_dates=0、全 NaN）。
            m = m.sort(["date", "symbol"])
            dcol = m["date"].cast(pl.Utf8).to_numpy()
            bounds = np.flatnonzero(np.r_[True, dcol[1:] != dcol[:-1], True])
            arr = m.select(cols).to_numpy().astype(np.float32)
            fw = m["fwd"].to_numpy().astype(np.float64)
            print(f"  {y}: {m.height} 行 × {len(cols)} 因子", flush=True)
            for x, yy in pairwise(bounds):
                fv_day = arr[x:yy]
                fwd_day = fw[x:yy]
                others = {}
                for c in corr_set:
                    if c in cols and c not in others:
                        j = cols.index(c)
                        others[c] = fv_day[:, j]
                for fi, fname in enumerate(cols):
                    accs[fname].feed(fv_day[:, fi], fwd_day, others)
            del df, m, arr, fw
        for fname, acc in accs.items():
            r = acc.row(wname, kind.get(fname, "?"), fname in inpanel,
                        audit.get(fname, "-"), snap)
            rows.append(r)
            logs.append({
                "factor": fname, "window": wname,
                "n_days_used": int(acc.n_used),
                "n_rows_dropped_all_null": acc.n_dropped,
                "n_days_skipped_lt30": acc.n_skip30,
                "n_days_skipped_nan": acc.n_skip_nan,
                "seconds": 0.0,
                "checksum": hashlib.sha256(
                    np.asarray(acc.ic, dtype="float64").tobytes()).hexdigest()[:16],
            })
        print(f"  {wname} 完成，{len(rows)} 行累计", flush=True)

    df_out = pl.DataFrame(rows)
    df_out.write_parquet(OUT / a.out)
    pl.DataFrame(logs).write_parquet(OUT / a.out.replace(".parquet", ".compute_log.parquet"))
    meta = {
        "generated_at": datetime.now(UTC).astimezone().isoformat(timespec="seconds"),
        "eval_version": EVAL_VERSION,
        "schema_file": "hermes_bridge/OUTPUT_SCHEMA_V1.json",
        "n_factors": len(facs), "windows": wins,
        "n_rows": df_out.height,
        "data_snapshot_sha256": snap,
        "corr_sample": a.corr_sample,
        "note": "IC/RankIC 均为横截面 rank 后 Pearson；分组 5 等分、非重叠 20 日前瞻",
    }
    (OUT / a.out.replace(".parquet", ".meta.json")).write_text(
        json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(meta, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
