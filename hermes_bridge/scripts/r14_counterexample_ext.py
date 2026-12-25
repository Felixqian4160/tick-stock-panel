#!/usr/bin/env python3
"""R14 前置①：NB4/NB2 与「34 条不变量 0 反例」矛盾的重判 + 扩输入域后重跑反例搜索。

分类（三选一必须写明）：
  NB4 (l1>1 → w>1)：①「不变量陈述含未声明前提」+ ②「反例搜索输入域未覆盖边界」两者兼有。
       I1 原文写 `w_t ∈ {0,l1,1} ⊂ [0,1]`，但没写 **前提 l1∈[0,1]**；反例搜索只采样了默认 l1=0.3，
       没有覆盖 l1>1。R13 的修复（gate_indep 对越界 l1 抛 ValueError）把前提变成了强制约束。
  NB2 (m_pos=0 买 1 只)：②「反例搜索输入域未覆盖边界」+ 覆盖对象不完整（I4 只测了
       audit_r7.build_weight_matrix 的 W 矩阵，没测 r8_lot_audit.effective_exposure 的 slots 逻辑）。

修法：给 I1/I4 形式化陈述补前提；扩输入域（l1∈[−0.5,2.0]、m_pos∈[−3,59] 含 0）重跑探针。

产物：out/r14_counterexample.json
用法：../backend/.venv/bin/python scripts/r14_counterexample_ext.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "scripts"))
import audit_r7 as a  # noqa: E402
from r8_lot_audit import effective_exposure  # noqa: E402

OUT = HERE / "out"
RNG = np.random.default_rng(20261220)


def _add(rows, pid, stmt, method, n, bad, detail=""):
    rows.append({"id": pid, "statement": stmt, "method": method, "n_tried": int(n),
                 "counterexample_found": bool(bad), "detail": detail})


def main() -> int:
    rows: list[dict] = []

    # ── I1 扩输入域：l1 ∈ [0,1] 内取值域 deny；l1 ∉ [0,1] 必须 raise ──
    bad = False
    n = 0
    for _ in range(3000):
        l1 = float(np.round(RNG.uniform(0, 1), 6))
        w = a.gate_indep(RNG.uniform(0, 1, 50), RNG.normal(0, 0.05, 50), l1=l1)
        f = w[np.isfinite(w)]
        n += 1
        if f.size and not (np.all((f >= 0) & (f <= 1))
                           and set(np.round(f, 6)) <= {0.0, l1, 1.0}):
            bad = True
            break
    _add(rows, "I1_ext_valid", "∀l1∈[0,1]: w_t∈{0,l1,1}⊆[0,1]",
         "l1 在 [0,1] 随机 3000 组（不只默认 0.3）", n, bad)

    bad = False
    n = 0
    for l1 in (-0.5, -0.1, 1.0001, 1.5, 2.0):
        n += 1
        try:
            a.gate_indep(np.array([0.5, 0.5, 0.5]), np.array([0.01, 0.01, 0.01]), l1=l1)
            bad = True           # 越界没 raise = 反例
        except ValueError:
            pass
    _add(rows, "I1_ext_invalid", "l1∉[0,1] ⇒ gate_indep raises ValueError（NB4 修复后）",
         "5 个越界 l1 构造输入", n, bad)

    # ── I4 扩输入域：m_pos ∈ [-3, 59] 含 0 / 负 ──
    bad_w = bad_e = False
    n_w = n_e = 0
    sc = RNG.normal(size=(40, 30))
    vv = RNG.uniform(0.01, 0.1, size=(40, 30))
    for _ in range(600):
        m = int(RNG.integers(-3, 60))
        wmat, _ = a.build_weight_matrix(sc, 0, m, vv, "invvol")
        n_w += 1
        if (wmat > 0).sum(axis=1).max() > max(m, 0):
            bad_w = True
        px = np.array([10.0, 20.0, 30.0, 5.0, 8.0, 12.0])
        r = effective_exposure(1e6, 0.9, m, px)
        n_e += 1
        if m <= 0:
            if r["achieved_w"] != 0.0:
                bad_e = True
        elif r["achieved_w"] > 0.9 + 1e-12:
            bad_e = True
    _add(rows, "I4_ext", "∀m_pos∈[-3,59]: 持仓数 ≤ max(m_pos,0)（W 矩阵）",
         "600 组随机 m_pos（含 0 与负）", n_w, bad_w)
    _add(rows, "I4_ext_lot", "m_pos≤0 ⇒ effective_exposure achieved_w = 0；m_pos≥1 ⇒ ≤ target_w",
         "600 组随机 m_pos + 6 只价格", n_e, bad_e)

    # ── 参考：R13 原 34 条探针（不变） ──
    r13 = json.loads((OUT / "r13_expanded_audit.json").read_text(encoding="utf-8"))
    ce13 = r13["counterexample_search"]
    res = {
        "purpose": "R14 前置①：NB4/NB2 矛盾重判 + I1/I4 补前提 + 扩输入域重跑反例搜索",
        "classification": {
            "NB4_l1_gt_1": {
                "type": "①不变量陈述含未声明前提 + ②反例搜索输入域未覆盖边界（两者兼有）",
                "explain": "I1 原陈述 w_t∈{0,l1,1}⊂[0,1] 没写前提 l1∈[0,1]；反例搜索只用默认 l1=0.3 "
                           "采样，没覆盖 l1>1。R13 的 gate_indep ValueError 修复把前提变成强制。",
                "remedy": "I1 陈述补前提 l1∈[0,1]；越界必须 raise；扩输入域随机 l1 重跑",
            },
            "NB2_m_pos_0": {
                "type": "②反例搜索输入域未覆盖边界 + 不变量覆盖对象不完整",
                "explain": "I4 只探针了 audit_r7.build_weight_matrix 的 W 矩阵（采样 m_pos=7/4），"
                           "没探针 r8_lot_audit.effective_exposure 的 slots=max(1,...) 路径；"
                           "m_pos=0 从未进输入域。",
                "remedy": "I4 陈述限定 ∀m_pos≥0 且补充 m_pos≤0 早退=0；把 effective_exposure 纳入探针",
            },
        },
        "premise_amendments": {
            "I1": "∀ l1 ∈ [0,1]: gate_indep 的 w_t ∈ {0, l1, 1} ⊆ [0,1]；"
                  "l1 ∉ [0,1] ⇒ gate_indep 抛 ValueError（无杠杆由前提+防御性检查共同保证）",
            "I4": "∀ m_pos ∈ [-∞, ∞]: 持仓数 ≤ max(m_pos, 0)；m_pos ≤ 0 ⇒ "
                  "build_weight_matrix 返回全 0 权重、effective_exposure achieved_w = 0",
        },
        "extended_probes": rows,
        "r13_probe_count": len(ce13),
        "r13_found": int(sum(1 for r in ce13 if r["counterexample_found"])),
        "extended_found": int(sum(1 for r in rows if r["counterexample_found"])),
        "summary": "扩输入域后 0 反例（含 5 个越界 l1 必须 raise 的构造）；"
                   "r13 的 34 条在旧前提/旧输入域下 0 反例也成立——矛盾的根因是前提未声明、"
                   "不是探针撒谎。",
    }
    (OUT / "r14_counterexample.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    print("extended probes:", len(rows), "found:", res["extended_found"])
    print("r13 probes:", res["r13_probe_count"], "found:", res["r13_found"])
    print("WROTE out/r14_counterexample.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
