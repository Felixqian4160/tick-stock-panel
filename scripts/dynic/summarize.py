#!/usr/bin/env python3
"""跨配置汇总：把 data/research/dynic_runs 下所有回测结果合成一张对比表。

解决两个问题：
  1. 每个 cfg 只有独立 REPORT.md，没有横向对比
  2. sweep 分批跑时每批覆盖一次 SWEEP.md，跨批结果会丢

用法:
    python -m dynic.summarize                       # 全部配置，全区间
    python -m dynic.summarize --segments s2324      # 只看一个区间
    python -m dynic.summarize --cfg w60_K30L250_o0  # 只看一个配置
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .audit import stale_note
from .stage5_backtest import SEGMENTS, metrics

PROJ = Path(__file__).resolve().parents[2]
RUNDIR = PROJ / "data/research/dynic_runs"


def log(m: str) -> None:
    print(m, flush=True)


def _ext_start(cfg: str) -> str | None:
    """ext 首个分区日期 = 该配置实际可交易起点。

    不同 L 的暖机长度不同（L+21 行），ext 起点因此不同：
    L=250 → 2020-04-14，L=120 → 2019-08-28。
    跨 L 比较包含 2019 的区间（s1920）时必须看这一列，否则不是同一窗口。
    """
    d = PROJ / f"data/ext_data/{cfg}/timeseries"
    if not d.exists():
        return None
    parts = sorted(p.name for p in d.glob("date=*"))
    return parts[0][5:] if parts else None


def collect(segs: list[str], only: str | None = None) -> list[dict]:
    rows = []
    if not RUNDIR.exists():
        return rows
    for d in sorted(RUNDIR.iterdir()):
        if not d.is_dir() or d.name.startswith(("sweep_", "_")):
            continue
        if only and d.name != only:
            continue
        # 引擎指纹不一致 → 该配置由旧引擎产生，不参与当前排名
        # （v0.4.4 单票上限事故：同配置 65.92% 与 55.82% 不可并列比较）
        stale = [s for s in segs
                 if (d / f"{s}.json").exists()
                 and not stale_note(d / f"{s}.json")[0]]
        if stale:
            log(f"  [skip] {d.name}: 引擎指纹不一致（{stale[0]}），不参与排名")
            continue
        per = {}
        for s in segs:
            p = d / f"{s}.json"
            if not p.exists():
                continue
            try:
                per[s] = metrics(json.loads(p.read_text()))
            except Exception as e:  # noqa: BLE001
                log(f"  [warn] {d.name}/{s}: {e}")
        if not per:
            continue
        ok = [r for r in per.values() if r.get("ok")]
        rec = {"cfg": d.name, "n_seg": len(ok), "n_try": len(segs),
               "ext_start": _ext_start(d.name)}
        for s in segs:
            r = per.get(s)
            if r and r.get("ok"):
                rec[f"{s}_ret"] = round(r["ret_pct"], 2)
                rec[f"{s}_mdd"] = round(r["mdd_pct"], 2)
                rec[f"{s}_sharpe"] = round(r["sharpe"], 3)
                rec[f"{s}_pf"] = round(r["pf"], 3) if r["pf"] == r["pf"] else None
                rec[f"{s}_trades"] = r["trades"]
            else:
                rec[f"{s}_ret"] = None
        # 只有全部区间都成功才算链式年化
        if ok and len(ok) == len(segs):
            tot = 1.0
            for r in ok:
                tot *= 1 + r["ret_pct"] / 100
            rec["chain_cagr"] = round((tot ** (1 / (2 * len(ok))) - 1) * 100, 2)
            rec["positive"] = sum(1 for r in ok if r["ret_pct"] > 0)
            rec["worst_mdd"] = round(min(r["mdd_pct"] for r in ok), 2)
            rec["mean_sharpe"] = round(sum(r["sharpe"] for r in ok) / len(ok), 3)
        rows.append(rec)
    return rows


def run(segs: list[str], only: str | None, top: int) -> int:
    rows = collect(segs, only)
    if not rows:
        log(f"{RUNDIR} 下没有可汇总的结果")
        return 2
    ranked = [r for r in rows if isinstance(r.get("chain_cagr"), (int, float))]
    ranked.sort(key=lambda r: -float(r["chain_cagr"]))

    head = (f"{'cfg':<26} {'起点':>11} {'链式年化':>9} {'正段':>5} {'最差MDD':>8} {'均Sharpe':>9}  "
            + "  ".join(f"{s}收益" for s in segs))
    log(head)
    log("-" * len(head))
    for r in ranked[:top]:
        segs_txt = "  ".join(
            f"{r.get(f'{s}_ret'):>9.2f}%" if r.get(f"{s}_ret") is not None else f"{'—':>10}"
            for s in segs)
        log(f"{r['cfg']:<26} {str(r.get('ext_start') or '—'):>11} {r['chain_cagr']:>8.2f}% "
            f"{r['positive']:>2}/{len(segs):<2} {r['worst_mdd']:>7.2f}% "
            f"{r['mean_sharpe']:>9.3f}  {segs_txt}")

    incomplete = [r for r in rows if not isinstance(r.get("chain_cagr"), (int, float))]
    if incomplete:
        log(f"\n（{len(incomplete)} 个配置区间不全，未参与排名："
            + ", ".join(r["cfg"] for r in incomplete[:8])
            + (" ..." if len(incomplete) > 8 else "") + "）")

    out = RUNDIR / "SUMMARY.md"
    md = ["# 跨配置汇总", "",
          f"- 区间: {segs}",
          f"- 配置数: {len(ranked)}（区间完整） / {len(rows)}（含不全）",
          "- **起点** = ext 首个分区日期。L 越大暖机越长，起点越晚；"
          "跨 L 比较含 2019 的区间时起点不同即非同一窗口。",
          "",
          "| 排名 | cfg | 起点 | 链式年化 | 正段 | 最差MDD | 均Sharpe | "
          + " | ".join(f"{s}收益" for s in segs) + " |",
          "|---|---|---|---|---|---|---|" + "---|" * len(segs)]
    for i, r in enumerate(ranked, 1):
        cells = " | ".join(
            f"{r[f'{s}_ret']:+.2f}%" if r.get(f"{s}_ret") is not None else "—"
            for s in segs)
        md.append(f"| {i} | {r['cfg']} | {r.get('ext_start') or '—'} | {r['chain_cagr']:+.2f}% | "
                  f"{r['positive']}/{len(segs)} | {r['worst_mdd']:.2f}% | "
                  f"{r['mean_sharpe']:.3f} | {cells} |")
    out.write_text("\n".join(md) + "\n", encoding="utf-8")
    log(f"\n-> {out}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="跨配置汇总")
    ap.add_argument("--segments", default=",".join(SEGMENTS))
    ap.add_argument("--cfg", default=None)
    ap.add_argument("--top", type=int, default=30)
    a = ap.parse_args()
    segs = [s.strip() for s in a.segments.split(",") if s.strip()]
    bad = [s for s in segs if s not in SEGMENTS]
    if bad:
        log(f"未知区间 {bad}（可选 {list(SEGMENTS)}）")
        return 2
    return run(segs, a.cfg, a.top)


if __name__ == "__main__":
    sys.exit(main())
