"""R18-5：用「新 IS 数字」（全轴 4119 日期、2010 起算暖机的 score + 全轴相位）重验 R13/R14 的
「IS 最优点 = 定稿基线」结论。

背景：R17 同运行重算后 IS 从 9.49%→7.02%（根因见 r18_is_oos_change.json），
旧网格（R13 225 组 / R14 1350 组）的 IS 数字是旧口径（1927 日期轴 + 旧 score）。
本轮重建 9 个 (K,L) 的全轴 score，再在同一套 R14 网格代码上重算：

  1) 1350 组（K×L×M×hold×l1×vt）的 IS 最优点（按 IS Calmar）是否还是 R14 的 K35 L60 M30 hold20 l1 0.15 vt 0.2；
  2) 225 组（l1=0.30, vt=None，即 R13 的 225 网格；声称 IS 最优 = 定稿基线 K25 L120 M50 hold20）
     在新 IS 下是否仍为定稿基线；
  3) 定稿基线在新口径下的 IS 数值。

输出: out/r18_is_opt_recheck.json
用法: ../backend/.venv/bin/python scripts/r18_is_opt_recheck.py
"""
# ruff: noqa: N806, N812
from __future__ import annotations

import json
import sys
import time
from itertools import pairwise
from pathlib import Path

import numpy as np
import polars as pl

BRIDGE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BRIDGE / "scripts"))

import audit_r7 as a  # noqa: E402
import r14_expanded_backtest as r14  # noqa: E402
import r17_d_backtest as R  # noqa: E402

OUT = BRIDGE / "out"
COMBOS = [(k, ll) for k in (15, 25, 35) for ll in (60, 120, 250)]


def build_scores(dates, symbols, close, mv, combos):
    """全轴（4119×1862）IC → 每个 (K,L) 的 trailing |IC| 加权复合分（与 R.compute_ic_score 同逻辑）。"""
    ny, ns = len(dates), len(symbols)
    di = {str(d): i for i, d in enumerate(dates)}
    si = {s: j for j, s in enumerate(symbols)}
    fwd = np.full_like(close, np.nan)
    fwd[:-20] = close[20:] / close[:-20] - 1.0
    files = R.panel_files()
    factors: list[str] = []
    ic = None
    for f in files:
        df = pl.read_parquet(f)
        if not factors:
            factors = [c for c in df.columns if c.startswith("uf_")]
            ic = np.full((ny, len(factors)), np.nan)
        sub = df.select(["symbol", "date", *factors]).sort(["date", "symbol"])
        arr = sub.select(factors).to_numpy().astype(np.float32)
        dcol = sub["date"].cast(pl.Utf8).to_numpy()
        scol = sub["symbol"].to_numpy()
        bounds = np.flatnonzero(np.r_[True, dcol[1:] != dcol[:-1], True])
        for x, y in pairwise(bounds):
            i = di.get(str(dcol[x]))
            if i is None:
                continue
            idx = np.array([si.get(s, -1) for s in scol[x:y]])
            ok = idx >= 0
            if ok.sum() < 30:
                continue
            block = arr[x:y][ok]
            yy = fwd[i][idx[ok]]
            good = ~np.isnan(yy)
            if good.sum() < 30:
                continue
            rb = R.rank_block(block[good])
            ry = R.rank_block(yy[good].reshape(-1, 1))[:, 0]
            rb = rb - np.nanmean(rb, axis=0)
            ry = ry - np.nanmean(ry)
            den = np.sqrt(np.nansum(rb ** 2, axis=0)) * np.sqrt(np.nansum(ry ** 2))
            with np.errstate(invalid="ignore", divide="ignore"):
                ic[i] = np.where(den > 0, np.nansum(rb * ry[:, None], axis=0) / den, np.nan)

    absic = np.abs(np.nan_to_num(ic, nan=0.0))
    cs = np.cumsum(absic, axis=0)
    trails = {}
    for (_, L) in combos:
        if L in trails:
            continue
        tr = np.full_like(absic, np.nan)
        for t in range(ny):
            end = t - R.LAG
            if end <= 0:
                continue
            start = max(0, end - L)
            tr[t] = (cs[end - 1] - (cs[start - 1] if start > 0 else 0.0)) / max(end - start, 1)
        trails[L] = tr

    scores = {kl: np.full((ny, ns), np.nan) for kl in combos}
    for f in files:
        df = pl.read_parquet(f)
        sub = df.select(["symbol", "date", *factors]).sort(["date", "symbol"])
        arr = sub.select(factors).to_numpy().astype(np.float32)
        dcol = sub["date"].cast(pl.Utf8).to_numpy()
        scol = sub["symbol"].to_numpy()
        bounds = np.flatnonzero(np.r_[True, dcol[1:] != dcol[:-1], True])
        for x, y in pairwise(bounds):
            i = di.get(str(dcol[x]))
            if i is None:
                continue
            idx = np.array([si.get(s, -1) for s in scol[x:y]])
            ok = idx >= 0
            if ok.sum() < 30:
                continue
            jj = idx[ok]
            good = ~np.isnan(close[i][jj]) & ~np.isnan(arr[x:y][ok]).all(axis=1)
            if good.sum() < 30:
                continue
            jj = jj[good]
            rb = R.rank_block(arr[x:y][ok][good])
            rb = rb - np.nanmean(rb, axis=0)
            col = mv[i]
            m = ~np.isnan(col)
            keep = None
            if m.sum() > R.UNIV:
                thr = np.partition(col[m], R.UNIV - 1)[R.UNIV - 1]
                keep = ~(col[jj] > thr) & ~np.isnan(col[jj])
            for kl in combos:
                K, L = kl
                w = trails[L][i]
                if np.all(np.isnan(w)):
                    sel = np.arange(len(factors))
                    ww = np.ones(len(factors))
                else:
                    sel = np.argsort(-np.nan_to_num(w, nan=0.0))[:K]
                    ww = w[sel]
                wsum = float(np.nansum(ww))
                if wsum <= 0:
                    continue
                sc = np.nansum(rb[:, sel] * ww[None, :], axis=1) / wsum
                if keep is not None:
                    sc = np.where(keep, sc, np.nan)
                scores[kl][i, jj] = sc
    return scores, factors


def _key(r):
    return {"K": r["K"], "L": r["L"], "M": r["M"], "hold": r["hold"],
            "l1": r["l1"], "vt": r["vol_target"]}


def main() -> int:
    t0 = time.time()
    dates, symbols = R.load_axes()
    close, mv = R.load_matrices(dates, symbols)
    scores, _factors = build_scores(dates, symbols, close, mv, COMBOS)
    print(f"[recheck] {len(COMBOS)} scores built {round(time.time()-t0,1)}s", flush=True)

    ret = np.full_like(close, np.nan)
    ret[1:] = close[1:] / close[:-1] - 1.0
    x = a.prepare_ret(ret)
    vol = R.stock_vol(ret, 60)
    br, mom = R.load_gate(dates)

    rows = []
    for (K, L) in COMBOS:
        rows += r14._grid_one(scores[(K, L)], x, vol, dates, br, mom, (f"K{K}", f"L{L}"), None)
        print(f"  grid K{K} L{L} -> {len(rows)} rows {round(time.time()-t0,1)}s", flush=True)

    def cal(r, w):
        v = r[w].get("calmar")
        return v if v is not None else -9.0

    best_is = max(rows, key=lambda r: cal(r, "is"))
    best_oos = max(rows, key=lambda r: cal(r, "oos"))
    # 225 组（l1=0.30, vt=None）子集
    sub225 = [r for r in rows if abs(r["l1"] - 0.30) < 1e-9 and r["vol_target"] is None]
    best_is_225 = max(sub225, key=lambda r: cal(r, "is"))
    base = next(r for r in rows if r["K"] == "K25" and r["L"] == "L120" and r["M"] == 50
                and r["hold"] == 20 and abs(r["l1"] - 0.30) < 1e-9 and r["vol_target"] is None)

    rows_sorted = sorted(rows, key=lambda r: -cal(r, "is"))
    rank_base = 1 + sum(1 for r in rows if cal(r, "is") > cal(base, "is"))
    top5 = [{"config": _key(r), "is_calmar": cal(r, "is"), "is_cagr": r["is"]["cagr"],
             "oos_cagr": r["oos"]["cagr"], "oos_calmar": cal(r, "oos")} for r in rows_sorted[:5]]
    out = {
        "round": "R18",
        "item": "5 用新 IS 数字重验「IS 最优点 = 定稿基线」",
        "baseline_is_rank_of_1350": rank_base,
        "baseline_is_percentile": 1.0 - (rank_base - 1) / len(rows),
        "top5_by_is_1350": top5,
        "caliber": "全轴 4119 日期（2010 起算暖机）的 9 个 (K,L) score + 全轴相位；网格与 R14 相同（1350 组）",
        "baseline_new_is": {"config": _key(base), "is": base["is"], "oos": base["oos"]},
        "best_by_is_1350": {"config": _key(best_is), "is": best_is["is"], "oos": best_is["oos"]},
        "best_by_is_225_l1_030_vt_None": {"config": _key(best_is_225), "is": best_is_225["is"],
                                         "oos": best_is_225["oos"]},
        "best_by_oos_1350": {"config": _key(best_oos), "is": best_oos["is"], "oos": best_oos["oos"]},
        "old_reference": {
            "r14_best_by_is": {"K": "K35", "L": "L60", "M": 30, "hold": 20, "l1": 0.15, "vt": 0.2,
                               "is_calmar": 1.0533748831001732},
            "r13_225_best_by_is": "K25 L120 M50 hold20 (定稿基线), is_calmar 0.937",
        },
        "seconds": round(time.time() - t0, 1),
    }
    (OUT / "r18_is_opt_recheck.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("baseline_new_is", "best_by_is_1350", "best_by_is_225_l1_030_vt_None")},
                     ensure_ascii=False)[:1500])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
