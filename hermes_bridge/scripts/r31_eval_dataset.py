#!/usr/bin/env python
# ruff: noqa: N803, N806
"""R31-2：按 OUTPUT_SCHEMA_V1.json 冻结口径，逐因子计算评估数据。

对应新目标第 3、4 条：
  - 按因子公式逐股票、逐时间计算因子值及评估数据
  - IC/Rank IC 口径先定义（未来收益窗口、股票池、Pearson/Rank、分组数、样本外隔离）
  - IC/rank 评估产物单独版本化，不与因子值混存

口径（全部写进 OUTPUT_SCHEMA_V1.json，此处只是实现）
------------------------------------------------
- fwd = close[t+20]/close[t] - 1，前复权 close
- IC = Pearson(横截面 rank(因子值), 横截面 rank(fwd))，逐日、最少 30 只
- Rank IC = 同上（两侧都已 rank，Pearson(rank, rank) 即 Spearman）
- 分组：按当日因子横截面 5 分位分 G1..G5，看未来 20 日收益；20 日重叠前瞻
  用 Newey-West(lag=20) 修正 t 值；年化 = (1 + 平均 20 日收益)^(252/20) - 1
- 换手代理：top20% 在相邻交易日的成员变化率（按全局 symbol 索引精确求交）
- 相关性：与抽样对照因子做**精确**成对横截面相关（逐对交集），取中位最大的一个
- 覆盖度：非空因子值 / 当日宇宙标的数，取日中位数

性能（2026-12-25 重写）
----------------------
初版是「逐日 × 逐因子」的 Python 双重循环（544 因子 × ~1900 日 × 40 对照因子），
实测跑 30 分钟仍完不成全量（估约 6 小时），属不可交付状态。现改为：
  - 一日一次 `rank_cols` 处理整块 (股 × 因子) 矩阵
  - IC / 分组收益用掩码求和，向量化到所有因子
  - 成对相关用 6 次矩阵乘（含交集计数）精确求解，只在抽样日计算
口径完全不变，只是把标量循环换成矩阵运算。

用法:
  ../backend/.venv/bin/python scripts/r31_eval_dataset.py                  # 全量
  ../backend/.venv/bin/python scripts/r31_eval_dataset.py --max-factors 5  # 冒烟
"""
from __future__ import annotations

import argparse
import hashlib
import json
import time
import warnings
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
EVAL_VERSION = "tsp.factor_eval.v1"
SCHEMA_REVISION = "1.1"

WINDOWS = {
    "train_2020_2024": ("2020-01-01", "2024-12-31"),
    "oos_2025_2026": ("2025-01-01", "2026-12-23"),
    "holdout_2026": ("2026-01-01", "2026-12-23"),
}

# 非数值列：只用来做键，不参与因子评估
NON_NUMERIC = {"symbol", "date", "quote_ts"}

# 历史教训：初版用「面板列名 - BASE_COLS」枚举因子，结果
#   (a) 18 个已注册因子（close / volume / amount / turnover_rate …）被误当基础列排除，
#   (b) 110 个因子 ID 与面板列名不同（std_close → close），评估产物按列名出，
#       与《因子重构清单》的 544 条 in_panel 对不上。
# 现改为：**按因子字典枚举**，面板列名只作为取值来源（panel_column）。


def years() -> list[int]:
    return sorted(int(p.stem) for p in FV.glob("*.parquet"))


def panel_columns() -> list[str]:
    """面板里所有可评估的数值列（供取值用，不是因子清单）。"""
    y = years()[-1]
    names = pl.scan_parquet(FV / f"{y}.parquet").collect_schema().names()
    return [c for c in names if c not in NON_NUMERIC]


def registry_factors() -> list[dict]:
    """从因子字典取全量条目（762 条）；in_panel 的才有 panel_column。"""
    d = json.loads((HERE / "registry" / "factor_definitions.json").read_text(encoding="utf-8"))
    return d["factors"]


def snapshot_sha256() -> str:
    """数据快照指纹：按文件大小与名称，不读全量内容（17 年全读会拖慢启动）。"""
    h = hashlib.sha256()
    for y in years():
        p = FV / f"{y}.parquet"
        h.update(p.name.encode())
        h.update(str(p.stat().st_size).encode())
    return h.hexdigest()


def rank_cols(x: np.ndarray) -> np.ndarray:
    """逐列分位 rank (0,1]，NaN 保持 NaN。

    分母是**该列自己的有效个数**（cnt-1），不是总行数 n-1。
    用 n-1 时 NaN 行会占掉分母：覆盖率 0.5 时最大 rank 只有 0.5，
    `floor(rank*5)` 只能落到 {0,1,2}，5 个分位组直接退化。
    """
    finite = np.isfinite(x)
    order = np.argsort(np.where(finite, x, np.inf), axis=0, kind="stable")
    n, k = x.shape
    r = np.empty((n, k), dtype=np.float32)
    r[order, np.arange(k)[None, :]] = np.arange(n)[:, None]
    cnt = finite.sum(axis=0)
    denom = np.maximum(cnt - 1, 1).astype(np.float32)
    r = r / denom[None, :]
    return np.where(finite, r, np.nan).astype(np.float32)


def fwd_rank_by_valid(fwd: np.ndarray, valid: np.ndarray) -> np.ndarray:
    """fwd 在**每列各自的 pair-valid 集合**内做横截面 rank（0..1）。

    为什么不能先全局 rank 再取子集：子集里的秩间隔会变（全局秩的间距不同），
    Pearson 依赖间距 → IC 会差 1e-3 量级（实测 old vs new 差 1.14e-3）。
    做法：对 fwd 全局排序一次，再用「到该位置为止有多少个该列有效行」当秩。
    """
    n, k = valid.shape
    good = np.isfinite(fwd)
    ordg = np.argsort(np.where(good, fwd, np.inf), kind="stable")
    vv = valid[ordg]
    cum = np.cumsum(vv, axis=0).astype(np.float32)
    out = np.empty((n, k), dtype=np.float32)
    out[ordg] = cum - 1.0                      # 0-based rank within valid set
    cnt = valid.sum(axis=0)
    denom = np.maximum(cnt - 1, 1).astype(np.float32)
    out = out / denom[None, :]
    return np.where(valid, out, np.nan).astype(np.float32)


def nw_t(x: np.ndarray, lag: int = 20) -> float:
    """Newey-West t 值（重叠前瞻窗口会让朴素 t 虚高，必须用 NW 修正）。"""
    x = np.asarray(x, dtype=float)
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


def ann_from_mean20(m: np.ndarray) -> np.ndarray:
    """平均 20 日收益 → 年化。一年 252/20 = 12.6 个期。"""
    out = np.full(m.shape, np.nan, dtype=float)
    ok = np.isfinite(m)
    out[ok] = np.power(1.0 + m[ok], 252.0 / FWD) - 1.0
    return out


def day_block_metrics(blk: np.ndarray, fwd: np.ndarray) -> dict:
    """一天、所有因子一起算。返回逐因子向量（长度 k）。

    blk: (n_stocks, k) 因子值；fwd: (n_stocks,)
    """
    n, k = blk.shape
    good = np.isfinite(fwd)   # fwd 本身有效（与 factor 是否有效无关）
    R = rank_cols(blk)                       # (n,k) rank，NaN 保留
    valid = np.isfinite(R) & good[:, None]   # (n,k) 参与计算的行
    cnt = valid.sum(axis=0).astype(np.int64)

    cov = np.isfinite(blk).sum(axis=0) / max(n, 1)

    # 逐列：fwd 在该列 pair-valid 集合内的秩（与旧实现逐位一致）
    Yr = fwd_rank_by_valid(fwd, valid)          # (n,k) 0..1，NaN 在 valid 之外

    Rz = np.where(valid, R, np.nan)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        Rm = np.nanmean(Rz, axis=0)
    Rc = np.where(valid, Rz - np.nan_to_num(Rm, nan=0.0), 0.0)

    Ysum = np.nansum(Yr, axis=0)
    with np.errstate(invalid="ignore", divide="ignore"):
        Ym = np.where(cnt > 0, Ysum / np.maximum(cnt, 1), 0.0)
    Yc = np.where(valid, Yr - Ym[None, :], 0.0)

    num = (Rc * Yc).sum(axis=0)
    denA = (Rc * Rc).sum(axis=0)
    denB = (Yc * Yc).sum(axis=0)
    with np.errstate(invalid="ignore", divide="ignore"):
        den = np.sqrt(denA * denB)
        ic = np.where((den > 0) & (cnt >= MIN_STOCKS), num / np.where(den > 0, den, 1.0), np.nan)

    # 5 分组平均 20 日收益
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        qf = np.floor(np.where(valid, R, np.nan) * N_GROUPS)
    q = np.where(valid, np.clip(qf, 0, N_GROUPS - 1), -1)
    fwd_col = np.where(good, fwd, 0.0)
    g_mean = np.full((N_GROUPS, k), np.nan)
    for g in range(N_GROUPS):
        m = valid & (q == g)
        c = m.sum(axis=0)
        s = (np.where(m, fwd_col[:, None], 0.0)).sum(axis=0)
        with np.errstate(invalid="ignore", divide="ignore"):
            g_mean[g] = np.where(c > 0, s / np.maximum(c, 1), np.nan)
    with np.errstate(invalid="ignore"):
        ls = g_mean[N_GROUPS - 1] - g_mean[0]

    # top20% 掩码（换手用），以全局 symbol 索引表示
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        thr = np.nanquantile(R, 0.8, axis=0)
    with np.errstate(invalid="ignore"):
        top = np.where(np.isnan(R) | np.isnan(thr)[None, :], False, thr[None, :] <= R)

    return {"ic": ic, "ls": ls, "g_mean": g_mean, "cov": cov,
            "cnt": cnt, "top": top, "valid": valid, "R": R}


def pair_corr_exact(R: np.ndarray, ref_idx: np.ndarray) -> np.ndarray:
    """精确成对横截面相关：对 (i, ref_j) 只用两者都非空的行。

    把「交集上的和 / 平方和 / 计数」写成矩阵乘，避免逐对循环。
    所有量都放在 (m, k) 索引空间 [j, i]（j = 对照因子，i = 因子），最后转置回 (k, m)：
      N[j,i]  = Σ 1            交集计数        (Mrᵀ M)
      A [j,i] = Σ x_i          因子 i 的交集和  (Mrᵀ Z)
      Aj[j,i] = Σ x_j          对照 j 的交集和  (Zrᵀ M)
      C [j,i] = Σ x_i x_j                      (Zrᵀ Z)
      Bz[j,i] = Σ x_i²                         (Mrᵀ Z²)
      Bz2[j,i]= Σ x_j²                         (M ᵀ Zr²)
    cov = C − A·Aj/N；var_i = Bz − A²/N；var_j = Bz2 − Aj²/N
    """
    M = np.isfinite(R).astype(np.float32)
    Z = np.where(np.isfinite(R), R, 0.0).astype(np.float32)
    Mr = np.ascontiguousarray(M[:, ref_idx])
    Zr = np.ascontiguousarray(Z[:, ref_idx])
    N = Mr.T @ M          # (m,k)
    A = Mr.T @ Z          # (m,k)  Σ x_i
    Aj = Zr.T @ M         # (m,k)  Σ x_j
    C = Zr.T @ Z          # (m,k)  Σ x_i x_j
    Bz = Mr.T @ (Z * Z)   # (m,k)  Σ x_i²
    Bz2 = (Zr * Zr).T @ M  # (m,k) Σ x_j²
    Ns = np.maximum(N, 1.0)
    cov = C - A * Aj / Ns
    var_i = Bz - A * A / Ns
    var_j = Bz2 - Aj * Aj / Ns
    with np.errstate(invalid="ignore", divide="ignore"):
        den = np.sqrt(np.maximum(var_i, 0.0) * np.maximum(var_j, 0.0))
        corr = np.where((den > 1e-9) & (N >= MIN_STOCKS),
                        cov / np.where(den > 1e-9, den, 1.0), np.nan)
    return np.ascontiguousarray(corr.T, dtype=np.float32)   # → (k, m)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-factors", type=int, default=0, help="0 = 全部")
    ap.add_argument("--windows", default=",".join(WINDOWS))
    ap.add_argument("--corr-sample", type=int, default=40, help="相关性对照因子数（0=不算）")
    ap.add_argument("--corr-every", type=int, default=5, help="每 N 个交易日算一次成对相关")
    ap.add_argument("--out", default="factor_eval_v1.parquet")
    a = ap.parse_args()

    snap = snapshot_sha256()
    reg = registry_factors()
    # 字典里的 in_panel 因子 → 实际面板列（std_close → close 这类别名）
    id2col = {f["id"]: (f.get("panel_column") or f["id"]) for f in reg
              if f.get("in_panel") is True}
    pc = panel_columns()
    cols_eval = [c for c in pc if c in set(id2col.values())]
    orphan_cols = [c for c in pc if c not in set(id2col.values())]
    if a.max_factors:
        cols_eval = cols_eval[: a.max_factors]
    wins = [w.strip() for w in a.windows.split(",") if w.strip()]
    print(f"[eval] 字典 in_panel {len(id2col)} → 可评估列 {len(cols_eval)} | "
          f"窗口 {wins} | snapshot {snap[:12]}", flush=True)
    if orphan_cols:
        print(f"  WARN 字典未覆盖的面板列 {len(orphan_cols)} 个: {orphan_cols[:5]}")

    refs: list[str] = []
    if a.corr_sample and len(cols_eval) > 1:
        step = max(1, len(cols_eval) // a.corr_sample)
        refs = cols_eval[::step][: a.corr_sample]
    ref_idx = np.array([cols_eval.index(c) for c in refs], dtype=np.int64)

    audit = {f.get("id"): f.get("audit_status", "-") for f in reg}
    inpanel = {f.get("id") for f in reg if f.get("in_panel") is True}
    kind = {f.get("id"): f.get("kind") for f in reg}
    missed_cols = sorted(set(id2col.values()) - set(pc))

    # 全局 symbol 索引（换手要跨日比较同一标的）
    all_syms: set[str] = set()
    for y in years():
        all_syms.update(pl.scan_parquet(FV / f"{y}.parquet").select("symbol").collect()["symbol"].to_list())
    sym_list = sorted(all_syms)
    sym_idx = {s: i for i, s in enumerate(sym_list)}
    n_sym = len(sym_list)

    close_by_year = {
        y: pl.read_parquet(FV / f"{y}.parquet", columns=["symbol", "date", "close"])
        for y in years()
    }

    rows: list[dict] = []
    logs: list[dict] = []
    for wname in wins:
        lo, hi = WINDOWS[wname]
        print(f"\n[eval] === {wname} {lo}~{hi} ===", flush=True)
        k = len(cols_eval)
        ic_l: list[np.ndarray] = []
        ls_l: list[np.ndarray] = []
        gm_l: list[np.ndarray] = []
        cov_l: list[np.ndarray] = []
        turn_l: list[np.ndarray] = []
        corr_l: list[np.ndarray] = []
        prev_top: np.ndarray | None = None
        day_no = 0
        n_skip30 = np.zeros(k, dtype=np.int64)
        n_skip_nan = np.zeros(k, dtype=np.int64)

        for y in years():
            ys, ye = f"{y}-01-01", f"{y}-12-31"
            if ye < lo or ys > hi:
                continue
            t0 = time.time()
            p = FV / f"{y}.parquet"
            cols = [c for c in cols_eval if c in pl.read_parquet_schema(p)]
            if not cols:
                continue
            # close 既做 fwd 的价格来源、又可能是因子列（std_close → close），
            # 直接拼接会产生重复列名 → polars DuplicateError。这里去重。
            need = list(dict.fromkeys(["symbol", "date", "close", *cols]))
            df = pl.read_parquet(p, columns=need)
            nxt = close_by_year.get(y + 1)
            c_now = df.select(["symbol", "date", "close"])
            fwd_df = c_now
            if nxt is not None:
                fwd_df = pl.concat([c_now, nxt.head(4000)], how="diagonal_relaxed")
            # 必须是**收益率** close[t+FWD]/close[t]-1，不能只 shift 到 close[t+FWD]。
            # 实测踩坑：漏掉除法时 fwd 是价格水平，IC 虚高到 0.995、组年化 5.7e9。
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
            # **必须按 date 排序**才能用边界切日块；不排序会让每个块只有 1 行，
            # 于是所有天都因 cnt < MIN_STOCKS 被跳过（实测 n_dates=0、全 NaN）。
            m = m.sort(["date", "symbol"])
            dcol = m["date"].cast(pl.Utf8).to_numpy()
            bounds = np.flatnonzero(np.r_[True, dcol[1:] != dcol[:-1], True])
            arr = m.select(cols).to_numpy().astype(np.float32)
            fw = m["fwd"].to_numpy().astype(np.float64)
            sid = np.array([sym_idx[s] for s in m["symbol"].to_list()], dtype=np.int64)
            print(f"  {y}: {m.height} 行 × {len(cols)} 因子 ({time.time() - t0:.1f}s 读)", flush=True)

            for x, yy in pairwise(bounds):
                blk = arr[x:yy]
                if blk.shape[1] != k:      # 列缺失年份，跳过（并记账）
                    continue
                r = day_block_metrics(blk, fw[x:yy])
                day_no += 1
                ic_l.append(r["ic"])
                ls_l.append(r["ls"])
                gm_l.append(r["g_mean"])
                cov_l.append(r["cov"])
                n_skip_nan += (~np.isfinite(r["cov"])) | (r["cov"] == 0)
                n_skip30 += np.isnan(r["ic"])

                # 换手：用全局 symbol 索引精确求交
                # np.nonzero 返回 (行, 列)：行=股票位置，列=因子位置，别接反
                cur_top = np.zeros((k, n_sym), dtype=bool)
                ri, ci = np.nonzero(r["top"])
                cur_top[ci, sid[x:yy][ri]] = True
                if prev_top is not None:
                    cur_n = cur_top.sum(axis=1)
                    inter = (cur_top & prev_top).sum(axis=1)
                    with np.errstate(invalid="ignore", divide="ignore"):
                        turn_l.append(np.where(cur_n > 0, 1.0 - inter / np.maximum(cur_n, 1), np.nan))
                prev_top = cur_top

                if ref_idx.size and day_no % a.corr_every == 0:
                    corr_l.append(pair_corr_exact(r["R"], ref_idx))
            del df, m, arr, fw
            print(f"  {y} 完成，累计 {day_no} 日", flush=True)

        # ── 汇总 ──
        IC = np.vstack(ic_l) if ic_l else np.full((0, k), np.nan)
        LS = np.vstack(ls_l) if ls_l else np.full((0, k), np.nan)
        GM = np.stack(gm_l) if gm_l else np.full((0, N_GROUPS, k), np.nan)
        COV = np.vstack(cov_l) if cov_l else np.full((0, k), np.nan)
        TURN = np.vstack(turn_l) if turn_l else np.full((0, k), np.nan)

        top_c = ["-"] * k
        top_v = np.full(k, np.nan)
        if corr_l:
            C = np.stack(corr_l)                       # (days, k, n_ref)
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", RuntimeWarning)
                med = np.nanmedian(C, axis=0)          # (k, n_ref)
            absmed = np.abs(med)
            best = np.nanargmax(np.where(np.isfinite(absmed), absmed, -1.0), axis=1)
            for i in range(k):
                j = int(best[i])
                if np.isfinite(absmed[i, j]) and absmed[i, j] > 0:
                    top_c[i] = refs[j]
                    top_v[i] = float(med[i, j])

        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            g_mean_all = np.nanmean(GM, axis=0)        # (5, k) 平均 20 日收益
        g_ann = ann_from_mean20(g_mean_all)            # (5, k)

        col_idx = {c: j for j, c in enumerate(cols_eval)}
        for fdef_row in reg:
            fname = fdef_row["id"]
            in_p = fname in inpanel
            j = col_idx.get(id2col.get(fname, ""))
            if j is None:
                # 非 in_panel（或字典 mapped 列不在面板）：出空行，标注原因
                rows.append({
                    "factor": fname, "kind": kind.get(fname, "?"), "window": wname,
                    "in_panel": False, "panel_column": None, "n_dates": 0,
                    "cover_rate": float("nan"), "ic_mean": float("nan"),
                    "ic_std": float("nan"), "ic_ir": float("nan"), "ic_pos": float("nan"),
                    "rank_ic_mean": float("nan"), "rank_ic_std": float("nan"),
                    "rank_ic_ir": float("nan"), "ls_mean": float("nan"), "ls_t": float("nan"),
                    "g1_ann": float("nan"), "g3_ann": float("nan"), "g5_ann": float("nan"),
                    "group_monotonic": float("nan"), "turnover_proxy": float("nan"),
                    "top_corr_factor": "-", "top_corr_value": float("nan"),
                    "audit_status": audit.get(fname, "-"), "eval_version": EVAL_VERSION,
                    "data_snapshot_sha256": snap,
                    "status": "not_in_panel" if not in_p else "mapped_column_missing",
                })
                logs.append({"factor": fname, "window": wname, "n_days_used": 0,
                             "n_days_total": int(day_no), "n_days_skipped_lt30": 0,
                             "n_days_skipped_nan": 0, "seconds": 0.0, "checksum": ""})
                continue
            ic = IC[:, j]
            ic = ic[np.isfinite(ic)]
            ls = LS[:, j]
            g_anns = [float(g_ann[g, j]) for g in range(N_GROUPS)]
            rows.append({
                "factor": fname, "kind": kind.get(fname, "?"), "window": wname,
                "in_panel": in_p, "panel_column": id2col.get(fname),
                "n_dates": int(ic.size),
                "cover_rate": float(np.nanmedian(COV[:, j])) if COV.shape[0] else float("nan"),
                "ic_mean": float(ic.mean()) if ic.size else float("nan"),
                "ic_std": float(ic.std(ddof=1)) if ic.size > 1 else float("nan"),
                "ic_ir": float(ic.mean() / ic.std(ddof=1)) if ic.size > 1 and ic.std(ddof=1) > 0 else float("nan"),
                "ic_pos": float((ic > 0).mean()) if ic.size else float("nan"),
                "rank_ic_mean": float(ic.mean()) if ic.size else float("nan"),
                "rank_ic_std": float(ic.std(ddof=1)) if ic.size > 1 else float("nan"),
                "rank_ic_ir": float(ic.mean() / ic.std(ddof=1)) if ic.size > 1 and ic.std(ddof=1) > 0 else float("nan"),
                "ls_mean": float(np.nanmean(ls)) if np.isfinite(ls).any() else float("nan"),
                "ls_t": nw_t(ls),
                "g1_ann": g_anns[0], "g3_ann": g_anns[2], "g5_ann": g_anns[4],
                "group_monotonic": spearman_small(list(range(N_GROUPS)), g_anns),
                "turnover_proxy": float(np.nanmean(TURN[:, j])) if TURN.shape[0] and np.isfinite(TURN[:, j]).any() else float("nan"),
                "top_corr_factor": top_c[j], "top_corr_value": top_v[j],
                "audit_status": audit.get(fname, "-"), "eval_version": EVAL_VERSION,
                "data_snapshot_sha256": snap, "status": "ok",
            })
            logs.append({
                "factor": fname, "window": wname, "n_days_used": int(ic.size),
                "n_days_total": int(day_no),
                "n_days_skipped_lt30": int(n_skip30[j]),
                "n_days_skipped_nan": int(n_skip_nan[j]),
                "seconds": 0.0,
                "checksum": hashlib.sha256(
                    np.ascontiguousarray(IC[:, j], dtype="float64").tobytes()).hexdigest()[:16],
            })
        print(f"  {wname} 汇总完成，{len(rows)} 行累计", flush=True)

    df_out = pl.DataFrame(rows)
    df_out.write_parquet(OUT / a.out)
    pl.DataFrame(logs).write_parquet(OUT / a.out.replace(".parquet", ".compute_log.parquet"))
    meta = {
        "generated_at": datetime.now(UTC).astimezone().isoformat(timespec="seconds"),
        "eval_version": EVAL_VERSION,
        "schema_revision": SCHEMA_REVISION,
        "schema_file": "hermes_bridge/OUTPUT_SCHEMA_V1.json",
        "n_factors": len(reg), "n_columns_evaluated": len(cols_eval),
        "windows": wins, "n_rows": df_out.height,
        "mapped_column_missing": missed_cols,
        "data_snapshot_sha256": snap,
        "corr_sample": a.corr_sample, "corr_every": a.corr_every,
        "group_return_definition": "平均 20 日前瞻收益 → (1+m)^(252/20)-1；"
                                   "重叠窗口的 t 值用 Newey-West(lag=20)",
        "note": "IC 与 Rank IC 在本口径下数值相同（两侧均为横截面 rank 后的 Pearson）",
    }
    (OUT / a.out.replace(".parquet", ".meta.json")).write_text(
        json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(meta, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
