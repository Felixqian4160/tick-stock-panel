#!/usr/bin/env python3
"""R19 回测层 #1：相位错位影响面审计。

事实基础（R18 is_oos_change 已证）：
  - 旧轴(1927 日)：首日 2019-01-02 → simulate_weighted 的 offset o 以该轴 index 为基准；
  - 全轴(4119 日)：首日 2010-01-04 → 2019-01-02 在 index k=2187 → k mod 20 = 7
    → 同样的 offset 0..4 在全轴上等于「日历上平移 7 天」的另一组相位。

本脚本把「哪些产出走了全轴(受影响)」与「哪些走了旧 1927 轴(不受影响)」列出来。
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parents[1]
OUT = HERE / "out" / "r19_phase_audit.json"


def main() -> None:
    dates_old = np.load(HERE / "out" / "_cache_dates.npy")
    meta = json.loads((HERE / "out" / "_d_score_icw_w20_ext.meta.json").read_text(encoding="utf-8"))
    dates_full = meta["dates"]
    k = dates_full.index("2019-01-02") if "2019-01-02" in dates_full else None
    # 用字符串比较找
    if k is None:
        k = next(i for i, d in enumerate(dates_full) if str(d)[:10] == "2019-01-02")

    scripts = sorted((HERE / "scripts").glob("*.py"))
    uses_full, uses_old, other = [], [], []
    for s in scripts:
        t = s.read_text(encoding="utf-8", errors="ignore")
        full = ("_d_score_icw_w20_ext" in t) or ("r17_d_backtest" in t) or ("4119" in t) or ("load_axes" in t and "r17_d_backtest" in t)
        old = "_cache_dates" in t
        rec = s.name
        if full and old:
            other.append({"script": rec, "note": "两者都出现（多为 r14/r15 import audit_r7 的同时复用了 _cache_dates）"})
        elif full:
            uses_full.append(rec)
        elif old:
            uses_old.append(rec)
        else:
            other.append({"script": rec, "note": "未使用缓存轴（按年/其它）"})

    out = {
        "round": "R19",
        "item": "三.1 相位错位影响面审计",
        "mechanism": {
            "offset_semantics": "simulate_weighted: if (t - offset) % hold != 0: continue —— offset 以【轴 index】为基准，不是日历日期",
            "old_axis": {"n": int(dates_old.size), "first": str(dates_old[0])[:10], "last": str(dates_old[-1])[:10]},
            "full_axis": {"n": len(dates_full), "first": str(dates_full[0])[:10], "last": str(dates_full[-1])[:10]},
            "k_index_of_2019_01_02": int(k),
            "k_mod_20": int(k % 20),
            "meaning": "全轴的 offset 0..4 对应日历相位 = （旧轴 offset 0..4 的日历相位 + 7）mod 20",
        },
        "affected": [
            {"artifact": "out/r17_d_backtest.json", "why": "用 load_axes() 全轴 → 同运行 IS 7.02%/−13.98%、OOS 14.07%/−6.76%；D 段 2010-2018 也来自全轴", "scope": "IS/OOS 与定稿不同相位；D 段自身内部一致但不可与 1927 轴结果拼"},
            {"artifact": "out/r18_d_rootcause.json", "why": "复用 r17_d_backtest 的全轴 score", "scope": "同上（D 段逐年指标）"},
            {"artifact": "out/r18_is_oos_change.json", "why": "C/D/E 三个变体是全轴（D 是「相位对齐」修正那一档）", "scope": "A/B 为旧轴；C/D/E 为全轴"},
            {"artifact": "out/r18_is_opt_recheck.json", "why": "9 个 (K,L) 的 score 都建在全轴 4119", "scope": "「IS 最优=基线?」的 IS 数值全部是全轴相位"},
            {"artifact": "out/r17_principles.json", "why": "引用了 D 扩展影响的指标（覆盖度 4119 不是回测）", "scope": "仅数据覆盖，不含相位"},
        ],
        "not_affected": {
            "axis": "旧 1927 轴（2019-01-02 起）",
            "artifacts": ["out/r13_expanded_audit.json", "out/r13_expanded_backtest.json", "out/r13_expanded_tests.json",
                          "out/r14_expanded_backtest.json", "out/r14_threeway_decomp.json", "out/r14_counterexample.json",
                          "out/r15_tv_augment.json", "out/r16_strategy_rerun.json", "out/r17_expanded_rerun.json",
                          "out/r17_corr_merge.json", "out/r17_cache_check.json", "out/r17_f4_is_numbers.json"],
            "why": "r13/r14/r15/r16/r17 的扩大回测与 TSP 口径均以 _cache_dates(1927) 为轴 → 5 offset 与定稿同一相位集合",
        },
        "scripts_full_axis": uses_full,
        "scripts_old_axis": uses_old,
        "scripts_other": other,
        "conclusion": "受影响的只有 R17-D 与 R18 的 4 份产物（全轴 4119）；R5–R16 的 15.54%/2.285 定稿口径与 R13/R14/R15/R16 的扩大回测均未受影响。"
                      "修复方向：D 段与 2019-2026 比较时用同一日历相位（如将全轴 score 的 offset 按 k mod 20 平移，r18_is_oos_change 的 D 档已做）。",
    }
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("k=", k, "k%20=", k % 20, "old n=", dates_old.size, "full n=", len(dates_full))
    print("full scripts:", uses_full[:20])
    print("written", OUT)


if __name__ == "__main__":
    main()
