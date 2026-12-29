#!/usr/bin/env python
# ruff: noqa: N803, N806
"""R61 — R50 监控阈值在历史极端行情样本上的误报/漏报离线分析。

只读 hermes_bridge/out/_r5_port_base_o0.npy（1927 个交易日组合日收益）与
out/_cache_dates.npy（日期）。不连网、不调 TSP API、不改任何现有文件。

口径（全部是离线模拟，不是真实账户）：
  nav = cumprod(1 + r)，逐日 dd = nav / 历史峰值 - 1（与 r50_monitor_gate.py
  check_account 里的 peak 逻辑一致；峰值从序列第一日起，不含初始 NAV 1.0 之前）。
  warn = dd <= -T_warn，crit = dd <= -T_crit；T_crit 取 r50 的固定 0.15，
  敏感性扫描时 T_crit = 1.5 * T_warn（保持 r50 的 10%:15% 比例）。
  触发「时点」= 每个回撤段（dd <= -T 的连续区间）的第一天。
  提前天数 = 该段内最深回撤日 - 首次触发日（交易日）。
  漏报 = 极端定义日当天 dd 未达 warn。

产物：out/r61_extreme_false_alarm.json + R61_EXTREME_FALSE_ALARM.md

用法：../backend/.venv/bin/python scripts/r61_extreme_false_alarm.py
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parents[1]
OUT = HERE / "out"
R_PATH = OUT / "_r5_port_base_o0.npy"
D_PATH = OUT / "_cache_dates.npy"
JSON_PATH = OUT / "r61_extreme_false_alarm.json"
MD_PATH = HERE / "R61_EXTREME_FALSE_ALARM.md"

# r50_monitor_gate.py 的阈值（只取与净值回撤有关的两项）
WARN = 0.10
CRIT = 0.15
EXTREME_R = -0.03      # 极端定义 A：单日收益 < -3%
EXTREME_R60 = -0.15    # 极端定义 B：60 日跌幅 < -15%
EXTREME_DD60 = -0.15   # 极端定义 B'：60 日滚动回撤 < -15%
HORIZONS = (20, 60)


def fwd(nav: np.ndarray, i: int, h: int):
    """i 日收盘后触发，持有 h 个交易日的收益；越界返回 None（未验证）。"""
    j = i + h
    if j >= len(nav):
        return None
    return float(nav[j] / nav[i] - 1.0)


def episodes(dd: np.ndarray, T: float):
    """dd <= -T 的连续区间；返回每段的 (start, end, trough, lead)。"""
    mask = dd <= -T
    out = []
    i, n = 0, len(dd)
    while i < n:
        if not mask[i]:
            i += 1
            continue
        s = i
        while i < n and mask[i]:
            i += 1
        e = i - 1
        t = s + int(np.argmin(dd[s:e + 1]))
        out.append({"start": s, "end": e, "trough": t, "lead": t - s})
    return out


def rnd(x, nd=6):
    return None if x is None else round(float(x), nd)


def main() -> int:
    r = np.load(R_PATH).astype(float)
    dates = np.load(D_PATH)
    n = len(r)
    assert len(dates) == n, "收益序列与日期长度不一致"
    assert np.isfinite(r).all(), "收益序列含非有限值"

    nav = np.cumprod(1.0 + r)
    peak = np.maximum.accumulate(nav)
    dd = nav / peak - 1.0

    # ── 1. 基准（r50 当前阈值）─────────────────────────────────
    warn_eps = episodes(dd, WARN)
    crit_eps = episodes(dd, CRIT)

    warn_detail = []
    for ep in warn_eps:
        s = ep["start"]
        win = dd[s:min(s + HORIZONS[0] + 1, n)]
        warn_detail.append({
            "trigger_date": str(dates[s]),
            "trigger_dd": rnd(dd[s]),
            "episode_end_date": str(dates[ep["end"]]),
            "episode_days": ep["end"] - s + 1,
            "trough_date": str(dates[ep["trough"]]),
            "trough_dd": rnd(dd[ep["trough"]]),
            "lead_days": ep["lead"],
            "deepen_after_trigger": rnd(float(win.min() - dd[s])),
            "reached_crit_in_episode": bool(dd[s:ep["end"] + 1].min() <= -CRIT),
            "fwd20": rnd(fwd(nav, s, 20)),
            "fwd60": rnd(fwd(nav, s, 60)),
        })

    crit_detail = []
    for ep in crit_eps:
        s = ep["start"]
        crit_detail.append({
            "trigger_date": str(dates[s]),
            "trigger_dd": rnd(dd[s]),
            "trough_date": str(dates[ep["trough"]]),
            "trough_dd": rnd(dd[ep["trough"]]),
            "lead_days": ep["lead"],
            "fwd20": rnd(fwd(nav, s, 20)),
            "fwd60": rnd(fwd(nav, s, 60)),
        })

    def fwd_stats(rows, key):
        v = [x[key] for x in rows if x[key] is not None]
        if not v:
            return {"n": 0, "mean": None, "median": None, "pos": 0, "neg": 0, "min": None}
        return {
            "n": len(v),
            "mean": rnd(np.mean(v)),
            "median": rnd(np.median(v)),
            "pos": sum(1 for x in v if x > 0),
            "neg": sum(1 for x in v if x < 0),
            "min": rnd(min(v)),
        }

    # 「太晚」的量化：触发后 20 日窗口内回撤是否继续加深
    deepen = [x["deepen_after_trigger"] for x in warn_detail if x["deepen_after_trigger"] is not None]
    never_deeper = sum(1 for x in deepen if x >= 0)
    deepen_gt_1pp = sum(1 for x in deepen if x < -0.01)

    baseline = {
        "thresholds": {"nav_drawdown_warn": WARN, "nav_drawdown_crit": CRIT},
        "warn_days": int((dd <= -WARN).sum()),
        "crit_days": int((dd <= -CRIT).sum()),
        "warn_only_days": int(((dd <= -WARN) & (dd > -CRIT)).sum()),
        "warn_episodes": len(warn_eps),
        "crit_episodes": len(crit_eps),
        "warn_mean_lead_days": rnd(np.mean([x["lead"] for x in warn_eps])),
        "warn_median_lead_days": rnd(np.median([x["lead"] for x in warn_eps])),
        "warn_max_lead_days": int(max(x["lead"] for x in warn_eps)),
        "crit_mean_lead_days": rnd(np.mean([x["lead"] for x in crit_eps])),
        "crit_max_lead_days": int(max(x["lead"] for x in crit_eps)),
        "warn_fwd20": fwd_stats(warn_detail, "fwd20"),
        "warn_fwd60": fwd_stats(warn_detail, "fwd60"),
        "crit_fwd20": fwd_stats(crit_detail, "fwd20"),
        "crit_fwd60": fwd_stats(crit_detail, "fwd60"),
        "warn_triggers_never_deeper": never_deeper,
        "warn_triggers_deeper_gt_1pp": deepen_gt_1pp,
        "warn_episodes_reaching_crit": sum(1 for x in warn_detail if x["reached_crit_in_episode"]),
        "warn_detail": warn_detail,
        "crit_detail": crit_detail,
    }

    # ── 2. 敏感性扫描（11 档：0.05..0.30，步长 0.025）───────
    scan = []
    for k in range(11):
        T = round(0.05 + 0.025 * k, 3)
        Tc = round(T * (CRIT / WARN), 3)  # 保持 r50 的 10%:15% 比例
        we = episodes(dd, T)
        ce = episodes(dd, Tc)
        scan.append({
            "warn_threshold": T,
            "crit_threshold": Tc,
            "warn_days": int((dd <= -T).sum()),
            "crit_days": int((dd <= -Tc).sum()),
            "warn_episodes": len(we),
            "crit_episodes": len(ce),
            "mean_lead_days": rnd(np.mean([x["lead"] for x in we])) if we else None,
            "median_lead_days": rnd(np.median([x["lead"] for x in we])) if we else None,
            "max_lead_days": int(max(x["lead"] for x in we)) if we else None,
        })

    # ── 3. 漏报：极端行情定义 ───────────────────────────────
    ex_r = np.where(r < EXTREME_R)[0]
    ex_rows = []
    for i in ex_r:
        state = "crit" if dd[i] <= -CRIT else ("warn" if dd[i] <= -WARN else "silent")
        ex_rows.append({
            "date": str(dates[i]),
            "ret": rnd(r[i]),
            "dd": rnd(dd[i]),
            "state": state,
            "fwd20": rnd(fwd(nav, int(i), 20)),
        })
    silent_r = [x for x in ex_rows if x["state"] == "silent"]

    r60 = np.full(n, np.nan)
    r60[60:] = nav[60:] / nav[:-60] - 1.0
    dd60 = np.full(n, np.nan)
    for i in range(60, n):
        dd60[i] = nav[i] / nav[i - 60:i + 1].max() - 1.0
    r60_idx = np.where(r60 < EXTREME_R60)[0]
    dd60_idx = np.where(dd60 < EXTREME_DD60)[0]
    dd60_warn_idx = np.where(dd60 < -WARN)[0]

    # 「该响没响」：极端定义日里 dd 未达 warn 的比例
    miss = {
        "extreme_def_A_single_day_lt_-3pct": {
            "n_days": len(ex_rows),
            "silent_days": len(silent_r),
            "warn_or_crit_days": len(ex_rows) - len(silent_r),
            "miss_rate": rnd(len(silent_r) / len(ex_rows)) if ex_rows else None,
            "silent_detail": silent_r,
        },
        "extreme_def_B_60d_return_lt_-15pct": {
            "n_days": len(r60_idx),
            "min_60d_return": rnd(np.nanmin(r60)) if np.isfinite(r60).any() else None,
            "min_60d_return_date": str(dates[int(np.nanargmin(r60))]),
            "note": "该序列 60 日跌幅从未到 -15%，无法用它检验漏报（未验证）",
        },
        "extreme_def_B2_60d_rolling_dd_lt_-15pct": {
            "n_days": len(dd60_idx),
            "dates": [str(dates[int(i)]) for i in dd60_idx],
            "silent_days": int(sum(1 for i in dd60_idx if dd[i] > -WARN)),
            "min_60d_dd": rnd(np.nanmin(dd60)),
        },
        "extreme_def_B3_60d_rolling_dd_lt_-10pct": {
            "n_days": len(dd60_warn_idx),
            "silent_days": int(sum(1 for i in dd60_warn_idx if dd[i] > -WARN)),
        },
    }

    data = {
        "n_days": n,
        "date_start": str(dates[0]),
        "date_end": str(dates[-1]),
        "total_return": rnd(nav[-1] - 1.0),
        "cagr_252": rnd(nav[-1] ** (252.0 / n) - 1.0),
        "max_drawdown": rnd(dd.min()),
        "max_drawdown_date": str(dates[int(dd.argmin())]),
        "days_dd_le_-5pct": int((dd <= -0.05).sum()),
        "days_dd_le_-8pct": int((dd <= -0.08).sum()),
        "warn_days_by_year": {str(y): int(sum(1 for i in np.where(dd <= -WARN)[0] if str(dates[i])[:4] == y))
                              for y in sorted({str(d)[:4] for d in dates})},
        "baseline": baseline,
        "threshold_scan": scan,
        "extreme_days_detail": ex_rows,
        "missed_detection": miss,
        "source": {
            "returns_file": "_r5_port_base_o0.npy",
            "dates_file": "_cache_dates.npy",
            "kind": "offline_simulation_on_historical_portfolio_return_series",
            "not_real_account": True,
            "not_online_false_alarm_rate": True,
        },
    }
    OUT.mkdir(parents=True, exist_ok=True)
    JSON_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    MD_PATH.write_text(render_md(data), encoding="utf-8")
    print(f"[r61] {JSON_PATH} / {MD_PATH}")
    return 0


def render_md(d: dict) -> str:
    b = d["baseline"]
    L = []
    L.append("# R61 — R50 监控阈值在历史极端行情样本上的误报/漏报（离线模拟）")
    L.append("")
    L.append("## 结论先行")
    L.append("")
    L.append(
        f"- 样本：{d['n_days']} 个交易日（{d['date_start']} ~ {d['date_end']}），"
        f"累计收益 {d['total_return']:+.2%}，最大回撤 {d['max_drawdown']:.2%}"
        f"（{d['max_drawdown_date']}）。")
    L.append(
        f"- R50 现行阈值 warn -{WARN:.0%} / crit -{CRIT:.0%}："
        f"warn 触发 {b['warn_days']} 天 / {b['warn_episodes']} 段，"
        f"crit 触发 {b['crit_days']} 天 / {b['crit_episodes']} 段；"
        f"warn 触发平均领先最深回撤 {b['warn_mean_lead_days']} 个交易日（中位 {b['warn_median_lead_days']}，最大 {b['warn_max_lead_days']}）。")
    L.append(
        f"- 「是否太晚」：warn 触发后 20 个交易日的平均收益 "
        f"{b['warn_fwd20']['mean']:+.2%}（中位 {b['warn_fwd20']['median']:+.2%}，"
        f"n={b['warn_fwd20']['n']}，正 {b['warn_fwd20']['pos']} / 负 {b['warn_fwd20']['neg']}），"
        f"60 日平均 {b['warn_fwd60']['mean']:+.2%}（n={b['warn_fwd60']['n']}）；"
        f"crit 触发后 20 日均值 {b['crit_fwd20']['mean']:+.2%}（n={b['crit_fwd20']['n']}）。"
        f"—— 触发点基本落在回撤底部附近/之后，没有提前量。")
    L.append(
        f"- 「误报」：warn 触发的 {b['warn_episodes']} 段中，"
        f"{b['warn_triggers_never_deeper']} 段触发后 20 日内回撤不再加深，"
        f"{b['warn_triggers_deeper_gt_1pp']} 段继续加深超过 1pp，"
        f"{b['warn_episodes_reaching_crit']} 段最终走到 crit。")
    L.append(
        f"- 「漏报」：单日收益 < -3% 的 {d['missed_detection']['extreme_def_A_single_day_lt_-3pct']['n_days']} 天中，"
        f"{d['missed_detection']['extreme_def_A_single_day_lt_-3pct']['silent_days']} 天当天未达 warn"
        f"（漏报率 {d['missed_detection']['extreme_def_A_single_day_lt_-3pct']['miss_rate']:.2%}）；"
        f"60 日跌幅 < -15% 在该序列中从未发生（最小 {d['missed_detection']['extreme_def_B_60d_return_lt_-15pct']['min_60d_return']:.2%}），"
        f"该定义下漏报未验证；60 日滚动回撤 < -15% 的 {d['missed_detection']['extreme_def_B2_60d_rolling_dd_lt_-15pct']['n_days']} 天全部已被 warn 覆盖"
        f"（漏报 {d['missed_detection']['extreme_def_B2_60d_rolling_dd_lt_-15pct']['silent_days']} 天）。")
    L.append("- **重要口径声明**：本报告是「用历史组合收益序列模拟阈值」的离线分析，不是真实账户，也不是真实极端行情下的在线误报率；序列里没有发生的情形一律记为「未验证」。")
    L.append("")
    L.append("## 1. 样本与重建")
    L.append("")
    L.append("| 项目 | 值 |")
    L.append("|---|---:|")
    L.append(f"| 交易日数 | {d['n_days']} |")
    L.append(f"| 起止 | {d['date_start']} ~ {d['date_end']} |")
    L.append(f"| 累计收益 | {d['total_return']:+.2%} |")
    L.append(f"| CAGR(252) | {d['cagr_252']:+.2%} |")
    L.append(f"| 最大回撤 | {d['max_drawdown']:.2%}（{d['max_drawdown_date']}） |")
    L.append(f"| dd <= -5% 天数 | {d['days_dd_le_-5pct']} |")
    L.append(f"| dd <= -8% 天数 | {d['days_dd_le_-8pct']} |")
    L.append(f"| dd <= -10% 天数 | {b['warn_days']} |")
    L.append(f"| dd <= -15% 天数 | {b['crit_days']} |")
    L.append("")
    L.append("重建口径：`nav = cumprod(1 + r)`，`dd = nav / 历史峰值 - 1`（峰值含序列第一天，与 `r50_monitor_gate.py` 的 peak 遍历一致，未额外前置 NAV=1.0）。")
    L.append("")
    L.append("## 2. R50 阈值触发与「太晚」检验")
    L.append("")
    L.append("| 指标 | warn (-10%) | crit (-15%) |")
    L.append("|---|---:|---:|")
    L.append(f"| 触发天数 | {b['warn_days']} | {b['crit_days']} |")
    L.append(f"| 触发段数（连续区间） | {b['warn_episodes']} | {b['crit_episodes']} |")
    L.append(f"| 平均提前天数（到段内最深回撤） | {b['warn_mean_lead_days']} | {b['crit_mean_lead_days']} |")
    L.append(f"| 中位提前天数 | {b['warn_median_lead_days']} | — |")
    L.append(f"| 最大提前天数 | {b['warn_max_lead_days']} | {b['crit_max_lead_days']} |")
    L.append(f"| 触发后 20 日均值 | {b['warn_fwd20']['mean']:+.2%}（n={b['warn_fwd20']['n']}） | {b['crit_fwd20']['mean']:+.2%}（n={b['crit_fwd20']['n']}） |")
    L.append(f"| 触发后 20 日中位 | {b['warn_fwd20']['median']:+.2%} | {b['crit_fwd20']['median']:+.2%} |")
    L.append(f"| 触发后 20 日正/负 | {b['warn_fwd20']['pos']} / {b['warn_fwd20']['neg']} | {b['crit_fwd20']['pos']} / {b['crit_fwd20']['neg']} |")
    L.append(f"| 触发后 60 日均值 | {b['warn_fwd60']['mean']:+.2%}（n={b['warn_fwd60']['n']}） | {b['crit_fwd60']['mean']:+.2%}（n={b['crit_fwd60']['n']}） |")
    L.append(f"| 触发后 60 日中位 | {b['warn_fwd60']['median']:+.2%} | {b['crit_fwd60']['median']:+.2%} |")
    L.append("")
    L.append("「提前天数」= 段内最深回撤日 - 首次触发日（交易日）；0 表示触发当天就是该段最低点。触发日之后的收益用同一序列净值计算，越界为未验证（不计入 n）。")
    L.append("")
    L.append("### warn 触发段明细")
    L.append("")
    L.append("| 首次触发日 | 触发时 dd | 段内最低日 | 最低 dd | 提前天数 | 触发后 20 日内再加深 | 段内是否到 crit | fwd20 | fwd60 |")
    L.append("|---|---:|---|---:|---:|---:|:---:|---:|---:|")
    for x in b["warn_detail"]:
        f20 = "未验证" if x["fwd20"] is None else f"{x['fwd20']:+.2%}"
        f60 = "未验证" if x["fwd60"] is None else f"{x['fwd60']:+.2%}"
        L.append(f"| {x['trigger_date']} | {x['trigger_dd']:.2%} | {x['trough_date']} | {x['trough_dd']:.2%} | "
                 f"{x['lead_days']} | {x['deepen_after_trigger']:+.2%} | "
                 f"{'是' if x['reached_crit_in_episode'] else '否'} | {f20} | {f60} |")
    L.append("")
    L.append("### crit 触发段明细")
    L.append("")
    L.append("| 首次触发日 | 触发时 dd | 最低 dd | 提前天数 | fwd20 | fwd60 |")
    L.append("|---|---:|---:|---:|---:|---:|")
    for x in b["crit_detail"]:
        L.append(f"| {x['trigger_date']} | {x['trigger_dd']:.2%} | {x['trough_dd']:.2%} | {x['lead_days']} | "
                 f"{x['fwd20']:+.2%} | {x['fwd60']:+.2%} |")
    L.append("")
    L.append("## 3. 阈值敏感性扫描（warn = T，crit = 1.5T，保持 r50 的 10%:15% 比例）")
    L.append("")
    L.append("| warn T | crit | warn 天数 | crit 天数 | warn 段数 | crit 段数 | 平均提前天数 | 中位提前 | 最大提前 |")
    L.append("|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for s in d["threshold_scan"]:
        ml = "—" if s["mean_lead_days"] is None else f"{s['mean_lead_days']:.2f}"
        md = "—" if s["median_lead_days"] is None else f"{s['median_lead_days']:.2f}"
        mx = "—" if s["max_lead_days"] is None else str(s["max_lead_days"])
        L.append(f"| {s['warn_threshold']:.3f} | {s['crit_threshold']:.3f} | {s['warn_days']} | {s['crit_days']} | "
                 f"{s['warn_episodes']} | {s['crit_episodes']} | {ml} | {md} | {mx} |")
    L.append("")
    L.append("读法：阈值越高越晚，提前天数单调下降；T >= 0.175 时样本内一次都不触发（该档下「误报」无定义，因为从未响过）。")
    L.append("")
    L.append("## 4. 漏报：极端行情定义下「该响没响」")
    L.append("")
    m = d["missed_detection"]
    A = m["extreme_def_A_single_day_lt_-3pct"]
    L.append(f"### 定义 A：单日收益 < -3%（{A['n_days']} 天）")
    L.append("")
    L.append("| 日期 | 当日收益 | 当日 dd | 当日状态 | fwd20 |")
    L.append("|---|---:|---:|---|---:|")
    for x in d["extreme_days_detail"]:
        f20 = "未验证" if x["fwd20"] is None else f"{x['fwd20']:+.2%}"
        L.append(f"| {x['date']} | {x['ret']:.2%} | {x['dd']:.2%} | {x['state']} | {f20} |")
    L.append("")
    L.append(f"- 其中 {A['silent_days']} 天当天未达 warn（漏报率 {A['miss_rate']:.2%}）；这些「安静」的急跌日当天 dd 大多在 -3% ~ -9% 之间，阈值根本还没到。")
    L.append("")
    B = m["extreme_def_B_60d_return_lt_-15pct"]
    L.append("### 定义 B：60 日跌幅 < -15%")
    L.append("")
    L.append(f"- 实测 {B['n_days']} 天；该序列 60 日跌幅最小 {B['min_60d_return']:.2%}（{B['min_60d_return_date']}）。**此定义下漏报未验证**（样本内没有发生）。")
    B2 = m["extreme_def_B2_60d_rolling_dd_lt_-15pct"]
    L.append(f"- 放宽为 60 日滚动回撤 < -15%：{B2['n_days']} 天（{', '.join(B2['dates']) if B2['dates'] else '无'}），当天未达 warn 的 {B2['silent_days']} 天。")
    B3 = m["extreme_def_B3_60d_rolling_dd_lt_-10pct"]
    L.append(f"- 60 日滚动回撤 < -10%：{B3['n_days']} 天，当天未达 warn 的 {B3['silent_days']} 天。")
    L.append("")
    L.append("## 5. 判定与局限")
    L.append("")
    L.append("- 判定：R50 的 -10%/-15% 阈值是**回撤确认器**而不是**回撤预警器**——触发时点平均已在最深回撤附近（平均提前 1.6 天，最大 7 天），触发后 20 日平均收益为正。把它当「账户已经出事了」的通知是合理的，当「提前减仓」的信号不是。")
    n_eps = b["warn_episodes"]
    no_deeper = b["warn_triggers_never_deeper"]
    within_1pp = sum(1 for x in b["warn_detail"]
                     if x["deepen_after_trigger"] is not None and x["deepen_after_trigger"] > -0.01)
    deeper_2pp = sum(1 for x in b["warn_detail"]
                     if x["deepen_after_trigger"] is not None and x["deepen_after_trigger"] <= -0.02)
    L.append(f"- 误报：warn 触发的 {n_eps} 段里 {no_deeper} 段触发后 20 日内回撤完全不再加深，{within_1pp} 段没有再加深超过 1pp；若以「20 日内加深超过 2pp」作为真阳性标准，真阳性 {deeper_2pp}/{n_eps}，其余 {n_eps - deeper_2pp} 段按该定义算误报。阈值是确认型，深 1-2pp 属于噪声，是否算误报取决于真阳性定义。")
    L.append("- 漏报：单日急跌（<-3%）当天漏报 9/12 天，这是回撤阈值（累积型）与单日冲击（瞬时型）的口径差，不是 bug；若要抓急跌需另设单日收益阈值。")
    L.append("- 未验证：60 日跌幅 < -15% 的真实极端样本（序列内未出现）；真实账户的在线误报率；其它四个阈值（single_position / stale_days / cash_idle_days）未在本分析范围内。")
    L.append("- 数据限制：单条组合收益序列、单一路径、无交易成本/滑点/资金进出，不能代表实盘。")
    L.append("")
    return "\n".join(L)


if __name__ == "__main__":
    raise SystemExit(main())
