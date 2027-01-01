#!/usr/bin/env python3
"""R140 —— 报告数字交叉核对脚本（goal 新要求：定稿前跑交叉核对，不通过不出报告）。

核对 REPORT_SUMMARY_R90_R*.md 里六项数字在各处是否一致：
  HEAD / ahead / pytest / wiki 源 md / 搜索预算 / PR head

用法：
  ../backend/.venv/bin/python scripts/r140_cross_check.py            # 自动取最新 REPORT_SUMMARY_R90_R*.md
  ../backend/.venv/bin/python scripts/r140_cross_check.py --file REPORT_SUMMARY_R90_R138.md
退出码：0 = 全部一致；2 = 有不一致。
"""
from __future__ import annotations

import argparse
import re
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]


def _latest() -> Path:
    cands = sorted(HERE.glob("REPORT_SUMMARY_R90_R*.md"),
                   key=lambda p: int(re.search(r"_R(\d+)\.md$", p.name).group(1)))
    return cands[-1]


def _uniq(vals: list[str]) -> list[str]:
    return sorted(set(vals))


def check(path: Path) -> list[str]:
    txt = path.read_text(encoding="utf-8")
    bad: list[str] = []

    # HEAD（报告时点）：标题行 / §3 表 / PR 行 三处
    head_hdr = re.findall(r"HEAD `([0-9a-f]{8})`（报告时点）", txt)
    head_tbl = re.findall(r"\| HEAD / 工作区 \| `([0-9a-f]{8})`（报告时点）", txt)
    pr_head = re.findall(r"报告时点 `([0-9a-f]{8})`", txt)
    for name, v in (("HEAD 标题", head_hdr), ("HEAD §3表", head_tbl), ("PR head", pr_head)):
        if len(_uniq(v)) > 1:
            bad.append(f"{name} 不一致: {_uniq(v)}")
    if head_hdr and head_tbl and _uniq(head_hdr) != _uniq(head_tbl):
        bad.append(f"HEAD 标题 {head_hdr} vs §3 表 {head_tbl}")
    if head_hdr and pr_head and _uniq(head_hdr) != _uniq(pr_head):
        bad.append(f"HEAD {head_hdr} vs PR head {pr_head}")

    # ahead
    a_hdr = re.findall(r"ahead \*\*(\d+)\*\*（报告时点", txt)
    a_tbl = re.findall(r"\| ahead / behind \| \*\*(\d+) / (\d+)\*\*", txt)
    a_chain = re.findall(r"报告时点 ahead (\d+) / behind (\d+)", txt)
    for name, v in (("ahead 标题", a_hdr), ("ahead §3表", [x[0] for x in a_tbl]),
                    ("ahead §2.1链条", [x[0] for x in a_chain])):
        if len(_uniq(v)) > 1:
            bad.append(f"{name} 不一致: {_uniq(v)}")
    if a_hdr and [x[0] for x in a_tbl] and _uniq(a_hdr) != _uniq([x[0] for x in a_tbl]):
        bad.append(f"ahead 标题 {a_hdr} vs §3 表 {[x[0] for x in a_tbl]}")
    if a_hdr and [x[0] for x in a_chain] and _uniq(a_hdr) != _uniq([x[0] for x in a_chain]):
        bad.append(f"ahead 标题 {a_hdr} vs 链条 {[x[0] for x in a_chain]}")

    # pytest（§3 表行）
    pt = re.findall(r"\| pytest \| (\d+) passed / (\d+) skipped \|", txt)
    if len(_uniq([x[0] for x in pt])) > 1:
        bad.append(f"pytest 不一致: {pt}")

    # wiki 源 md
    w1 = re.findall(r"\| wiki \| \*\*(\d+)\*\* 源 md", txt)
    w2 = re.findall(r"磁盘 md (\d+)", txt)
    if len(_uniq(w1)) > 1 or len(_uniq(w2)) > 1:
        bad.append(f"wiki 不一致: 表={w1} 磁盘={w2}")
    if w1 and w2 and _uniq(w1) != _uniq(w2):
        bad.append(f"wiki 表 {w1} vs 磁盘 {w2}")

    # 搜索预算
    b = re.findall(r"本季已用 \*\*(\d+)\*\*", txt)
    if len(_uniq(b)) > 1:
        bad.append(f"搜索预算 不一致: {_uniq(b)}")

    return bad


def live() -> dict:
    out = {}
    try:
        out["head"] = subprocess.run(["git", "-C", str(HERE.parent), "rev-parse", "--short=8", "HEAD"],
                                     capture_output=True, text=True).stdout.strip()
        out["ahead_behind"] = subprocess.run(
            ["git", "-C", str(HERE.parent), "rev-list", "--left-right", "--count", "origin/main...HEAD"],
            capture_output=True, text=True).stdout.strip().split()
    except Exception as e:  # noqa: BLE001
        out["err"] = str(e)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--file")
    a = ap.parse_args()
    path = (HERE / a.file) if a.file else _latest()
    bad = check(path)
    print(f"file={path.name} 一致性={'OK' if not bad else 'FAIL'}")
    for b in bad:
        print("  ✗", b)
    lv = live()
    print(f"live: HEAD={lv.get('head')} ahead/behind={lv.get('ahead_behind')}")
    return 0 if not bad else 2


if __name__ == "__main__":
    raise SystemExit(main())
