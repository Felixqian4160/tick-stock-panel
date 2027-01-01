#!/usr/bin/env python3
"""按"基准窗口等比缩放"规则生成 20/60/120/250 四套变体定义, 并与旧变体逐字节对拍。

规则(由旧变体反推, 见 scripts/infer_window_rule.py):
  1. 找出公式中所有"窗口参数"位置:
     - DSL:  ts_mean(x, N) / ts_corr(a, b, N) / decay_linear(x, N) 的末位数值参数
     - py:   x.rolling_*(N) 的首位数值参数
  2. 基准窗口 W0 = 所有窗口值中的最大值
  3. 每个窗口 w -> max(1, round(w * W_target / W0))
  4. 其余数字(shift(1) 的 1、系数 0.518 等)不动
"""
from __future__ import annotations

import ast
import json
import re
import sys
from pathlib import Path

PROJ = Path(__file__).resolve().parents[1]
BASE_DIR = PROJ / "data" / "user_data" / "custom_factors"
OLD_VAR_DIR = PROJ / "data" / "research" / "window_variants_20261212" / "definitions"
OUT_DIR = PROJ / "data" / "research" / "window_panels_20261215" / "definitions"
TARGETS = (20, 60, 120, 250)

# DSL 窗口算子: (算子名, 窗口参数在位置参数中的下标)
DSL_WINDOW_OPS = {
    "ts_mean": 1, "ts_std": 1, "ts_sum": 1, "ts_max": 1, "ts_min": 1,
    "ts_rank": 1, "ts_zscore": 1, "ts_quantile": 1, "ts_argmax": 1,
    "decay_linear": 1, "ts_delay": 1, "ts_delta": 1,
    "ts_corr": 2, "ts_cov": 2,
    "ts_sma": 1, "ts_ema": 1, "ts_ema_first": 1, "ts_sma_first": 1,
}
# python 方法式窗口: 首位参数是窗口
PY_WINDOW_METHODS = {
    "rolling_mean", "rolling_std", "rolling_sum", "rolling_max", "rolling_min",
    "rolling_median", "rolling_rank", "rolling_quantile", "rolling_skew",
    "rolling_kurtosis", "rolling_var", "rolling_count", "rolling_mad",
}


def _line_offsets(src: str) -> list[int]:
    """每行首个字符在整串中的绝对偏移。"""
    offs = [0]
    for line in src.splitlines(keepends=True):
        offs.append(offs[-1] + len(line))
    return offs


def _abs_offset(offs: list[int], lineno: int, col: int) -> int:
    return offs[lineno - 1] + col


def find_window_specs(formula: str) -> list[dict]:
    """返回所有窗口调用: [{w_start,w_end,w,ms_start,ms_end,ms}]。

    ms 为 min_samples 关键字参数的位置与值(没有则 None)。
    位置全部由 ast 给出, 多行/嵌套公式也不会算错。
    """
    try:
        tree = ast.parse(formula, mode="exec")
    except SyntaxError:
        return []
    offs = _line_offsets(formula)
    specs: list[dict] = []

    def span(node: ast.AST) -> tuple[int, int, str]:
        start = _abs_offset(offs, node.lineno, node.col_offset)  # type: ignore[attr-defined]
        end = _abs_offset(offs, node.end_lineno, node.end_col_offset)  # type: ignore[attr-defined]
        return start, end, formula[start:end]

    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        fn = node.func
        idx: int | None = None
        if isinstance(fn, ast.Name) and fn.id in DSL_WINDOW_OPS:
            idx = DSL_WINDOW_OPS[fn.id]
        elif isinstance(fn, ast.Attribute) and fn.attr in PY_WINDOW_METHODS:
            idx = 0
        if idx is None or len(node.args) <= idx:
            continue
        arg = node.args[idx]
        if not (isinstance(arg, ast.Constant) and isinstance(arg.value, int)):
            continue
        if getattr(arg, "end_lineno", None) is None:
            continue
        ws, we, wtext = span(arg)
        if wtext.strip() != str(arg.value):
            continue
        spec = {"w_start": ws, "w_end": we, "w": int(arg.value),
                "ms_start": None, "ms_end": None, "ms": None}
        for kw in node.keywords:
            if kw.arg != "min_samples":
                continue
            if not (isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, int)):
                continue
            ms, me, mtext = span(kw.value)
            if mtext.strip() != str(kw.value.value):
                continue
            spec.update(ms_start=ms, ms_end=me, ms=int(kw.value.value))
        specs.append(spec)

    uniq = {(s["w_start"], s["w_end"]): s for s in specs}
    return [uniq[k] for k in sorted(uniq)]


def find_windows(formula: str) -> list[tuple[int, int, int]]:
    """兼容旧接口: [(起点, 终点, 数值)]。"""
    return [(s["w_start"], s["w_end"], s["w"]) for s in find_window_specs(formula)]


def rescale(formula: str, target: int) -> tuple[str, int]:
    """把公式按基准窗口等比缩放到 target。返回 (新公式, 基准窗口)。

    只缩放基准窗口(公式中最大的窗口值)及其 min_samples:
    旧变体证实 rolling_max(3, min_samples=2) 这类次级窗口保持原值。
    """
    specs = find_window_specs(formula)
    if not specs:
        return formula, 0
    base = max(s["w"] for s in specs)
    if base <= 0:
        return formula, 0
    repls: list[tuple[int, int, str]] = []
    for s in specs:
        if s["w"] != base:
            continue
        repls.append((s["w_start"], s["w_end"], str(target)))
        if s["ms"] is not None:
            m = max(1, round(s["ms"] * target / base))
            repls.append((s["ms_start"], s["ms_end"], str(m)))
    out = formula
    for a, b, txt in sorted(repls, key=lambda x: -x[0]):   # 从后往前, 避免位移
        out = out[:a] + txt + out[b:]
    return out, base


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    src = PROJ / "data" / "factor_values" / "2025.parquet"
    import polars as pl

    cols = [c for c in pl.scan_parquet(src).collect_schema().names() if c.startswith("uf_")]
    print(f"主表因子: {len(cols)}")

    # 旧研究已人工标注主窗口的因子 -> 直接复用其变体定义, 保证历史策略可复现
    old_by_base: dict[str, dict[int, dict]] = {}
    for p in sorted(OLD_VAR_DIR.glob("*__w*.json")):
        old = json.loads(p.read_text(encoding="utf-8"))
        m = re.match(r"^(.*)__w(\d+)$", old.get("id", ""))
        if m:
            old_by_base.setdefault(m.group(1), {})[int(m.group(2))] = old
    print(f"旧变体覆盖因子: {len(old_by_base)}")

    made = copied = generated = skipped = 0
    no_window_ids: list[str] = []
    rule_generated: list[str] = []
    for col in cols:
        fid = col if col.startswith("uf_") else f"uf_{col}"
        path = BASE_DIR / f"{fid}.json"
        if not path.exists():
            skipped += 1
            continue
        base = json.loads(path.read_text(encoding="utf-8"))
        formula = base.get("formula") or ""

        reused = old_by_base.get(fid)
        if reused and all(t in reused for t in TARGETS):
            for t in TARGETS:
                var = dict(reused[t])          # 原样沿用旧定义
                (OUT_DIR / f"{fid}__w{t}.json").write_text(
                    json.dumps(var, ensure_ascii=False, indent=2), encoding="utf-8"
                )
                made += 1
                copied += 1
            continue

        if not find_window_specs(formula):
            skipped += 1                       # 无窗口因子: 四套原样复制
            no_window_ids.append(fid)
            continue

        for t in TARGETS:
            new_formula, w0 = rescale(formula, t)
            var = dict(base)
            var["id"] = f"{fid}__w{t}"
            var["label"] = f"{base.get('label') or fid} [w{t}]"
            var["formula"] = new_formula
            var["description"] = f"{base.get('description') or ''} (基准窗口 {w0} -> {t})".strip()
            var["archived"] = False
            (OUT_DIR / f"{fid}__w{t}.json").write_text(
                json.dumps(var, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            made += 1
            generated += 1
        rule_generated.append(fid)

    print(f"生成变体: {made} (沿用旧定义 {copied} / 按规则生成 {generated})")
    print(f"无窗口因子(四套复制): {len(no_window_ids)}  缺定义: {skipped - len(no_window_ids)}")

    # ── 与旧变体逐字节对拍 ──
    old_files = sorted(OLD_VAR_DIR.glob("*__w*.json"))
    same = diff = 0
    diff_examples: list[str] = []
    for p in old_files:
        old = json.loads(p.read_text(encoding="utf-8"))
        vid = old.get("id", "")
        mine = OUT_DIR / f"{vid}.json"
        if not mine.exists():
            continue
        new_formula = json.loads(mine.read_text(encoding="utf-8")).get("formula") or ""
        if new_formula == (old.get("formula") or ""):
            same += 1
        else:
            diff += 1
            if len(diff_examples) < 5:
                diff_examples.append(
                    f"{vid}\n  old: {(old.get('formula') or '')[:150]}\n  new: {new_formula[:150]}"
                )
    print(f"\n对拍旧变体: 一致 {same} / 不一致 {diff}")
    for e in diff_examples:
        print(f"  {e}")

    meta = {
        "no_window_factors": sorted(no_window_ids),
        "rule_generated_factors": sorted(rule_generated),
        "reused_old_definitions": copied,
        "rule_generated_variants": generated,
    }
    (OUT_DIR.parent / "generation_meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"无窗口 {len(no_window_ids)} / 规则生成 {len(rule_generated)} -> {OUT_DIR.parent / 'generation_meta.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
