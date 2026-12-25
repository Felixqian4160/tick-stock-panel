"""把 smoke_all_endpoints.py 的 result.json 渲染成 Markdown 报告。

用法: backend/.venv/bin/python scripts/render_smoke_report.py [result.json]
"""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    if src is None:
        cands = sorted((ROOT / "data" / "research").glob("smoke_routes_*/result.json"))
        if not cands:
            print("找不到 result.json")
            return 1
        src = cands[-1]

    d = json.loads(src.read_text())
    rows = d["results"]

    tiers = Counter(r["tier"] for r in rows)
    by_prefix = defaultdict(lambda: Counter())
    for r in rows:
        parts = r["path"].split("/")
        prefix = "/".join(parts[:3]) if len(parts) > 2 else r["path"]
        by_prefix[prefix]["total"] += 1
        if r["ok"] and r["tier"] != "SKIP":
            by_prefix[prefix]["ok"] += 1
        elif r["tier"] == "SKIP":
            by_prefix[prefix]["skip"] += 1
        else:
            by_prefix[prefix]["fail"] += 1

    failed = [r for r in rows if not r["ok"] and r["tier"] != "SKIP"]
    skips = [r for r in rows if r["tier"] == "SKIP"]
    skip_reasons = Counter(r["detail"].split(":")[0][:40] for r in skips)

    L = []
    L.append(f"# TSP 全路由冒烟报告\n")
    L.append(f"- 源: `{src}`")
    L.append(f"- 路由总数: **{d['total']}**")
    L.append(f"- 通过: **{d['passed']}** / 跳过: {d['skipped']} / 失败: **{d['failed']}**\n")
    L.append("## 分层统计\n")
    L.append("| 层 | 数量 | 含义 |")
    L.append("|---|---|---|")
    meaning = {
        "EXEC": "真实调用并校验返回",
        "SCHEMA": "只发空 body, 校验闸门生效即算通过",
        "DESTRUCTIVE(假ID)": "用不存在的 ID 调用, 期望 4xx(证明接线且不改数据)",
        "SKIP": "按安全闸门跳过(长任务/写配置/变更型写)",
    }
    for t, n in tiers.most_common():
        L.append(f"| {t} | {n} | {meaning.get(t, '')} |")
    L.append("")

    if failed:
        L.append("## 失败项\n")
        L.append("| 方法 | 路径 | 状态 | 详情 |")
        L.append("|---|---|---|---|")
        for r in failed:
            L.append(f"| {r['method']} | `{r['path']}` | {r['status']} | {r['detail'][:80]} |")
        L.append("")
    else:
        L.append("## 失败项\n\n无。\n")

    L.append("## 按模块\n")
    L.append("| 前缀 | 总数 | 通过 | 跳过 | 失败 |")
    L.append("|---|---|---|---|---|")
    for p, c in sorted(by_prefix.items(), key=lambda x: -x[1]["total"]):
        L.append(f"| `{p}` | {c['total']} | {c['ok']} | {c['skip']} | {c['fail']} |")
    L.append("")

    L.append("## 跳过原因分布\n")
    L.append("| 原因 | 数量 |")
    L.append("|---|---|")
    for k, n in skip_reasons.most_common():
        L.append(f"| {k} | {n} |")
    L.append("")

    out = src.parent / "REPORT.md"
    out.write_text("\n".join(L))
    print(f"写入 {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
