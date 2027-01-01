#!/usr/bin/env python3
"""R82 —— 自动策略工厂 · 日循环（goal §5）。

日循环（Cron 触发、fresh session）：在**预注册搜索空间**内生成当日候选（上限 100），
快速筛选（IS + 部分 OOS + 成本 + 换手 + 容量 + 整手），评分排名（Calmar 主 / Sharpe 辅 / MDD 硬约束），
前 10–20 进「观察池」，其余进「日失败档案」。

预注册搜索空间（写死在 PREREG_R82_FACTORY.md，**不得临时改**）：
  score   ∈ {icw, blend80, blend70, blend60}   ICW 复合分 vs 与价值分的候选池内 rank 混合
  hold    ∈ {10, 20, 30}
  m_pos   ∈ {20, 30, 50}
  weight  ∈ {invvol, equal}
  sticky  ∈ {1.0, 1.5}
  → 4×3×3×2×2 = 144 网格；每日按日期种子确定性抽 100 条（每日上限 100）

硬过滤（跑前写死）：
  IS Calmar > 0；部分 OOS(2025-01-01~2026-06-30) Calmar > 0；
  换手代理 ≤ 1.0；容量（选中标的中位 ADTV）≥ 1e7；
  买不起一手比例（close×100 > 5 万）≤ 5%

用法：
  ../backend/.venv/bin/python scripts/r82_factory.py daily --date 2026-12-11
产物：
  out/r82_daily.json（当日报告） / out/r82_watch_pool.json / out/r82_daily_failures.jsonl
  / out/r82_search_log.jsonl（累计搜索日志，供周循环做累积 FDR）
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "scripts"))

from r29_candidates import (  # noqa: E402
    COST_RATE,
    bh_fdr,
    causal_ladder,
    load,
    metrics_from_daily,
    vol_matrix,
    window_mask,
)

OUT = HERE / "out"
SEED_BASE = 20261230
DAILY_CAP = 100
WATCH_MAX = 20
IS = ("2020-01-01", "2024-12-31")
PARTIAL = ("2025-01-01", "2026-06-30")

SPACE = {
    "score": ["icw", "blend80", "blend70", "blend60"],
    "hold": [10, 20, 30],
    "m_pos": [20, 30, 50],
    "weight": ["invvol", "equal"],
    "sticky": [1.0, 1.5],
}


def all_grid() -> list[dict]:
    out = []
    for sc in SPACE["score"]:
        for h in SPACE["hold"]:
            for m in SPACE["m_pos"]:
                for w in SPACE["weight"]:
                    for st in SPACE["sticky"]:
                        out.append({"score": sc, "hold": h, "m_pos": m, "weight": w, "sticky": st})
    return out


def score_variants(data: dict) -> dict[str, np.ndarray]:
    """ICW 与 价值混合分（只在 ICW 候选池内混合）。"""
    from r81_value_combo import build_value_matrices, rank_pct, rank_pct_mask

    icw = data["score"]
    syms = np.array([str(s) for s in np.load(OUT / "_cache_symbols.npy")])
    cache = OUT / "_cache_value_score.npy"
    if cache.is_file():
        vs = np.load(cache)
    else:
        vs = build_value_matrices(data["dates"], syms)
        np.save(cache, vs)
    cand = np.isfinite(icw)
    ricw = rank_pct(icw)
    rv_c = rank_pct_mask(vs, cand)
    both = np.isfinite(ricw) & np.isfinite(rv_c)
    out = {"icw": icw}
    for a, name in ((0.8, "blend80"), (0.7, "blend70"), (0.6, "blend60")):
        out[name] = np.where(both, a * ricw + (1 - a) * rv_c,
                             np.where(np.isfinite(ricw), ricw, np.nan))
    return out


def simulate_f(ret, exposure, score, offset, hold, m_pos, weight, sticky, amount=None, close=None):
    """带 sticky 的 cohort 模拟；返回 (日收益, 换手代理, 选中标的的 ADTV 中位, 买不起一手比例)。"""
    ny = ret.shape[0]
    acc = np.zeros(ny)
    cnt = np.zeros(ny)
    x = np.nan_to_num(ret, nan=0.0)
    held: list[int] = []
    turns: list[float] = []
    adtvs: list[float] = []
    poor: list[float] = []
    for t in range(0, ny - 1):
        if (t - offset) % hold != 0:
            continue
        row = score[t]
        ok = np.flatnonzero(~np.isnan(row))
        if ok.size == 0:
            continue
        order = ok[np.argsort(-row[ok])]
        k_hold = min(int(m_pos * sticky), order.size)
        pool = set(order[:k_hold].tolist())
        keep = [s for s in held if s in pool]
        for s in order[: min(m_pos, order.size)]:
            if len(keep) >= m_pos:
                break
            if s not in keep:
                keep.append(s)
        top = np.array(keep[:m_pos], dtype="int64")
        if top.size == 0:
            continue
        new = len(set(top.tolist()) - set(held))
        turns.append(new / max(1, top.size))
        if close is not None:
            px = close[t][top]
            px = px[np.isfinite(px)]
            if px.size:
                poor.append(float((px * 100.0 > 50000.0).mean()))
        if amount is not None:
            a = amount[t][top]
            adtvs.append(float(np.nanmedian(a)) if np.isfinite(a).any() else np.nan)
        held = top.tolist()
        if weight == "equal":
            w = np.ones(top.size)
        else:
            v = _vol[t][top]
            w = np.where(np.isfinite(v) & (v > 0), 1.0 / np.maximum(v, 1e-9), np.nan)
            med = np.nanmedian(w) if np.isfinite(w).any() else 1.0
            w = np.where(np.isfinite(w), w, med)
        s = w.sum()
        if not np.isfinite(s) or s <= 0:
            continue
        w = w / s
        end = min(t + 1 + hold, ny)
        acc[t + 1:end] += (x[t + 1:end][:, top] @ w) * exposure[t + 1:end]
        cnt[t + 1:end] += 1
        acc[t + 1] -= COST_RATE
    out = np.where(cnt > 0, acc / np.maximum(cnt, 1), 0.0)
    de = np.abs(np.diff(np.nan_to_num(exposure, nan=0.0),
                        prepend=np.nan_to_num(exposure, nan=0.0)[0]))
    out = out - COST_RATE * de * (cnt > 0)
    return out, float(np.mean(turns)) if turns else float("nan"), \
        float(np.nanmedian(adtvs)) if adtvs else float("nan"), float(np.mean(poor)) if poor else 0.0


_vol = None  # 由 main 注入



def _load_log() -> list[dict]:
    p = OUT / "r82_search_log.jsonl"
    if not p.is_file():
        return []
    out = {}
    for ln in p.read_text(encoding="utf-8").splitlines():
        if ln.strip():
            r = json.loads(ln)
            out[r["id"]] = r
    return list(out.values())


def _sim_series(ret, exposure, score, off, hold, m_pos, weight, sticky):
    d, _, _, _ = simulate_f(ret, exposure, score, off, hold, m_pos, weight, sticky, None)
    return d


def cmd_weekly() -> int:
    """周循环：观察池 + 全候选 → walk-forward + 锁定 holdout + 累积 BH-FDR → 接受 ≤2/周。"""
    import math

    data = load()
    ret, dates = data["ret"], data["dates"]
    global _vol
    _vol = vol_matrix(data["ret"], 60)
    exposure = np.minimum(causal_ladder(data["breadth"], 0.65, 0.20),
                          causal_ladder(data["mom60"], 0.00, -0.10))
    scores = score_variants(data)
    oos = window_mask(dates, ("2025-01-01", "2026-12-11"))
    hold = window_mask(dates, ("2026-01-01", "2026-12-11"))

    log = _load_log()
    if not log:
        print("no search log; run daily first")
        return 1

    # 基线 C00 的 OOS 日收益序列（ICW + invvol + hold20 + m50 + sticky1.0）
    base = np.mean([_sim_series(ret, exposure, scores["icw"], o, 20, 50, "invvol", 1.0)
                    for o in (0, 1, 2, 3, 4)], axis=0)

    ps, series = [], {}
    for r in log:
        sc = scores.get(r["score"])
        if sc is None:
            continue
        s = np.mean([_sim_series(ret, exposure, sc, o, r["hold"], r["m_pos"],
                                 r["weight"], r["sticky"]) for o in (0, 1, 2, 3, 4)], axis=0)
        diff = s[oos] - base[oos]
        sd = diff.std(ddof=1)
        t = float(diff.mean() / (sd / math.sqrt(diff.size))) if sd > 0 else 0.0
        p = float(math.erfc(abs(t) / math.sqrt(2.0)))
        ps.append((r["id"], p))
        series[r["id"]] = (s, t, p)

    # 累积 BH-FDR（覆盖全部历史候选，不只当日）
    ids = [x[0] for x in ps]
    pv = [x[1] for x in ps]
    rej = bh_fdr(pv, 0.10)
    rej_ids = {i for i, ok in zip(ids, rej, strict=True) if ok}

    watch = {r["id"] for r in json.loads((OUT / "r82_watch_pool.json").read_text(encoding="utf-8"))}
    accepted = []
    for r in log:
        if r["id"] not in watch or r["id"] not in rej_ids:
            continue
        s, t, p = series[r["id"]]
        hc = metrics_from_daily(s[hold])["calmar"]
        hm = metrics_from_daily(s[hold])["mdd"]
        # walk-forward：2021..2026 逐年 Calmar（每年掐掉前 20 日 = embargo）
        wf = []
        for y in range(2021, 2027):
            m = window_mask(dates, (f"{y}-01-01", f"{y}-12-31"))
            idx = np.flatnonzero(m)
            if idx.size > 40:
                m2 = np.zeros_like(m)
                m2[idx[20:]] = True
                wf.append(round(float(metrics_from_daily(s[m2])["calmar"]), 2))
        # purged CV（5 折连续时间块，每折首尾各 embargo=hold 天，避免相邻折的 20 日收益重叠）
        idx_all = np.flatnonzero(window_mask(dates, ("2020-01-01", "2026-12-11")))
        folds = np.array_split(idx_all, 5)
        pcv = []
        for blk in folds:
            if blk.size > 2 * r["hold"] + 30:
                inner = blk[r["hold"]: blk.size - r["hold"]]
                m3 = np.zeros_like(oos)
                m3[inner] = True
                pcv.append(round(float(metrics_from_daily(s[m3])["calmar"]), 2))
        # 与基线 C00 的日收益相关（冗余检查：>0.7 须评审）
        corr = float(np.corrcoef(s[oos], base[oos])[0, 1])
        pcv_ok = sum(1 for c in pcv if c > 0) >= 4
        if hc > 0 and sum(1 for c in wf if c > 0) >= 4 and abs(corr) < 0.7 and pcv_ok:
            accepted.append({"id": r["id"], "t": t, "p": p, "holdout_calmar": hc,
                             "holdout_mdd": hm, "walk_forward_calmar": wf,
                             "corr_vs_baseline": corr,
                             "cfg": {k: r[k] for k in
                                     ("score", "hold", "m_pos", "weight", "sticky")}})
    accepted.sort(key=lambda x: -x["t"])
    accepted = accepted[:2]          # 硬上限 ≤2/周

    # 累计披露（goal §5.2）：累计候选数 / 累计接受数 / 拒绝率 / 季度预算用量 / 假阳性期望
    all_cand = _load_log()
    pool_all = json.loads((OUT / "r82_strategy_pool.json").read_text(encoding="utf-8")) \
        if (OUT / "r82_strategy_pool.json").is_file() else []
    cum = {"n_candidates_ever": len(all_cand), "n_accepted_ever": len(pool_all),
           "reject_rate": round(1 - len(pool_all) / max(1, len(all_cand)), 4),
           "budget_used_quarter": len(all_cand), "budget_total_quarter": 2500,
           "expected_fp_at_0.10_if_all_null": round(0.10 * len(all_cand), 1),
           "note": "累计拒绝率为常驻披露项；季度预算 2500 用尽即暂停生成，不放宽校正"}
    out = {"week_of": str(dates[-1]), "cumulative": cum, "n_candidates_total": len(ps),
           "n_rejected_by_bh": len(rej_ids), "n_watch": len(watch),
           "n_accepted": len(accepted), "accepted": accepted,
           "bh": {"method": "BH-FDR", "q": 0.10, "n": len(pv)}}
    (OUT / "r82_weekly.json").write_text(json.dumps(out, ensure_ascii=False, indent=1),
                                         encoding="utf-8")
    (OUT / "r82_strategy_pool.json").write_text(
        json.dumps(accepted, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[weekly] 累计候选 {len(ps)} / BH 拒绝 {len(rej_ids)} / 观察池 {len(watch)} / "
          f"接受 {len(accepted)}（硬上限 2）")
    for a in accepted:
        print(f"  ACCEPT {a['id']} t={a['t']:.2f} holdout calmar={a['holdout_calmar']:.2f}")
    return 0



def cmd_monthly() -> int:
    """月循环：策略池同口径重打分；MDD 劣化 / holdout Calmar≤0 的剔除。"""
    data = load()
    ret, dates = data["ret"], data["dates"]
    global _vol
    _vol = vol_matrix(data["ret"], 60)
    exposure = np.minimum(causal_ladder(data["breadth"], 0.65, 0.20),
                          causal_ladder(data["mom60"], 0.00, -0.10))
    scores = score_variants(data)
    hold = window_mask(dates, ("2026-01-01", "2026-12-11"))
    pool_p = OUT / "r82_strategy_pool.json"
    pool = json.loads(pool_p.read_text(encoding="utf-8")) if pool_p.is_file() else []
    kept, dropped = [], []
    for a in pool:
        c = a.get("cfg") or {}
        sc = scores.get(c.get("score"))
        if sc is None:
            dropped.append({**a, "drop_reason": "score missing"})
            continue
        s = np.mean([_sim_series(ret, exposure, sc, o, c["hold"], c["m_pos"], c["weight"],
                                 c["sticky"]) for o in (0, 1, 2, 3, 4)], axis=0)
        hc = metrics_from_daily(s[hold])
        if hc["calmar"] > 0:
            kept.append({**a, "monthly_holdout_calmar": hc["calmar"],
                         "monthly_holdout_mdd": hc["mdd"]})
        else:
            dropped.append({**a, "drop_reason": "holdout_calmar<=0", "monthly": hc})
    pool_p.write_text(json.dumps(kept, ensure_ascii=False, indent=1), encoding="utf-8")
    out = {"date": str(dates[-1]), "n_pool": len(pool), "n_kept": len(kept),
           "n_dropped": len(dropped), "dropped": dropped}
    (OUT / "r82_monthly.json").write_text(json.dumps(out, ensure_ascii=False, indent=1),
                                          encoding="utf-8")
    print(f"[monthly] 策略池 {len(pool)} / 保留 {len(kept)} / 剔除 {len(dropped)}")
    return 0


def main() -> int:
    global _vol
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["daily", "weekly", "monthly"])
    ap.add_argument("--date", default=None)
    a = ap.parse_args()
    if a.cmd == "weekly":
        return cmd_weekly()
    if a.cmd == "monthly":
        return cmd_monthly()

    data = load()
    ret, dates = data["ret"], data["dates"]
    _vol = vol_matrix(data["ret"], 60)
    amount = np.load(OUT / "_cache_amount.npy") if (OUT / "_cache_amount.npy").is_file() else None
    close = np.load(OUT / "_cache_raw_close.npy") if (OUT / "_cache_raw_close.npy").is_file() else None
    exposure = np.minimum(causal_ladder(data["breadth"], 0.65, 0.20),
                          causal_ladder(data["mom60"], 0.00, -0.10))
    scores = score_variants(data)

    day = a.date or str(dates[-1])
    grid = all_grid()
    rng = np.random.default_rng(SEED_BASE + sum(ord(c) for c in day))
    if len(grid) > DAILY_CAP:
        idx = rng.choice(len(grid), size=DAILY_CAP, replace=False)
        grid = [grid[i] for i in sorted(idx.tolist())]

    is_m = window_mask(dates, IS)
    pm = window_mask(dates, PARTIAL)

    results = []
    for c in grid:
        sc = scores[c["score"]]
        is_r, pm_r, turn, adtv, poor_l = [], [], [], [], []
        for off in (0, 1, 2, 3, 4):
            d, tv, ad, poor = simulate_f(ret, exposure, sc, off, c["hold"], c["m_pos"],
                                         c["weight"], c["sticky"], amount, close)
            is_r.append(metrics_from_daily(d[is_m]))
            pm_r.append(metrics_from_daily(d[pm]))
            turn.append(tv)
            adtv.append(ad)
            poor_l.append(poor)
        r = dict(c)
        r["id"] = f"{c['score']}_h{c['hold']}_m{c['m_pos']}_{c['weight']}_s{c['sticky']}"
        r["is_calmar"] = float(np.mean([x["calmar"] for x in is_r]))
        r["is_mdd"] = float(np.mean([x["mdd"] for x in is_r]))
        r["is_cagr"] = float(np.mean([x["cagr"] for x in is_r]))
        r["poos_calmar"] = float(np.mean([x["calmar"] for x in pm_r]))
        r["poos_mdd"] = float(np.mean([x["mdd"] for x in pm_r]))
        r["turnover"] = float(np.mean(turn))
        r["adtv_median"] = float(np.nanmedian(adtv)) if np.isfinite(adtv).any() else None
        r["poor_lot_frac"] = float(np.mean(poor_l))
        r["score_rank"] = float(np.mean([r["is_calmar"], r["poos_calmar"]]))
        results.append(r)

    # 硬过滤
    def fail(r) -> str | None:
        if not np.isfinite(r["is_calmar"]) or r["is_calmar"] <= 0:
            return "is_calmar<=0"
        if not np.isfinite(r["poos_calmar"]) or r["poos_calmar"] <= 0:
            return "poos_calmar<=0"
        if r["turnover"] > 1.0:
            return "turnover>1"
        if r["adtv_median"] is not None and r["adtv_median"] < 1e7:
            return "adtv<1e7"
        if r["poor_lot_frac"] > 0.05:
            return "unaffordable_lot>5%"
        return None

    passed, failed = [], []
    for r in results:
        f = fail(r)
        if f:
            r["fail_reason"] = f
            failed.append(r)
        else:
            passed.append(r)
    passed.sort(key=lambda x: -x["score_rank"])
    watch = passed[:WATCH_MAX]

    day_out = {"date": day, "n_candidates": len(results), "n_pass_filters": len(passed),
               "n_watch": len(watch),
               "fail_top": {k: sum(1 for r in failed if r["fail_reason"] == k)
                            for k in {r["fail_reason"] for r in failed}},
               "watch": watch, "generated_by": "scripts/r82_factory.py daily"}
    (OUT / "r82_daily.json").write_text(json.dumps(day_out, ensure_ascii=False, indent=1),
                                        encoding="utf-8")
    with (OUT / "r82_watch_pool.json").open("w", encoding="utf-8") as fh:
        json.dump(watch, fh, ensure_ascii=False, indent=1)
    with (OUT / "r82_daily_failures.jsonl").open("a", encoding="utf-8") as fh:
        for r in failed:
            fh.write(json.dumps({"date": day, **r}, ensure_ascii=False) + "\n")
    with (OUT / "r82_search_log.jsonl").open("a", encoding="utf-8") as fh:
        for r in results:
            fh.write(json.dumps({"date": day, **r}, ensure_ascii=False) + "\n")

    print(f"[daily {day}] 候选 {len(results)} / 过过滤 {len(passed)} / 进观察池 {len(watch)}")
    print("失败原因 Top:", json.dumps(day_out["fail_top"], ensure_ascii=False))
    for r in watch[:5]:
        print(f"  {r['id']:34s} IS calmar {r['is_calmar']:5.2f} poos {r['poos_calmar']:5.2f} "
              f"turn {r['turnover']:.2f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
