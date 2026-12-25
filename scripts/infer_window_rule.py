#!/usr/bin/env python3
"""从旧窗口变体(248 个)反推真实替换规则。

对每个 uf_xxx__w{W} 变体, 与原始 uf_xxx 定义逐 token 对比,
统计"哪些数字被替换成 W"、"是否有多个窗口同时被替换"。
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

PROJ = Path(__file__).resolve().parents[1]
VAR_DIR = PROJ / "data" / "research" / "window_variants_20261212" / "definitions"
BASE_DIR = PROJ / "data" / "user_data" / "custom_factors"

NUM_RE = re.compile(r"\b(\d{1,4})\b")


def ids_with_w(text: str) -> list[int]:
    return [int(m.group(1)) for m in NUM_RE.finditer(text)]


def main() -> int:
    files = sorted(VAR_DIR.glob("*__w*.json"))
    print(f"变体定义文件: {len(files)}")

    stats: Counter[str] = Counter()
    multi_examples: list[str] = []
    n_compared = 0
    missing_base = 0

    for path in files:
        var = json.loads(path.read_text(encoding="utf-8"))
        vid = var.get("id", "")
        m = re.match(r"^(.*)__w(\d+)$", vid)
        if not m:
            continue
        base_id, win = m.group(1), int(m.group(2))
        base_path = BASE_DIR / f"{base_id}.json"
        if not base_path.exists():
            missing_base += 1
            continue

        base = json.loads(base_path.read_text(encoding="utf-8"))
        f_base = base.get("formula") or ""
        f_var = var.get("formula") or ""
        if not f_base or not f_var:
            continue
        n_compared += 1

        nb, nv = ids_with_w(f_base), ids_with_w(f_var)
        if len(nb) != len(nv):
            stats["len_mismatch"] += 1
            continue

        changed = [(a, b) for a, b in zip(nb, nv) if a != b]
        if not changed:
            stats["no_change"] += 1
        elif len(changed) == 1:
            stats["single_change"] += 1
            old = changed[0][0]
            if old in (20, 60, 120, 250):
                stats[f"from_multiple_{old}"] += 1
        else:
            stats["multi_change"] += 1
            if len(multi_examples) < 8:
                pos = [i for i, (a, b) in enumerate(zip(nb, nv)) if a != b]
                multi_examples.append(
                    f"{vid}: 改了 {len(changed)} 处 {changed[:4]} 位置{pos}"
                )

    print(f"成功对比: {n_compared} / 缺原始定义: {missing_base}")
    print("\n替换模式统计:")
    for k, v in stats.most_common():
        print(f"  {k:22s} {v}")

    if multi_examples:
        print("\n多窗口同时替换的样例:")
        for e in multi_examples:
            print(f"  {e}")

    # 抽样看几个单替换的实际形态
    print("\n单替换样例(前 5 个):")
    shown = 0
    for path in files:
        var = json.loads(path.read_text(encoding="utf-8"))
        vid = var.get("id", "")
        m = re.match(r"^(.*)__w(\d+)$", vid)
        if not m:
            continue
        base_path = BASE_DIR / f"{m.group(1)}.json"
        if not base_path.exists():
            continue
        f_base = (json.loads(base_path.read_text(encoding="utf-8")).get("formula") or "")
        f_var = var.get("formula") or ""
        nb, nv = ids_with_w(f_base), ids_with_w(f_var)
        if len(nb) != len(nv):
            continue
        ch = [(a, b) for a, b in zip(nb, nv) if a != b]
        if len(ch) != 1:
            continue
        print(f"  {vid}: {f_base[:110]}")
        print(f"      -> {f_var[:110]}")
        shown += 1
        if shown >= 5:
            break
    return 0


if __name__ == "__main__":
    sys.exit(main())
