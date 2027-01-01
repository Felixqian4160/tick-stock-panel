#!/usr/bin/env python3
"""动态 IC 选因子工程 — 一条命令跑通全流程。

    ic → score/rank → ext+信号+策略 → 注册 → TSP 回测 → 审计门禁 → 报告

用法:
    # 完整跑一个配置（4 个两年区间）
    python -m dynic.pipeline run --w 60 --k 15 --l 250 --m 30 --cap 0.08

    # 只跑指定区间 + 强制重算
    python -m dynic.pipeline run --w 60 --k 15 --l 250 --m 30 --segments s2324,s2526 --force

    # 只做审计（不重跑）
    python -m dynic.pipeline audit --cfg w60_K15L250_o0

    # 列出已有产物
    python -m dynic.pipeline list
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.request
from pathlib import Path

from . import stage1_ic, stage2_score, stage3_setup, stage4_register
from .audit import check_bt, check_ext, fmt, stale_note
from .stage2_score import score_path
from .stage3_setup import cfg_name
from .stage5_backtest import (SEGMENTS, TEST_SEGMENTS, TRAIN_SEGMENTS,
                               run_backtest)

PROJ = Path(__file__).resolve().parents[2]
RUNDIR = PROJ / "data/research/dynic_runs"
DEFAULT_M = 30


def run_dir(cfg: str, m: int, tag: str = "") -> Path:
    """运行目录。M 必须进入目录名——否则不同 M 的结果会静默互相覆盖
    （cfg_name 只编码 W/K/L/offset/smooth/regime，不含 M）。
    tag 用于区分非默认仓位策略等不改 cfg 的实验维度，避免覆盖已冻结的基线产物。"""
    base = cfg if m == DEFAULT_M else f"{cfg}_m{m}"
    return RUNDIR / (f"{base}{tag}" if tag else base)
HEALTH = "http://localhost:3018/health"


def log(m: str) -> None:
    print(m, flush=True)


def tsp_alive() -> bool:
    try:
        with urllib.request.urlopen(HEALTH, timeout=10) as r:
            return r.status == 200
    except Exception:  # noqa: BLE001
        return False


def base_cfg(cfg: str) -> str:
    """去掉运行标签（`name@tag`）—— 标签只区分运行批次，不改变数据来源。"""
    return cfg.split("@", 1)[0]


def ext_dir(cfg: str) -> Path:
    return PROJ / f"data/ext_data/{base_cfg(cfg)}/timeseries"


def _policy_from_args(a: argparse.Namespace) -> tuple[str, dict | None]:
    """仓位策略选择：默认 up_rank_weight（原行为），可切换动态仓位策略。

    动态仓位策略在排名加权之上按实现波动率缩放总预算（budget_scale ≤ 1，
    不加杠杆）。参数名与 data/user_data/position_policies/up_vol_target_rank_weight.py
    的 META 一致。
    """
    policy = getattr(a, "position_policy", "up_rank_weight") or "up_rank_weight"
    if policy == "up_rank_weight":
        return policy, None
    params = {
        "power": 1.0,
        "max_position_pct": getattr(a, "cap", 0.08),
        "target_vol": getattr(a, "policy_target_vol", 0.20),
        "vol_window": 20,
        "min_scale": 0.30,
    }
    return policy, params


def cmd_run(a: argparse.Namespace) -> int:
    rma = getattr(a, "regime_ma", 0)
    rmo = getattr(a, "regime_min_off", 1)
    dmode = getattr(a, "dir_mode", "trailing")
    dwin = getattr(a, "dir_window", 500)
    icr = getattr(a, "ic_regime", "all")
    bma = getattr(a, "bear_ma", 120)
    vq = getattr(a, "veto_fin_q", 0.0)
    ft = getattr(a, "fin_tilt", 0.0)
    rb = getattr(a, "rebal", 20)
    cfg = cfg_name(a.w, a.k, a.l, a.offset, a.smooth, rma, rmo, dmode, dwin,
                   icr, bma, vq, ft, rb)
    segs = [s.strip() for s in a.segments.split(",") if s.strip()]

    # 测试集闸门：2026 是唯一真样本外，参数选择阶段不允许碰。
    tst = [s for s in segs if s in TEST_SEGMENTS]
    if tst and not getattr(a, "allow_test_set", False):
        log(f"[拒绝] {tst} 属于测试集（2026 真样本外）。")
        log("       参数选择只允许用训练/验证段 "
            f"{list(TRAIN_SEGMENTS)}；确需评估请显式加 --allow-test-set")
        return 3

    log("=" * 68)
    log(f"配置: W={a.w} K={a.k} L={a.l} off={a.offset} smooth={a.smooth} "
        f"M={a.m} cap={a.cap} regime="
        f"{f'MA{rma}x{rmo}' if rma else 'off'} dir={dmode}"
        f"{dwin if dmode == 'long' else ''}")
    log(f"cfg = {cfg}")
    if a.l >= a.k:
        log(f"[warn] L={a.l} >= K={a.k}：策略规格要求 L<K，"
            f"L 过大时 IC 回看窗会覆盖全部候选因子，投票退化为等权平均")
    log("=" * 68)

    # 0. 前置
    if not tsp_alive():
        log("[preflight] TSP 不可用（localhost:3018/health）")
        return 2

    # 1-4. 数据与装配
    rc = stage1_ic.run(a.w, range(2019, 2027), a.force)
    if rc != 0:
        return rc
    rc = stage2_score.run(a.w, a.k, a.l, a.offset, a.smooth, a.force, rma, rmo,
                          dmode, dwin, icr, bma, vq, ft, rb)
    if rc != 0:
        return rc
    rc = stage3_setup.run(a.w, a.k, a.l, a.offset, a.smooth, [a.m], a.max_hold,
                          a.force, rma, rmo, dmode, dwin, icr, bma, vq, ft, rb)
    if rc != 0:
        return rc
    rc = stage4_register.run(cfg)
    if rc != 0:
        return rc

    # 5. 回测
    policy, pparams = _policy_from_args(a)
    tag = ""
    if policy != "up_rank_weight":
        tv_int = int(round(float((pparams or {}).get("target_vol", 0.20)) * 100))
        tag = f"_{policy.removeprefix('up_')}_tv{tv_int}"
        log(f"[stage5] 仓位策略 {policy} 参数 {pparams} → 目录后缀 {tag}")
    outdir = run_dir(cfg, a.m, tag)
    results = {}
    for s in segs:
        if s not in SEGMENTS:
            log(f"[stage5] 未知区间 {s}（可选 {list(SEGMENTS)}）")
            return 2
        start, end = SEGMENTS[s]
        log(f"[stage5] {s} {start}~{end}")
        results[s] = run_backtest(cfg, a.m, a.cap, start, end, outdir / f"{s}.json",
                                  policy=policy, policy_params=pparams)
        r = results[s]
        if r.get("ok"):
            log(f"  收益 {r['ret_pct']:+.2f}%  MDD {r['mdd_pct']:.2f}%  "
                f"Sharpe {r['sharpe']:.3f}  成交 {r['trades']}  PF {r['pf']:.3f}")
        else:
            log(f"  失败: {r.get('reason')}")

    # 6. 审计门禁
    log("\n[audit] ext 语义")
    ext_ok, ext_txt = fmt(check_ext(ext_dir(cfg)))
    log(ext_txt)
    parts = sorted(ext_dir(cfg).glob("date=*"))
    ext_start = parts[0].name[5:] if parts else "9999"

    log("\n[audit] 回测结果")
    all_ok = ext_ok
    for s, r in results.items():
        en = stale_note(Path(r["file"])) if r.get("file") else (False, "无结果文件路径")
        ok, txt = fmt(check_bt(r, a.max_hold, ext_start, en))
        all_ok = all_ok and ok
        log(f"  ── {s} ──")
        log(txt)

    # 7. 报告
    report = write_report(cfg, a, segs, results, ext_ok)
    log(f"\n[report] -> {report}")
    log(f"\n{'全部门禁通过 ✓' if all_ok else '存在 FAIL 项，结果不可用 ✗'}")
    return 0 if all_ok else 4


def write_report(cfg: str, a: argparse.Namespace, segs: list[str],
                 results: dict, ext_ok: bool) -> Path:
    outdir = run_dir(cfg, getattr(a, "m", DEFAULT_M))
    outdir.mkdir(parents=True, exist_ok=True)
    lines = [
        f"# 动态 IC 选因子回测报告 — {cfg}",
        "",
        f"- W={a.w} K={a.k} L={a.l} offset={a.offset} smooth={a.smooth} "
        f"M={a.m} cap={a.cap} MAX_HOLD={a.max_hold}",
        "- 业绩来源: TSP 引擎 `/api/backtest/strategy/run`",
        "- 成本: 3bp 手续费 + 5bp 滑点，双边",
        "- 成交: T 日信号 → T+1 开盘",
        "",
        "| 区间 | 收益 | CAGR | MDD | Sharpe | 成交 | 胜率 | PF | 中位持仓 | 最长 | 成本 |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for s in segs:
        r = results.get(s, {})
        if not r.get("ok"):
            lines.append(f"| {s} | FAILED: {r.get('reason', '')[:40]} | | | | | | | | |")
            continue
        lines.append(
            f"| {s} | {r['ret_pct']:+.2f}% | {r['cagr_pct']:+.2f}% | {r['mdd_pct']:.2f}% | "
            f"{r['sharpe']:.3f} | {r['trades']} | {r['win_pct']:.1f}% | {r['pf']:.3f} | "
            f"{r['med_hold']:.0f} | {r['max_hold']} | {r['cost']:,.0f} |")

    # 链式年化
    ok = [results[s] for s in segs if results.get(s, {}).get("ok")]
    if len(ok) == len(segs) and ok:
        tot = 1.0
        for r in ok:
            tot *= 1 + r["ret_pct"] / 100
        yrs = 2 * len(ok)
        lines += ["", f"**链式累计 {((tot - 1) * 100):+.2f}%  年化 {(tot ** (1 / yrs) - 1) * 100:+.2f}%  "
                      f"正段 {sum(1 for r in ok if r['ret_pct'] > 0)}/{len(ok)}"
                      f"（仅含 {','.join(segs)}；全区间对比见 SUMMARY.md）**"]

    lines += ["", "## 审计门禁", "", f"- ext 语义: {'PASS' if ext_ok else 'FAIL'}"]
    for s in segs:
        r = results.get(s, {})
        if r.get("ok"):
            lines.append(f"- {s}: 对账 {r['reconcile']:+.4f} / 同日成交 "
                         f"{r['same_day_entry']}+{r['same_day_exit']} / 最长 {r['max_hold']} 天")

    p = outdir / "REPORT.md"
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    (outdir / "metrics.json").write_text(
        json.dumps({s: results.get(s) for s in segs}, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8")
    return p


def cmd_audit(a: argparse.Namespace) -> int:
    cfg = a.cfg
    log(f"[audit] {cfg}")
    ext_ok, txt = fmt(check_ext(ext_dir(cfg)))
    log(txt)
    d = RUNDIR / cfg
    all_ok = ext_ok
    parts = sorted(ext_dir(cfg).glob("date=*"))
    ext_start = parts[0].name[5:] if parts else "9999"
    for p in sorted(d.glob("s*.json")):
        try:
            raw = json.loads(p.read_text())
        except Exception:  # noqa: BLE001
            continue
        from .stage5_backtest import metrics
        r = metrics(raw)
        en = stale_note(p)
        ok, txt = fmt(check_bt(r, a.max_hold, ext_start, en))
        all_ok = all_ok and ok
        log(f"  ── {p.stem} ──")
        log(txt)
    log(f"\n{'全部通过 ✓' if all_ok else '存在 FAIL ✗'}")
    return 0 if all_ok else 4


def cmd_list(_: argparse.Namespace) -> int:
    if not RUNDIR.exists():
        log("还没有任何运行产物")
        return 0
    for d in sorted(RUNDIR.iterdir()):
        if not d.is_dir():
            continue
        if (d / "REPORT.md").exists():
            tag = "有报告"
        elif (d / "SWEEP.md").exists():
            tag = "有扫描表"
        else:
            tag = "仅原始结果"
        log(f"{d.name:<28} {tag}")
    return 0


def cmd_sweep(a: argparse.Namespace) -> int:
    """批量扫描 W/K/L/M 网格，产出对比表。

    每个组合依次跑 stage2→stage3→stage4→stage5，已存在的阶段自动跳过。
    任何组合的审计 FAIL 都会被记录但不中断整体扫描。
    """
    ws = [int(x) for x in a.w.split(",")]
    ks = [int(x) for x in a.k.split(",")]
    ls = [int(x) for x in a.l.split(",")]
    ms = [int(x) for x in a.m.split(",")]
    segs = [s.strip() for s in a.segments.split(",") if s.strip()]

    combos = [(w, k, l, m) for w in ws for k in ks for l in ls for m in ms
              if (l < k or a.allow_l_ge_k)]
    if not combos:
        log("没有满足 L<K 的组合（如确需 L>=K 请加 --allow-l-ge-k）")
        return 2
    if a.allow_l_ge_k:
        n_ge = sum(1 for _, k, l, _ in combos if l >= k)
        log(f"[warn] 已放开 L<K 约束：{n_ge}/{len(combos)} 个组合满足 L>=K。"
            f"实测 L<K 时 L 只能取 10~30，因子选择几乎每期重抽（Jaccard≈0.09）")
    log(f"扫描 {len(combos)} 个组合 × {len(segs)} 区间")
    if a.dry_run:
        for w, k, l, m in combos:
            log(f"  {cfg_name(w, k, l, a.offset, a.smooth)} M={m}")
        return 0

    if not tsp_alive():
        log("[preflight] TSP 不可用")
        return 2

    def _num(r: dict, key: str, nd: int):
        v = r.get(key)
        return round(float(v), nd) if isinstance(v, (int, float)) else None

    def _one(w: int, k: int, l: int, m: int) -> dict:
        """跑单个组合；任何阶段的失败都返回 status，不抛异常。"""
        rma = getattr(a, "regime_ma", 0)
        rmo = getattr(a, "regime_min_off", 1)
        cfg = cfg_name(w, k, l, a.offset, a.smooth, rma, rmo)
        base = {"cfg": cfg, "w": w, "k": k, "l": l, "m": m}
        steps = (
            ("stage1", lambda: stage1_ic.run(w, range(2019, 2027), False)),
            ("stage2", lambda: stage2_score.run(w, k, l, a.offset, a.smooth, False, rma, rmo)),
            ("stage3", lambda: stage3_setup.run(w, k, l, a.offset, a.smooth, [m],
                                                a.max_hold, False, rma, rmo)),
            ("stage4", lambda: stage4_register.run(cfg)),
        )
        for name, fn in steps:
            rc = fn()
            if rc != 0:
                return {**base, "status": f"{name} rc={rc}"}
        outdir = run_dir(cfg, m)
        per_seg = {}
        for s in segs:
            start, end = SEGMENTS[s]
            per_seg[s] = run_backtest(cfg, m, a.cap, start, end, outdir / f"{s}.json")
        rec = {**base, "status": "ok"}
        for s in segs:
            r = per_seg[s]
            rec[f"{s}_ret"] = _num(r, "ret_pct", 2) if r.get("ok") else None
            rec[f"{s}_mdd"] = _num(r, "mdd_pct", 2) if r.get("ok") else None
            rec[f"{s}_sharpe"] = _num(r, "sharpe", 3) if r.get("ok") else None
        oks = [per_seg[s] for s in segs if per_seg[s].get("ok")]
        if len(oks) == len(segs) and all(_num(r, "ret_pct", 2) is not None for r in oks):
            tot = 1.0
            for r in oks:
                tot *= 1 + float(r["ret_pct"]) / 100
            rec["chain_cagr"] = round((tot ** (1 / (2 * len(oks))) - 1) * 100, 2)
            rec["positive"] = f"{sum(1 for r in oks if float(r['ret_pct']) > 0)}/{len(oks)}"
        return rec

    rows = []
    for i, (w, k, l, m) in enumerate(combos, 1):
        cfg = cfg_name(w, k, l, a.offset, a.smooth,
                       getattr(a, "regime_ma", 0), getattr(a, "regime_min_off", 1))
        log(f"\n[{i}/{len(combos)}] {cfg} M={m}")
        try:
            rec = _one(w, k, l, m)
        except Exception as e:  # noqa: BLE001
            # 单个组合崩溃不能拖垮整批扫描（曾因旧 score 缺 rank 列整批中止）
            rec = {"cfg": cfg, "w": w, "k": k, "l": l, "m": m,
                   "status": f"exception {type(e).__name__}: {e}"[:160]}
        rows.append(rec)
        if rec.get("status") == "ok":
            log(f"  → {rec.get('chain_cagr', 'NA')}%  正段 {rec.get('positive', 'NA')}")
        else:
            log(f"  ✗ {rec['status']}")

    # 落盘
    # 输出目录必须带上网格签名：不同网格共用同一目录会互相覆盖（曾丢掉一批结果）
    grid = (f"W{'-'.join(map(str, ws))}_K{'-'.join(map(str, ks))}"
            f"_L{'-'.join(map(str, ls))}_M{'-'.join(map(str, ms))}")
    outdir = RUNDIR / f"sweep_{grid}_s{a.smooth}_cap{a.cap}"
    outdir.mkdir(parents=True, exist_ok=True)
    import csv as _csv
    keys = ["cfg", "w", "k", "l", "m", "status", "chain_cagr", "positive"] + \
           [f"{s}_{x}" for s in segs for x in ("ret", "mdd", "sharpe")]
    with open(outdir / "sweep.csv", "w", newline="", encoding="utf-8") as fh:
        wtr = _csv.DictWriter(fh, fieldnames=keys, extrasaction="ignore")
        wtr.writeheader()
        for r in rows:
            wtr.writerow(r)
    def _cagr_key(r: dict) -> float:
        v = r.get("chain_cagr")
        return -float(v) if isinstance(v, (int, float)) else 0.0

    ranked = sorted([r for r in rows if isinstance(r.get("chain_cagr"), (int, float))],
                    key=_cagr_key)
    md = ["# 参数扫描结果", "",
          f"- 网格: W={ws} K={ks} L={ls} M={ms}（L<K）",
          f"- 区间: {segs}  成本: 3bp+5bp  cap={a.cap} smooth={a.smooth}", "",
          "| 排名 | cfg | M | 链式年化 | 正段 | " + " | ".join(f"{s}收益" for s in segs) + " |",
          "|---|---|---|---|---|" + "---|" * len(segs)]
    def _cell(v) -> str:
        return "FAIL" if v is None else f"{float(v):+.2f}%"

    for i, r in enumerate(ranked, 1):
        md.append(f"| {i} | {r['cfg']} | {r['m']} | {r['chain_cagr']:+.2f}% | {r.get('positive','')} | "
                  + " | ".join(_cell(r.get(f"{s}_ret")) for s in segs) + " |")
    (outdir / "SWEEP.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    log(f"\n[sweep] -> {outdir / 'SWEEP.md'}")
    # 退出码必须反映真实结果：全部成功才返回 0。
    # 逐组合隔离是为了"一个失败不拖垮整批"，不是为了把失败掩盖成成功。
    n_bad = sum(1 for r in rows if r.get("status") != "ok")
    if n_bad:
        log(f"[sweep] {n_bad}/{len(rows)} 个组合失败，详见 SWEEP.md 与 sweep.csv 的 status 列")
        return 4
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="动态 IC 选因子工程")
    sub = ap.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("run", help="跑完整流水线")
    r.add_argument("--w", type=int, required=True, choices=[20, 60, 120, 250])
    r.add_argument("--k", type=int, required=True)
    r.add_argument("--l", type=int, required=True)
    r.add_argument("--offset", type=int, default=0)
    r.add_argument("--smooth", type=int, default=1)
    r.add_argument("--regime-ma", type=int, default=0,
                   help="市场 regime 闸门：等权净值 > MA(N) 才持仓；0=关闭")
    r.add_argument("--regime-min-off", type=int, default=1,
                   help="迟滞：连续关闭 N 天才停机（1=无迟滞）")
    r.add_argument("--dir-mode", default="trailing",
                   choices=["trailing", "expand", "long"],
                   help="因子方向估计：trailing=当期滚动窗口 IC 符号（已被证伪）；"
                        "expand=决策日之前全部历史；long=长窗口")
    r.add_argument("--dir-window", type=int, default=500,
                   help="dir-mode=long 的方向估计窗口（交易日）")
    r.add_argument("--ic-regime", default="all", choices=["all", "bear"],
                   help="熊市条件化因子选择：bear=决策日为熊市时只用熊市日估因子")
    r.add_argument("--bear-ma", type=int, default=120,
                   help="熊市定义：等权净值 < MA(N)")
    r.add_argument("--veto-fin-q", type=float, default=0.0,
                   help="财务否决闸：财务综合分落在截面后 Q（如 0.2）的股票剔除")
    r.add_argument("--fin-tilt", type=float, default=0.0,
                   help="财务小权重倾斜（0-0.3）：score=(1-w)*原分+w*反向财务分")
    r.add_argument("--position-policy", default="up_rank_weight",
                   help="仓位策略 id（默认 up_rank_weight；动态仓位用 up_vol_target_rank_weight）")
    r.add_argument("--policy-target-vol", type=float, default=0.20,
                   help="动态仓位的目标年化波动（仅 --position-policy 生效时使用）")
    r.add_argument("--rebal", type=int, default=20,
                   help="调仓间隔（交易日，默认 20）；决定 score 刷新频率")
    r.add_argument("--m", type=int, default=30)
    r.add_argument("--cap", type=float, default=0.08)
    r.add_argument("--max-hold", type=int, default=60)
    r.add_argument("--segments", default=",".join(TRAIN_SEGMENTS),
                   help="回测区间；默认只含训练/验证段（2026 是测试集，需 --allow-test-set）")
    r.add_argument("--allow-test-set", action="store_true",
                   help="允许回测 2026 测试集（参数冻结后只应评估一次）")
    r.add_argument("--force", action="store_true")
    r.set_defaults(func=cmd_run)

    au = sub.add_parser("audit", help="只审计已有结果")
    au.add_argument("--cfg", required=True)
    au.add_argument("--max-hold", type=int, default=60)
    au.set_defaults(func=cmd_audit)

    ls = sub.add_parser("list", help="列出已有运行")
    ls.set_defaults(func=cmd_list)

    sw = sub.add_parser("sweep", help="批量扫描 W/K/L/M 网格")
    sw.add_argument("--w", default="60")
    sw.add_argument("--k", default="15,30")
    sw.add_argument("--l", default="20,60,250")
    sw.add_argument("--m", default="30")
    sw.add_argument("--offset", type=int, default=0)
    sw.add_argument("--smooth", type=int, default=1)
    sw.add_argument("--regime-ma", type=int, default=0,
                    help="市场 regime 闸门：等权净值 > MA(N) 才持仓；0=关闭")
    sw.add_argument("--regime-min-off", type=int, default=1,
                    help="迟滞：连续关闭 N 天才停机（1=无迟滞）")
    sw.add_argument("--cap", type=float, default=0.08)
    sw.add_argument("--max-hold", type=int, default=60)
    sw.add_argument("--segments", default=",".join(SEGMENTS))
    sw.add_argument("--dry-run", action="store_true")
    sw.add_argument("--allow-l-ge-k", action="store_true",
                    help="放开 L<K 约束（默认遵守规格；实测 L>=60 才有稳定 alpha）")
    sw.set_defaults(func=cmd_sweep)

    a = ap.parse_args()
    return a.func(a)


if __name__ == "__main__":
    sys.exit(main())
