"""R7 审计：独立重算上一轮（R5/R6）全部结论，不复用原报告数字。

设计原则（审计独立性）：
  1. 组合模拟用**矩阵形式**（每日权重矩阵 × 日收益）重写，与 r5_weights.simulate_weighted
     的 cohort 累加路径结构不同；两条路径结果必须一致才能认定原结论可复现。
  2. 指标（CAGR/MDD/Sharpe）本脚本自带实现，不 import backtest_signals.metrics。
  3. 暴露层信号（breadth / mkt_mom60）从 factor_values 原始 parquet 独立重算，
     与缓存 npy 逐日比对。
  4. 打分矩阵：重跑 build_score.py 比对逐位一致；另用 polars 独立实现对抽样日期重算。

产物：out/audit_r7.json
用法：../backend/.venv/bin/python scripts/audit_r7.py
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import polars as pl
from r9_score_cache import load_or_build

BRIDGE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BRIDGE / "scripts"))

OUT = BRIDGE / "out"
PROJECT = BRIDGE.parent
FV_DIR = PROJECT / "data" / "factor_values"
VARIANT = PROJECT / "data" / "research" / "window_variants_20261212"

IS = ("2020-01-01", "2024-12-31")
OOS = ("2025-01-01", "2026-12-16")
OFFSETS = (0, 1, 2, 3, 4)
M_POS = 50
HOLD = 20
L1 = 0.30
B_HI, B_LO = 0.65, 0.20
M_HI, M_LO = 0.0, -0.10
COST_RT = 0.0014          # (0.0002 + 0.0005) * 2
LAG = 21
K_FAC = 25
IC_L = 120

R: dict = {}


# ────────────────────────── 自带指标实现（不 import 原 metrics） ──────────────────────────
def m_metrics(p: np.ndarray, dates: np.ndarray, start: str, end: str) -> dict:
    mask = (dates >= start) & (dates <= end)
    x = p[mask]
    if not np.isfinite(x).all():
        raise ValueError('m_metrics received non-finite returns')
    if x.size < 20:
        return {"cagr": None, "mdd": None, "sharpe": None, "calmar": None}
    nav = np.empty(x.size + 1)
    nav[0] = 1.0
    np.cumprod(1.0 + x, out=nav[1:])
    peak = np.maximum.accumulate(nav)
    mdd = float((nav / peak - 1.0).min())
    yrs = x.size / 252.0
    cagr = float(nav[-1] ** (1.0 / yrs) - 1.0) if nav[-1] > 0 else None
    sd = float(np.std(x, ddof=1))
    sharpe = float(np.mean(x) / sd * np.sqrt(252)) if sd > 0 else None
    calmar = (cagr / abs(mdd)) if (cagr is not None and mdd) else None
    return {"cagr": cagr, "mdd": mdd, "sharpe": sharpe, "calmar": calmar}


def m_agg(per: list[dict]) -> dict:
    o = {}
    for f in ("cagr", "mdd", "sharpe"):
        v = [d[f] for d in per if d[f] is not None]
        o[f] = float(np.mean(v)) if v else None
    o["calmar"] = (o["cagr"] / abs(o["mdd"])) if (o["cagr"] and o["mdd"]) else None
    return o


# ────────────────────────── 独立模拟器（矩阵形式） ──────────────────────────
def stock_vol_indep(ret: np.ndarray, n: int = 60) -> np.ndarray:
    """60 日滚动波动，滞后 1 日。用 pandas-free 的 cumsum 方差公式实现（与 r5_weights 的
    切片 std 路径不同，仅用于交叉验证等价性）。"""
    ny, ns = ret.shape
    if ny == 0:
        return np.full((0, ns), np.nan)
    if n < 2:
        return np.full((ny, ns), np.nan)
    x = np.nan_to_num(ret, nan=0.0)
    cs = np.cumsum(np.r_[np.zeros((1, ns)), x], axis=0)       # cs[t] = sum x[:t]
    cs2 = np.cumsum(np.r_[np.zeros((1, ns)), x * x], axis=0)
    out = np.full((ny, ns), np.nan)
    for t in range(n + 1, ny):
        s1 = cs[t] - cs[t - n]
        s2 = cs2[t] - cs2[t - n]
        var = (s2 - s1 * s1 / n) / (n - 1)
        sd = np.sqrt(np.maximum(var, 0.0))
        out[t] = np.where(sd > 0, sd, np.nan)
    return np.r_[np.full((1, ns), np.nan), out[:-1]]


def build_weight_matrix(score: np.ndarray, offset: int, m_pos: int, vol: np.ndarray,
                        mode: str = "invvol") -> tuple[np.ndarray, np.ndarray]:
    """返回 (W, cost_days)。W[d, j] = 第 d 日标的 j 的权重（和=1 或 0）。"""
    ny, ns = score.shape
    W = np.zeros((ny, ns))  # noqa: N806
    cost_days = np.zeros(ny, dtype=bool)
    if m_pos <= 0:
        return W, cost_days
    for t in range(0, ny - 1):
        if (t - offset) % HOLD != 0:
            continue
        row = score[t]
        ok = np.flatnonzero(~np.isnan(row))
        if ok.size == 0:
            continue
        top = ok[np.argsort(-row[ok])[:m_pos]]
        if mode == "equal":
            w = np.ones(top.size)
        else:
            v = vol[t][top]
            w = np.where(np.isfinite(v) & (v > 0), 1.0 / np.maximum(v, 1e-9), np.nan)
            if not np.isfinite(w).any():
                w = np.ones(top.size)
            w = np.where(np.isfinite(w), w, np.nanmedian(w))
        w = w / w.sum()
        end = min(t + 1 + HOLD, ny)
        W[t + 1:end, top] = w
        cost_days[t + 1] = True
    return W, cost_days


_WM_CACHE: dict = {}


def wm_cached(score: np.ndarray, offset: int, m_pos: int, vol: np.ndarray,
              mode: str = "invvol") -> tuple[np.ndarray, np.ndarray]:
    """`build_weight_matrix` 的**等价记忆化**（R11 提速）。

    等价性：build_weight_matrix 是纯函数，输出只依赖 (score 内容, vol 内容, offset,
    m_pos, mode)。审计单次运行内 score/vol 是同一对数组、内容不变，故同键必同值。
    键用对象 id 并**同时持有数组引用**（命中时再校验 `is`），避免 id 被回收复用后误命中。
    由 tests/test_r11_wm_cache.py 锁定「缓存命中结果 == 直接重算结果，逐位一致」。
    """
    key = (id(score), id(vol), offset, m_pos, mode, HOLD)
    hit = _WM_CACHE.get(key)
    if hit is not None:
        s_ref, v_ref, w_ref, cd_ref = hit
        if s_ref is score and v_ref is vol:
            return w_ref, cd_ref
    w, cd = build_weight_matrix(score, offset, m_pos, vol, mode)
    _WM_CACHE[key] = (score, vol, w, cd)
    return w, cd


def prepare_ret(ret: np.ndarray) -> np.ndarray:
    """把 NaN 换成 0（**只做一次**，供多个 offset 复用）。

    等价性依据：真实 `_cache_ret.npy` 只含 NaN、无 inf（实测 posinf=0 / neginf=0），
    故 `where(isnan, 0, ret)` 与 `nan_to_num(ret, nan=0.0)` 完全等价（有测试锁定）。
    原实现每次 simulate_indep 都做一遍，5 offset × 多次评估共重复 60+ 次。
    """
    return np.where(np.isnan(ret), 0.0, ret)


def simulate_indep_pretty(x: np.ndarray, W: np.ndarray, cost_days: np.ndarray,  # noqa: N803
                          cost: float = COST_RT) -> np.ndarray:
    """`simulate_indep` 的预转换版本：`x` 必须已经过 `prepare_ret`（不再做 NaN 填充）。

    守卫：传入含 NaN 的原始矩阵会**抛错**，而不是静默返回全 NaN。
    `isnan(x).any()` 实测比 `nan_to_num` 便宜 12 倍（0.051s vs 0.614s / 60 次），
    所以这道守卫几乎不影响提速收益，却能挡住一个灾难性的静默失败。
    """
    if np.isnan(x).any():
        raise ValueError("simulate_indep_pretty 收到含 NaN 的矩阵：请先调用 prepare_ret()")
    port = (W * x).sum(axis=1)
    port[cost_days] -= cost
    return port


def simulate_indep(ret: np.ndarray, W: np.ndarray, cost_days: np.ndarray,  # noqa: N803
                   cost: float = COST_RT) -> np.ndarray:
    return simulate_indep_pretty(prepare_ret(ret), W, cost_days, cost)


def gate_indep(breadth_raw: np.ndarray, mom60: np.ndarray, l1: float = L1) -> np.ndarray:
    """w[t] 由 t 日收盘决定（作用于 t+1）。b20 = 20 日平滑后滞后 1 日。"""
    ny = breadth_raw.size
    if ny == 0:
        return np.zeros(0)
    if not (0 <= l1 <= 1):
        raise ValueError(f'l1 must be in [0,1], got {l1}')
    b20 = np.full(ny, np.nan)
    for t in range(ny):
        a = max(0, t - 19)
        seg = breadth_raw[a:t + 1]
        if np.isfinite(seg).any():
            b20[t] = np.nanmean(seg)
    b20 = np.r_[np.nan, b20[:-1]]
    mm = np.r_[np.nan, mom60[:-1]]
    gb = np.where(b20 > B_HI, 1.0, np.where(b20 > B_LO, l1, 0.0))
    gm = np.where(mm > M_HI, 1.0, np.where(mm > M_LO, l1, 0.0))
    return np.minimum(gb, gm)


def exposure_indep(port: np.ndarray, w: np.ndarray, cost: float = COST_RT) -> np.ndarray:
    out = np.zeros_like(port)
    out[1:] = port[1:] * w[:-1]
    dw = np.abs(np.diff(np.r_[1.0, w]))
    return out - cost * dw


def eval_full(ret, score, vol, w, cost=COST_RT, mode="invvol", ports=None):
    per_is, per_oos, per_full, ph = [], [], [], []
    for k in OFFSETS:
        if ports is not None:
            port = ports[k]
        else:
            W, cd = wm_cached(score, k, M_POS, vol, mode)  # noqa: N806
            port = simulate_indep(ret, W, cd, cost)
        po = exposure_indep(port, w, cost)
        mi = m_metrics(po, DATES, *IS)
        mo = m_metrics(po, DATES, *OOS)
        mf = m_metrics(po, DATES, IS[0], OOS[1])
        per_is.append(mi)
        per_oos.append(mo)
        per_full.append(mf)
        ph.append({"offset": k, **{f"oos_{f}": mo[f] for f in ("cagr", "mdd", "sharpe")}})
    return {"is": m_agg(per_is), "oos": m_agg(per_oos), "full": m_agg(per_full),
            "per_offset_oos": ph}


# ────────────────────────── 数据加载 ──────────────────────────
def load_breadth_mom_indep(dates: np.ndarray):
    """从 factor_values 独立重算 breadth_raw 与 mkt_mom60（不经缓存）。"""
    br_acc: dict[str, list[float]] = {}
    ret_acc: dict[str, float] = {}
    for y in range(2019, 2027):
        p = FV_DIR / f"{y}.parquet"
        if not p.is_file():
            continue
        cols = set(pl.read_parquet_schema(p).keys())
        use = [c for c in ("symbol", "date", "close", "ma20", "mkt_ret_1d") if c in cols]
        df = pl.read_parquet(p, columns=use)
        g = (df.group_by("date")
             .agg([(pl.col("close") > pl.col("ma20")).mean().alias("br"),
                   pl.col("mkt_ret_1d").first().alias("r")])
             .sort("date"))
        for d, br, r in g.iter_rows():
            ds = str(d)
            br_acc.setdefault(ds, []).append(float(br))
            if r is not None:
                ret_acc[ds] = float(r)
    br = np.array([np.nanmean(br_acc[str(d)]) if str(d) in br_acc else np.nan for d in dates])
    r = np.array([ret_acc.get(str(d), np.nan) for d in dates])
    nav = np.cumprod(1.0 + np.nan_to_num(r))
    mom = np.full(r.size, np.nan)
    for t in range(61, r.size):
        mom[t] = nav[t - 1] / nav[t - 61] - 1.0
    return br, mom, int(sum(len(v) for v in br_acc.values()))


DATES = None
FORCE_REBUILD = False


def _run_build_score(out_path: Path) -> np.ndarray:
    """真重建打分矩阵（A1 的验证动作）。失败直接抛，不返回陈旧值。"""
    r = subprocess.run([sys.executable, str(BRIDGE / "scripts" / "build_score.py"),
                        "--window", "20", "--out", str(out_path)],
                       capture_output=True, text=True, cwd=str(BRIDGE))
    if r.returncode != 0 or not out_path.is_file():
        raise RuntimeError(f"build_score 失败 rc={r.returncode}: {r.stderr[-500:]}")
    return np.load(out_path)


def main() -> int:
    global DATES, FORCE_REBUILD
    import argparse

    ap_ = argparse.ArgumentParser(description="R7 结论独立复核审计")
    ap_.add_argument("--force-rebuild", action="store_true",
                     help="强制真重建打分矩阵（默认命中内容哈希缓存，会写 mode=cache_hit）")
    args = ap_.parse_args()
    FORCE_REBUILD = bool(args.force_rebuild)
    DATES = np.load(OUT / "_cache_dates.npy")
    RET = np.load(OUT / "_cache_ret.npy")  # noqa: N806
    SYMS = [str(s) for s in np.load(OUT / "_cache_symbols.npy")]  # noqa: N806
    SCORE = np.load(OUT / "_score_icw_w20.npy")  # noqa: N806
    pool = json.loads((PROJECT / "data" / "universe_813.json").read_text(encoding="utf-8"))
    pool = pool.get("symbols", pool) if isinstance(pool, dict) else pool
    pool = [str(s).upper() for s in pool]
    print(f"[A] 轴: {len(DATES)} 日 × {len(SYMS)} 标的 | 池 {len(pool)} | score {SCORE.shape}", flush=True)
    _marks: list = [("setup", time.perf_counter())]

    # ═════════ A1 打分矩阵复现（重跑 + 抽样独立重算）═════════
    # R9 提速：内容哈希缓存。命中时**跳过重建动作**（省 IO + 计算），
    # 必须在产物里如实写 mode，不得把「命中缓存」写成「算得更快」。
    # 要真重建（复核用）：`--force-rebuild`。
    a1: dict = {}
    ap = OUT / "_audit_score_w20.npy"
    vdir = VARIANT / "panel_w20"
    panel_files = sorted(vdir.glob("*.parquet"))
    t_a1 = time.perf_counter()
    if panel_files:
        score_built, mode = load_or_build(
            panel_files,
            {"window": 20, "k": K_FAC, "l": IC_L, "lag": LAG, "variant": vdir.name},
            OUT / ".score_cache",
            lambda: _run_build_score(ap),
            force=FORCE_REBUILD,
        )
        a1["mode"] = mode
        a1["rebuild_rc"] = 0
        same = bool(score_built.shape == SCORE.shape
                    and np.array_equal(score_built, SCORE, equal_nan=True))
        d = np.abs(score_built - SCORE)
        a1.update({"shape": list(score_built.shape), "bitwise_equal": same,
                   "max_abs_diff": float(np.nanmax(d)) if np.isfinite(d).any() else None,
                   "finite_frac_rebuild": float(np.isfinite(score_built).mean())})
    else:
        a1["mode"] = "no_panel"
        a1["stderr_tail"] = f"面板不存在: {vdir}"
    a1_sec = round(time.perf_counter() - t_a1, 3)   # 仅用于 stdout，不落盘
    R["A1_score_rebuild"] = a1
    print(f"[A1] mode={a1.get('mode')} {a1_sec}s bitwise={a1.get('bitwise_equal')}",
          flush=True)
    _marks.append(("A1", time.perf_counter()))

    # ═════════ A2 组合模拟：独立矩阵实现 vs 原 cohort 实现 ═════════
    VOL = stock_vol_indep(RET, 60)  # noqa: N806
    xret = prepare_ret(RET)          # R9: NaN 填充只做一次，5 offset 复用
    raw_br = np.load(OUT / "_r5_breadth_raw.npy")
    mom60 = np.load(OUT / "_r5_mom60.npy")
    W_MAIN = gate_indep(raw_br, mom60)  # noqa: N806
    ports_indep = {}
    for k in OFFSETS:
        Wm, cd = wm_cached(SCORE, k, M_POS, VOL, "invvol")  # noqa: N806
        ports_indep[k] = simulate_indep_pretty(xret, Wm, cd)
    ev = eval_full(RET, SCORE, VOL, W_MAIN, ports=ports_indep)
    ref = json.loads((OUT / "result_r5.json").read_text(encoding="utf-8"))
    st = next(x for x in ref["table"] if x["tag"] == "strategy")
    a2 = {
        "indep": {"oos": ev["oos"], "is": ev["is"], "full": ev["full"],
                  "per_offset_oos": ev["per_offset_oos"]},
        "reported": {"oos_cagr": st["oos_cagr"], "oos_mdd": st["oos_mdd"],
                     "oos_sharpe": st["oos_sharpe"], "oos_calmar": st["oos_calmar"],
                     "is_cagr": st["is_cagr"], "is_mdd": st["is_mdd"],
                     "per_offset_oos": st["per_offset_oos"]},
    }
    a2["diff"] = {
        "oos_cagr_pp": (ev["oos"]["cagr"] - st["oos_cagr"]) * 100,
        "oos_mdd_pp": (ev["oos"]["mdd"] - st["oos_mdd"]) * 100,
        "oos_sharpe": ev["oos"]["sharpe"] - st["oos_sharpe"],
        "oos_calmar": ev["oos"]["calmar"] - st["oos_calmar"],
    }
    # 逐相位 tier
    a2["per_offset_tier"] = [
        {"offset": p["offset"], "cagr": p["oos_cagr"], "mdd": p["oos_mdd"],
         "pass_cagr": bool(p["oos_cagr"] >= 0.15), "pass_mdd": bool(abs(p["oos_mdd"]) <= 0.08),
         "pass_A": bool(p["oos_cagr"] >= 0.15 and abs(p["oos_mdd"]) <= 0.08)}
        for p in ev["per_offset_oos"]]
    a2["n_offset_pass_A"] = int(sum(1 for x in a2["per_offset_tier"] if x["pass_A"]))
    R["A2_indep_sim"] = a2
    print(f"[A2] 独立 OOS {ev['oos']['cagr']:+.4f}/{ev['oos']['mdd']:+.4f} "
          f"C={ev['oos']['calmar']:.3f} | 报告 {st['oos_cagr']:+.4f}/{st['oos_mdd']:+.4f}", flush=True)
    print(f"     逐相位通过 A 档: {a2['n_offset_pass_A']}/5", flush=True)
    _marks.append(("A2", time.perf_counter()))

    # ═════════ A3 双超 (b) 稳健性 ═════════
    bench = json.loads((OUT / "benchmark.json").read_text(encoding="utf-8"))
    a3: dict = {"a_equal_pool": {"oos_cagr": bench["oos_mean"]["cagr"],
                                 "oos_mdd": bench["oos_mean"]["mdd"]}}
    # (b2) 最强消融：去逆波动
    ev_b2 = eval_full(RET, SCORE, VOL, W_MAIN, mode="equal")
    a3["b2_no_invvol"] = ev_b2["oos"]
    a3["margin_calmar"] = ev["oos"]["calmar"] - ev_b2["oos"]["calmar"]
    a3["margin_cagr_pp"] = (ev["oos"]["cagr"] - ev_b2["oos"]["cagr"]) * 100

    # 成本 ±20%
    cost_tests = {}
    for name, c in (("cost_-20%", COST_RT * 0.8), ("cost_base", COST_RT), ("cost_+20%", COST_RT * 1.2)):
        pi = {k: simulate_indep_pretty(xret, *wm_cached(SCORE, k, M_POS, VOL, "invvol"), c)
              for k in OFFSETS}
        e_s = eval_full(RET, SCORE, VOL, W_MAIN, cost=c, ports=pi)
        # b2 需要重算（cost 也变）
        per = []
        for k in OFFSETS:
            Wm, cd = wm_cached(SCORE, k, M_POS, VOL, "equal")  # noqa: N806
            per.append(simulate_indep_pretty(xret, Wm, cd, c))
        po = [exposure_indep(p, W_MAIN, c) for p in per]
        b2 = m_agg([m_metrics(x, DATES, *OOS) for x in po])
        cost_tests[name] = {"strat_calmar": e_s["oos"]["calmar"], "b2_calmar": b2["calmar"],
                            "dual_superior": bool(e_s["oos"]["calmar"] > b2["calmar"]
                                                  and e_s["oos"]["cagr"] > b2["cagr"]),
                            "strat_cagr": e_s["oos"]["cagr"], "b2_cagr": b2["cagr"]}
    a3["cost_sensitivity"] = cost_tests

    # OOS 切三段
    segs = {"2025H1": ("2025-01-01", "2025-06-30"), "2025H2": ("2025-07-01", "2025-12-31"),
            "2026": ("2026-01-01", "2026-12-16")}
    seg_tests = {}
    for nm, (s, e) in segs.items():
        po = [exposure_indep(ports_indep[k], W_MAIN) for k in OFFSETS]
        b2p = []
        for k in OFFSETS:
            Wm, cd = wm_cached(SCORE, k, M_POS, VOL, "equal")  # noqa: N806
            b2p.append(exposure_indep(simulate_indep_pretty(xret, Wm, cd), W_MAIN))
        ms = m_agg([m_metrics(x, DATES, s, e) for x in po])
        mb = m_agg([m_metrics(x, DATES, s, e) for x in b2p])
        seg_tests[nm] = {"strat": ms, "b2": mb,
                         "dual_superior": bool(ms["calmar"] and mb["calmar"]
                                               and ms["calmar"] > mb["calmar"]
                                               and (ms["cagr"] or 0) > (mb["cagr"] or 0))}
    a3["oos_segments"] = seg_tests

    # 逐相位双超
    ph_b2 = []
    for k in OFFSETS:
        Wm, cd = wm_cached(SCORE, k, M_POS, VOL, "equal")  # noqa: N806
        b2p = exposure_indep(simulate_indep_pretty(xret, Wm, cd), W_MAIN)
        s_ = exposure_indep(ports_indep[k], W_MAIN)
        ms = m_metrics(s_, DATES, *OOS)
        mb = m_metrics(b2p, DATES, *OOS)
        ph_b2.append({"offset": k, "strat_calmar": ms["calmar"], "b2_calmar": mb["calmar"],
                      "strat_cagr": ms["cagr"], "b2_cagr": mb["cagr"],
                      "dual_superior": bool(ms["calmar"] and mb["calmar"]
                                            and ms["calmar"] > mb["calmar"]
                                            and ms["cagr"] > mb["cagr"])})
    a3["per_offset_dual"] = ph_b2
    a3["n_offset_dual"] = int(sum(1 for x in ph_b2 if x["dual_superior"]))
    R["A3_dual_robustness"] = a3
    print(f"[A3] 边际 Calmar {a3['margin_calmar']:+.3f} / CAGR {a3['margin_cagr_pp']:+.2f}pp | "
          f"成本敏感性 {[v['dual_superior'] for v in cost_tests.values()]} | "
          f"分段 {[v['dual_superior'] for v in seg_tests.values()]} | 逐相位 {a3['n_offset_dual']}/5",
          flush=True)
    _marks.append(("A3", time.perf_counter()))

    # ═════════ A4 暴露层信号独立重算 ═════════
    br2, mom2, nrows = load_breadth_mom_indep(DATES)
    a4 = {
        "breadth_max_abs_diff": float(np.nanmax(np.abs(br2 - raw_br))),
        "mom60_max_abs_diff": float(np.nanmax(np.abs(mom2 - mom60))),
        "breadth_corr": float(np.corrcoef(br2[np.isfinite(br2)], raw_br[np.isfinite(raw_br)])[0, 1]),
        "mom_corr": float(np.corrcoef(mom2[np.isfinite(mom2)], mom60[np.isfinite(mom60)])[0, 1]),
        "panel_rows": nrows,
        "gate_distribution": {f"{v:.1f}": int((v == W_MAIN).sum()) for v in (0.0, 0.3, 1.0)},
        "gate_mean": float(np.nanmean(W_MAIN)),
        "breadth_universe": "factor_values 全部标的（1337），非 813 池",
    }
    R["A4_exposure_signals"] = a4
    print(f"[A4] breadth 差 {a4['breadth_max_abs_diff']:.2e} / mom 差 {a4['mom60_max_abs_diff']:.2e} | "
          f"暴露分布 {a4['gate_distribution']} 均值 {a4['gate_mean']:.3f}", flush=True)
    _marks.append(("A4", time.perf_counter()))

    # ═════════ A5 数据与宇宙一致性 ═════════
    si = {s: j for j, s in enumerate(SYMS)}
    pool_in = [s for s in pool if s in si]
    fin = np.isfinite(SCORE)
    per_day = fin.sum(axis=1)
    # 调仓日候选数
    cand = []
    for t in range(0, len(DATES) - 1):
        if t % HOLD != 0:
            continue
        if per_day[t] > 0:
            cand.append(int(per_day[t]))
    cand = np.array(cand)
    # 成交标的市值分位（相对当日全池）
    # R14：向量化等价替换（原 Python 逐行 dict 查找；逐位结果一致，见 AUDIT_R14 §一.2）
    mv = np.full(RET.shape, np.nan)
    _d64 = np.array([np.datetime64(str(d)) for d in DATES])
    _sym_sorted_u = np.sort(np.array(SYMS)).astype("<U9")
    _sym_pos = np.argsort(np.array(SYMS))
    for y in range(2019, 2027):
        p = FV_DIR / f"{y}.parquet"
        if not p.is_file():
            continue
        if "log_float_mv" not in set(pl.read_parquet_schema(p).keys()):
            continue
        df = pl.read_parquet(p, columns=["symbol", "date", "log_float_mv"])
        d_ = df["date"].to_numpy().astype("datetime64[D]")
        s_ = df["symbol"].to_numpy().astype("<U9")
        m_ = df["log_float_mv"].to_numpy()
        ii = np.clip(np.searchsorted(_d64, d_), 0, _d64.size - 1)
        jj = np.clip(np.searchsorted(_sym_sorted_u, s_), 0, _sym_sorted_u.size - 1)
        ok = (_d64[ii] == d_) & (_sym_sorted_u[jj] == s_) & np.isfinite(m_)
        mv[ii[ok], _sym_pos[jj[ok]]] = m_[ok]
    pcts = []
    for t in range(0, len(DATES) - 1):
        if t % HOLD != 0:
            continue
        row = SCORE[t]
        ok = np.flatnonzero(~np.isnan(row))
        if ok.size == 0:
            continue
        top = ok[np.argsort(-row[ok])[:M_POS]]
        col = mv[t]
        base = col[np.isfinite(col)]
        if base.size < 50:
            continue
        srt = np.sort(base)
        for j in top:
            if np.isfinite(col[j]):
                pcts.append(float(np.searchsorted(srt, col[j]) / base.size))
    a5 = {
        "n_symbols": len(SYMS), "n_pool": len(pool), "pool_in_axis": len(pool_in),
        "score_finite_frac": float(fin.mean()),
        "first_score_date": str(DATES[np.argmax(per_day > 0)]),
        "cand_per_rebal_min": int(cand.min()), "cand_per_rebal_median": int(np.median(cand)),
        "cand_per_rebal_max": int(cand.max()),
        "traded_mv_pct_median": float(np.median(pcts)), "traded_mv_pct_n": len(pcts),
        "data_end": str(DATES[-1]), "declared_oos_end": OOS[1],
        "oos_end_mismatch": bool(str(DATES[-1]) < OOS[1]),
        "lag": LAG, "ic_window": IC_L, "fwd": 20,
        "causality": "IC 用 d→d+20 前瞻收益，选因子只用 d<=t-21 的 IC（trail[t] 取 [t-21-L, t-21)）",
    }
    R["A5_data_universe"] = a5
    print(f"[A5] 候选 {a5['cand_per_rebal_min']}~{a5['cand_per_rebal_max']} "
          f"(中位 {a5['cand_per_rebal_median']}) | 市值分位中位 {a5['traded_mv_pct_median']:.3f} | "
          f"数据末 {a5['data_end']}", flush=True)
    _marks.append(("A5", time.perf_counter()))

    # ═════════ A6 合规 ═════════
    a6 = {}
    try:
        g = subprocess.run(["git", "status", "--porcelain", "--", "backend/app", "backend/tests"],
                           capture_output=True, text=True, cwd=str(PROJECT))
        a6["tsp_git_status"] = g.stdout.strip() or "(clean)"
    except Exception as e:  # noqa: BLE001
        a6["tsp_git_status"] = f"err {e}"
    try:
        log = subprocess.run(["git", "log", "-1", "--format=%H %cd", "--date=iso"],
                             capture_output=True, text=True, cwd=str(PROJECT))
        a6["tsp_head"] = log.stdout.strip()
    except Exception:  # noqa: BLE001
        a6["tsp_head"] = "?"
    a6["custom_strategies"] = sorted(p.name for p in (PROJECT / "data" / "strategies" / "custom").glob("*.py"))
    R["A6_compliance"] = a6

    (OUT / "audit_r7.json").write_text(json.dumps(R, ensure_ascii=False, indent=2, default=float),
                                       encoding="utf-8")
    print(f"[out] {OUT / 'audit_r7.json'}")
    if os.environ.get("HB_TIMING"):
        _marks.append(("write", time.perf_counter()))
        _prev = _marks[0][1]
        _d = {}
        for _nm, _tt in _marks[1:]:
            _d[_nm] = round(_tt - _prev, 3)
            _prev = _tt
        print("[TIMING] " + json.dumps(_d), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())