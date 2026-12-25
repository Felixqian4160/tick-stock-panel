#!/usr/bin/env python3
"""编译验证: 1184 个窗口变体定义能否全部通过 DSL / py_expr 编译器。

规则生成的变体可能出现窗口缩放后越界(WINDOW_MAX)、min_samples > window 等问题,
必须先验编译再物化, 否则面板会静默缺列。
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

PROJ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJ / "backend"))

VAR_DIR = PROJ / "data" / "research" / "window_panels_20261215" / "definitions"


def main() -> int:
    from app.factors.dsl import WINDOW_MAX, compile_formula
    from app.factors.py_expr import compile_python_expression
    from app.factors.registry import all_factors, register_factor
    from app.factors.store import load_all, to_spec

    # 先注册全部基础因子: 变体公式会引用 uf_mid_* 等中间因子, registry 为空会报 E001
    defs = load_all(PROJ / "data")
    for _ in range(15):
        reg = {f.id for f in all_factors()}
        pending = [d for d in defs if d["id"] not in reg]
        if not pending:
            break
        added = 0
        for d in pending:
            try:
                register_factor(to_spec(d))
                added += 1
            except Exception:  # noqa: BLE001
                pass
        if added == 0:
            break
    print(f"基础因子注册: {len({f.id for f in all_factors()})}")

    print(f"WINDOW_MAX = {WINDOW_MAX}")
    files = sorted(VAR_DIR.glob("*.json"))
    print(f"变体定义: {len(files)}")

    ok = fail = 0
    errs: Counter[str] = Counter()
    samples: dict[str, list[str]] = {}
    for p in files:
        d = json.loads(p.read_text(encoding="utf-8"))
        formula = d.get("formula") or ""
        lang = (d.get("lang") or "").lower()
        compiled = compile_python_expression(formula) if lang == "python" else compile_formula(formula)
        if compiled.ok:
            ok += 1
            continue
        fail += 1
        msg = compiled.errors[0].message if compiled.errors else "未知"
        key = msg[:60]
        errs[key] += 1
        samples.setdefault(key, []).append(d.get("id", p.stem))

    print(f"\n编译通过: {ok} / 失败: {fail}")
    for msg, n in errs.most_common():
        print(f"  [{n}] {msg}")
        print(f"       样例: {samples[msg][:3]}")
    return 0 if fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
