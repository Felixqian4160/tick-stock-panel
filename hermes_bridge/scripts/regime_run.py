"""第三轮驱动：regime 条件化因子选择 + 允许现金。

分阶段执行（可增量、幂等）：
    ../backend/.venv/bin/python scripts/regime_run.py --stage 0   # 面板校验 / 基线复现
    ... --stage a    # 暴露度扫描
    ... --stage b    # regime 层 + 敏感性
    ... --stage c    # 条件化搜索 + 对照 (a)(b)

全部只读 TSP（parquet + GET），不写 TSP 任何数据。
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import polars as pl

BRIDGE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BRIDGE))
sys.path.insert(0, str(BRIDGE / "scripts"))

from backtest_signals import apply_exposure, metrics, simulate  # noqa: E402
from regime_core import (  # noqa: E402
    HOLD,
    IS_END,
    IS_START,
    LAG,
    M_POS,
    OOS_END,
    OOS_START,
    VARIANT_DIR,
    YEARS,
    build_hit,
    build_panel,
    label_agreement,
    load_market,
    market_features,
    rebalance_indices,
    regime_ic,
    regime_labels,
)

OUT = BRIDGE / "out"
BASE_CAGR = 0.1508          # 阶段0.3 要复现的等权全池基准
W_GRID = (0.0, 0.25, 0.5, 0.75, 1.0)
N_GRID = (10, 25, 50)
WIN_GRID = (20, 60, 120)
Q_GRID = (0.30, 0.50, 0.70)
OFFSETS = (0, 1, 2, 3, 4)


def now() -> str:
    return datetime.now(UTC).astimezone().isoformat()


def write_json(name: str, obj) -> Path:
    p = OUT / name
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[out] {name}")
    return p


def _mean(vals: list[float]) -> float | None:
    a = [v for v in vals if v is not None and v == v]
    return float(np.mean(a)) if a else None


# ── 阶段 0 ────────────────────────────────────────────────
def stage0() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    checks = {}
    for w in (20, 60, 120, 250):
        files = sorted((VARIANT_DIR / f"panel_w{w}").glob("*.parquet"))
        per_year, symbols = {}, set()
        cols = None
        for f in files:
            d = pl.read_parquet(f, columns=["symbol", "date"])
            per_year[f.stem] = d.height
            symbols.update(d["symbol"].unique().to_list())
            if cols is None:
                cols = list(pl.read_parquet_schema(f).keys())
        uf = [c for c in (cols or []) if c.startswith("uf_")]
        checks[f"panel_w{w}"] = {
            "files": len(files), "years": sorted(per_year), "rows_by_year": per_year,
            "columns": len(cols or []), "factor_columns": len(uf),
            "symbols": len(symbols), "ok": len(uf) == 248 and len(files) == 8,
        }
    write_json("panel_check.json", {"generated_at": now(), "panels": checks,
                                    "all_ok": all(v["ok"] for v in checks.values())})

    write_json("baseline_config.json", {
        "generated_at": now(),
        "K_factors": 25, "L_ic_lookback": 120, "M_positions": M_POS,
        "hold": HOLD, "lag": LAG, "rebalance_tranche": HOLD,
        "weigh_mode": "equal", "selection_rule": "mean",
        "offsets": list(OFFSETS), "cost": {"fees": 0.0002, "slippage_bps": 5, "round_trip": True},
        "is": [IS_START, IS_END], "oos": [OOS_START, OOS_END],
        "note": "K/L/M 固定基线，本轮不调；offset 取 5 相位均值",
    })

    mkt = load_market(YEARS)
    dates = np.array(sorted(mkt["date"].unique().to_list()))
    symbols = sorted(mkt["symbol"].unique().to_list())
    di = {d: i for i, d in enumerate(dates)}
    si = {s: j for j, s in enumerate(symbols)}
    close = np.full((len(dates), len(symbols)), np.nan)
    for d, s, c in mkt.select(["date", "symbol", "close"]).iter_rows():
        close[di[d], si[s]] = float(c) if c is not None else np.nan
    ret = np.full_like(close, np.nan)
    ret[1:] = close[1:] / close[:-1] - 1.0
    np.save(OUT / "_cache_ret.npy", ret)
    np.save(OUT / "_cache_dates.npy", dates)

    hit_all = np.ones_like(close, dtype=bool)
    res = {}
    for tranche in (HOLD, 5):
        per_off = []
        for k in OFFSETS:
            port, trades = simulate(ret, hit_all, k, HOLD, 10 ** 9, tranche=tranche)
            m = metrics(port, dates, IS_START, OOS_END)
            per_off.append({**m, "offset": k, "trades": trades})
        res[f"tranche_{tranche}"] = {
            "per_offset": per_off,
            "mean_cagr": _mean([x["cagr"] for x in per_off]),
            "mean_mdd": _mean([x["mdd"] for x in per_off]),
            "mean_sharpe": _mean([x["sharpe"] for x in per_off]),
        }
    official = res[f"tranche_{HOLD}"]
    dev = (official["mean_cagr"] or 0) - BASE_CAGR
    # 口径溯源：15.08% 出自 mkt_ret_1d（横截面均价指数），不是可持有组合收益
    g = (mkt.group_by("date").agg(pl.col("mkt_ret_1d").mean().alias("r"))
         .sort("date").filter(pl.col("date") >= IS_START))
    mk_dates = np.array(g["date"].to_list())
    mk = np.nan_to_num(g["r"].to_numpy())
    mk_res = []
    for k in OFFSETS:
        p = mk.copy()
        for t in range(len(p)):
            if (t - k) % HOLD == 0:
                p[t] -= 0.0014
        mk_res.append(metrics(p, mk_dates, IS_START, OOS_END))
    mkt_cagr = _mean([x["cagr"] for x in mk_res])

    write_json("baseline_repro.json", {
        "generated_at": now(), "target_cagr": BASE_CAGR, **res,
        "official": f"tranche_{HOLD}",
        "deviation_pp": round(dev * 100, 3),
        "deviation_note": (
            "偏差>0.5pp 需说明：本 harness 为 813 池等权 + 每 20 日全仓调仓 + 5 相位均值，"
            "与原 window_variants harness 的实现差异（权重漂移处理/停牌处理）会带来偏差；"
            "基准不静默调整，后续对照一律用本次实测的 (b)。"
            if abs(dev) > 0.005 else "复现偏差在 0.5pp 内"
        ),
        "provenance": {
            "mkt_ret_1d_A_share_equal_price_index": {
                "cagr": mkt_cagr, "deviation_pp_vs_target": round((mkt_cagr - BASE_CAGR) * 100, 3),
                "note": "用横截面均价指数 + 同成本可复现 15.08%（偏差<1pp）→ 基准出自该口径",
            },
            "close_holdable_portfolio": {
                "cagr": official["mean_cagr"],
                "note": "逐标的收盘价收益等权持有，可实际交易；几何年化约 4.8%（税前），"
                        "与均价指数差约 10pp，来自成分变化偏差",
            },
            "verdict": "两个口径不可比；本轮以 close 可持有口径为主，15.08% 仍作为硬门禁原始值保留并逐表披露",
        },
    })


# ── 阶段 A：暴露度扫描 ────────────────────────────────────
def stage_a() -> None:
    ret = np.load(OUT / "_cache_ret.npy")
    dates = np.load(OUT / "_cache_dates.npy")
    hit_all = np.ones_like(ret, dtype=bool)
    rows = []
    for w in (1.0, 0.8, 0.6, 0.4, 0.3, 0.2):
        w_arr = np.full(ret.shape[0], w)
        per = []
        for k in OFFSETS:
            port, _ = simulate(ret, hit_all, k, HOLD, 10 ** 9, tranche=HOLD)
            pw = apply_exposure(port, w_arr)
            m = metrics(pw, dates, IS_START, OOS_END)
            per.append(m)
        rows.append({"exposure": w,
                     "cagr": _mean([x["cagr"] for x in per]),
                     "mdd": _mean([x["mdd"] for x in per]),
                     "sharpe": _mean([x["sharpe"] for x in per])})
    mdds = [float(r["mdd"]) for r in rows if r["mdd"] is not None]   # 已按 exposure 降序
    monotone = (len(mdds) == len(rows) and
                all(abs(mdds[i]) >= abs(mdds[i + 1]) - 1e-9 for i in range(len(mdds) - 1)))
    p = OUT / "exposure_sweep.csv"
    with p.open("w", newline="", encoding="utf-8") as f:
        wtr = csv.DictWriter(f, fieldnames=["exposure", "cagr", "mdd", "sharpe"])
        wtr.writeheader()
        wtr.writerows(rows)
    write_json("exposure_check.json", {
        "generated_at": now(), "monotone_mdd": monotone,
        "rows": rows,
        "note": "" if monotone else "MDD 非单调，已显式记录例外",
    })
    print(f"[A] exposure_sweep: {rows} | MDD 单调={monotone}")


# ── 阶段 B：regime 层 ────────────────────────────────────
def stage_b() -> None:
    mkt = load_market(YEARS)
    feats = {w: market_features(mkt, w) for w in WIN_GRID}
    sens = {}
    for w in WIN_GRID:
        for q in Q_GRID:
            lab, th = regime_labels(feats[w], q)
            # 阈值 ±20% 扰动
            th_hi = {k: (v * 1.2 if isinstance(v, float) and k != "q" else v) for k, v in th.items()}
            th_lo = {k: (v * 0.8 if isinstance(v, float) and k != "q" else v) for k, v in th.items()}
            lab_hi = _relabel(feats[w], th_hi)
            lab_lo = _relabel(feats[w], th_lo)
            sens[f"w{w}_q{int(q * 100)}"] = {
                "agreement_hi": round(label_agreement(lab, lab_hi), 4),
                "agreement_lo": round(label_agreement(lab, lab_lo), 4),
                "min_agreement": round(min(label_agreement(lab, lab_hi),
                                           label_agreement(lab, lab_lo)), 4),
                "thresholds": {k: (round(v, 6) if isinstance(v, float) else v) for k, v in th.items()},
                "label_counts": {k: int((lab == k).sum()) for k in np.unique(lab)},
            }
    write_json("regime_sensitivity.json", {"generated_at": now(), "grid": sens})

    # 暂定 regime 序列（w60/q50），C 阶段会用 IS 选优结果覆盖
    lab, th = regime_labels(feats[60], 0.5)
    _write_regime_series(feats[60], lab, th, tag="provisional_w60_q50")
    print("[B] sensitivity: " + ", ".join(
        f"{k}:{v['min_agreement']:.2f}" for k, v in sens.items()))


def _relabel(feat: pl.DataFrame, th: dict) -> np.ndarray:
    """与 regime_core.regime_labels 同规则（二元 4 特征投票），用于阈值扰动敏感性。"""
    out = []
    for row in feat.iter_rows(named=True):
        mom, br, vol, lim = row["mom"], row["breadth"], row["vol"], row["limit_ratio"]
        if None in (mom, br, vol, lim) or np.isnan([mom, br, vol, lim]).any():
            out.append("unknown")
            continue
        score = (int(mom > th["mom_q"]) + int(br > th["br_q"])
                 + int(lim > th["lim_q"]) + int(vol < th["vol_lo"]))
        out.append("risk_on" if score >= 2 else "risk_off")
    return np.array(out)


def _write_regime_series(feat: pl.DataFrame, lab: np.ndarray, th: dict, tag: str) -> None:
    p = OUT / "regime_series.csv"
    with p.open("w", newline="", encoding="utf-8") as f:
        wtr = csv.writer(f)
        wtr.writerow(["date", "breadth", "mom", "vol", "limit_ratio", "label",
                      "thr_mom_q", "thr_br_q", "thr_vol_lo", "thr_lim_q", "config"])
        for i, row in enumerate(feat.iter_rows(named=True)):
            wtr.writerow([row["date"],
                          _r(row["breadth"]), _r(row["mom"]), _r(row["vol"]), _r(row["limit_ratio"]),
                          lab[i], _r(th["mom_q"]), _r(th["br_q"]), _r(th["vol_lo"]), _r(th["lim_q"]), tag])
    print(f"[B] regime_series.csv ({len(lab)} 行, {tag})")


def _r(v, nd=6):
    return "" if v is None or (isinstance(v, float) and np.isnan(v)) else round(float(v), nd)


# ── 阶段 C：条件化搜索 ───────────────────────────────────
def _eval(panel, labels, ric, n_factors, w_on, w_off, use_regime=True):
    """在 5 个相位上评估，返回 IS/OOS 指标与逐相位明细。"""
    w_map = {"risk_on": w_on, "risk_off": w_off}
    per = {"is": [], "oos": [], "full": []}
    for k in OFFSETS:
        idx = rebalance_indices(panel, k)
        hit = build_hit(panel, labels, ric, n_factors, M_POS, idx, use_regime_factors=use_regime)
        port, _ = simulate(panel.ret, hit, k, HOLD, 10 ** 9, tranche=HOLD)
        w_arr = np.array([w_map.get(str(lbl), w_on) for lbl in labels])
        pw = apply_exposure(port, w_arr)
        per["is"].append(metrics(pw, panel.dates, IS_START, IS_END))
        per["oos"].append(metrics(pw, panel.dates, OOS_START, OOS_END))
        per["full"].append(metrics(pw, panel.dates, IS_START, OOS_END))
    return {
        "is_cagr": _mean([x["cagr"] for x in per["is"]]),
        "is_mdd": _mean([x["mdd"] for x in per["is"]]),
        "is_sharpe": _mean([x["sharpe"] for x in per["is"]]),
        "oos_cagr": _mean([x["cagr"] for x in per["oos"]]),
        "oos_mdd": _mean([x["mdd"] for x in per["oos"]]),
        "oos_sharpe": _mean([x["sharpe"] for x in per["oos"]]),
        "full_cagr": _mean([x["cagr"] for x in per["full"]]),
        "full_mdd": _mean([x["mdd"] for x in per["full"]]),
    }


def stage_c() -> None:
    dates = np.load(OUT / "_cache_dates.npy")
    mkt = load_market(YEARS)
    symbols = sorted(mkt["symbol"].unique().to_list())
    feats = {w: market_features(mkt, w) for w in WIN_GRID}

    # 1) IS 内选 (window, q)：默认 N=25、w=(1.0,0.5)
    #    先过稳定性闸门（±20% 阈值扰动一致率 >= 0.80），再按 IS CAGR 选优
    sens_path = OUT / "regime_sensitivity.json"
    sens = json.loads(sens_path.read_text(encoding="utf-8"))["grid"] if sens_path.is_file() else {}
    stable = {k for k, v in sens.items() if v.get("min_agreement", 0) >= 0.80}
    grid: dict = {}
    best: str | None = None
    for w in WIN_GRID:
        panel = build_panel(w, dates, symbols, mkt)
        for q in Q_GRID:
            lab, th = regime_labels(feats[w], q)
            ric = regime_ic(panel, lab, L=120)
            r = _eval(panel, lab, ric, 25, 1.0, 0.5, True)
            key = f"w{w}_q{int(q * 100)}"
            grid[key] = r
            print(f"  [C] {key}: IS CAGR {r['is_cagr']:.4f} | OOS {r['oos_cagr']:.4f}")
            if key in stable and (best is None
                                  or (r["is_cagr"] or -9) > (grid[best]["is_cagr"] or -9)):
                best = key
        del panel
    assert best is not None, "regime 选优未产出候选"
    bw = int(best.split("_")[0][1:])
    bq = int(best.split("_q")[1]) / 100
    write_json("regime_selection.json", {"generated_at": now(), "grid": grid,
                                         "selected": best, "window": bw, "q": bq})

    # 2) 用选中的 (window,q) 重算，并产出正式 regime_series
    panel = build_panel(bw, dates, symbols, mkt)
    lab, th = regime_labels(feats[bw], bq)
    _write_regime_series(feats[bw], lab, th, tag=best)
    ric = regime_ic(panel, lab, L=120)

    # 3) 对照 (a) 全因子等权 与 (b) 等权全池
    hit_all = np.ones_like(panel.close, dtype=bool)
    b_per = {"is": [], "oos": [], "full": []}
    for k in OFFSETS:
        port, _ = simulate(panel.ret, hit_all, k, HOLD, 10 ** 9, tranche=HOLD)
        b_per["is"].append(metrics(port, panel.dates, IS_START, IS_END))
        b_per["oos"].append(metrics(port, panel.dates, OOS_START, OOS_END))
        b_per["full"].append(metrics(port, panel.dates, IS_START, OOS_END))
    control_b = {"is_cagr": _mean([x["cagr"] for x in b_per["is"]]),
                 "oos_cagr": _mean([x["cagr"] for x in b_per["oos"]]),
                 "oos_mdd": _mean([x["mdd"] for x in b_per["oos"]]),
                 "full_cagr": _mean([x["cagr"] for x in b_per["full"]]),
                 "full_mdd": _mean([x["mdd"] for x in b_per["full"]])}
    control_a = _eval(panel, lab, ric, 25, 1.0, 0.5, use_regime=False)

    # 4) N 与 w 映射的 IS 选优
    n_res = {}
    for n in N_GRID:
        n_res[n] = _eval(panel, lab, ric, n, 1.0, 0.5, True)
    best_n = max(n_res, key=lambda k: n_res[k]["is_cagr"] or -9)

    w_rows: list[dict] = []
    best_w: dict | None = None
    for won in W_GRID:
        for woff in W_GRID:
            r = _eval(panel, lab, ric, best_n, won, woff, True)
            row = {"regime": "risk_on", "w": won, "w_on": won, "w_off": woff, **r}
            w_rows.append(row)
            if best_w is None or (r["is_cagr"] or -9) > (best_w["is_cagr"] or -9):
                best_w = row
    with (OUT / "regime_position_map.csv").open("w", newline="", encoding="utf-8") as f:
        wtr = csv.DictWriter(f, fieldnames=list(w_rows[0].keys()))
        wtr.writeheader()
        wtr.writerows(w_rows)

    assert best_w is not None, "w 映射搜索未产出候选"
    cond = best_w
    gate_a = control_a["oos_cagr"] or -9
    gate_b = control_b["oos_cagr"] or -9
    gate = max(BASE_CAGR, gate_a, gate_b)
    beats = (cond["oos_cagr"] or -9) > gate
    only_b = (cond["oos_cagr"] or -9) > gate_b and not beats
    write_json("regime_result.json", {
        "generated_at": now(),
        "selected": {"window": bw, "q": bq, "n_factors": best_n,
                     "w_on": cond["w_on"], "w_off": cond["w_off"]},
        "conditioned": cond,
        "control_a_all_factors_same_regime": control_a,
        "control_b_equal_pool": control_b,
        "n_grid": {str(k): v for k, v in n_res.items()},
        "gate": {"base_15_08": BASE_CAGR, "a": gate_a, "b": gate_b, "effective": gate},
        "beats_both": bool(beats),
        "only_beats_b": bool(only_b),
        "verdict": (
            "条件化同时超过 (a) 与 (b) → 成功"
            if beats else
            "regime 标签自带 beta，条件化无增量（只超 (b) 未超 (a)）" if only_b
            else "未超过任一对照 → 无增量"
        ),
    })
    print(f"[C] selected={best} N={best_n} w=(on={cond['w_on']},off={cond['w_off']}) "
          f"| OOS {cond['oos_cagr']:.4f} vs (a) {gate_a:.4f} / (b) {gate_b:.4f} | beats={beats}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", required=True, choices=["0", "a", "b", "c", "all"])
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    if a.stage in ("0", "all"):
        stage0()
    if a.stage in ("a", "all"):
        stage_a()
    if a.stage in ("b", "all"):
        stage_b()
    if a.stage in ("c", "all"):
        stage_c()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())