#!/usr/bin/env python3
# ruff: noqa: N802
"""R19 结论账本 → out/r19_conclusion_ledger.json（覆盖 R7–R18 关键结论）。"""
from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
OUT = HERE / "out"


def E(cid, concl, src, evidence, status, retro, note=""):
    return {"id": cid, "conclusion": concl, "source": src, "evidence": evidence,
            "status": status, "needs_retro_label": retro, "note": note}


LEDGER = [
    E("R5-A", "R5 冠军 OOS +15.54% / −6.80% / Sharpe 1.405 / Calmar 2.285 达标 A 档",
      "RESULT.md / out/result_r5.json", ["out/r18_is_oos_change.json", "out/r19_pool_813_definition.json"],
      "部分成立", True, "数字可复现（A 组口径），但 panel 来自静态 813（非 PIT）→ 已削弱；PIT 口径下 IS 1.28%/OOS 12.27%"),
    E("R7-TSP", "TSP 定稿 trunc 18.73% / −11.35% / Sharpe 1.20 / Calmar 1.65 / 663 笔 / 暴露 0.5013",
      "RESULT.md R17/R18 冻结口径", ["out/r18_d_rootcause.json"],
      "部分成立", True, "TSP 冻结未重跑；score 来自静态 813 panel 派生 → 受 P0 宇宙问题影响"),
    E("R7-SYM", "TSP 回测必须显式传 symbols=1337（否则闸门用全市场）", "scripts/r10_sym_rerun.py",
      ["scripts/r10_sym_rerun.py"], "成立", False, ""),
    E("R8-VOL", "仓位缩放是纯风险标量，Calmar 恒 2.18~2.29（缩放不改收益/回撤比）", "R8 结论",
      ["out/r19_audit_report.json"], "成立", False, ""),
    E("R8-CAP", "资金下界 300 万；容量按 25 分位 ADTV 5% 约 5.11 亿", "R8 结论",
      ["out/r19_audit_report.json"], "成立", False, ""),
    E("R9-RET", "收益×10（≥187%）不成立（B2 上界 45.59%）", "out/r17_principles.json",
      ["out/r18_principles.json"], "成立", False, "R18 重估维持不成立"),
    E("R9-SPEED", "速度×10 不成立（1.76× / 1.12s）", "out/r17_principles.json",
      ["out/r18_principles.json"], "成立", False, ""),
    E("R11-I19", "I19：build_score 打分不得用 fwd 选候选宇宙（已修）", "R11 审查",
      ["out/r19_audit_report.json"], "成立", False, ""),
    E("R13-GRID", "R13 225 子网格 IS 最优 = 定稿基线（旧 IS 口径 0.937）", "out/r13_expanded_audit.json",
      ["out/r14_expanded_backtest.json", "out/r18_is_opt_recheck.json"], "不成立", True,
      "R14 的 1350 网格 IS 最优 = K35 L60 M30 0.15 vt0.2 (1.053) ≠ 基线；R18 全轴 584/1350 → 两个口径都不是基线"),
    E("R13-INV", "隐式不变量 I20–I34 形式化 + 反例探针 0 条", "out/r13_invariants.md",
      ["out/r13_invariants.md"], "成立", False, ""),
    E("R14-EXP", "R14 扩大回测 11 项（R17 重跑 9/11 逐位一致）", "out/r14_expanded_backtest.json",
      ["out/r17_expanded_rerun.json"], "成立", False, "全部 1927 轴，相位一致"),
    E("R15-TV", "TV 移植 141 资产（3 测过）", "out/r17_tv_numbers.json", ["out/r18_tv_numbers.json"], "成立", False, ""),
    E("R16-DICT", "因子词典 754（uf 433 + base 103 + tv 218）；字段字典 88 表 1046 字段；schema 538 列 ×17 年",
      "RESULT.md R17", ["out/r16_field_dictionary.json"], "成立", False,
      "R19 再减 7 alias → effective 743"),
    E("R16-ALIAS", "R17-4 合并 4 对 |ρ|>=0.99999 → effective 750", "out/r17_corr_merge.json",
      ["out/r19_fixed.json"], "部分成立", True, "R19 再合并 7 对 exp≡tv_c → effective 743（alias 11）"),
    E("R17-D", "D 段 2010-2018：CAGR −2.87% / MDD −52.9% / Sharpe −0.13（策略主 + 市场次，数据排除）",
      "out/r17_d_backtest.json / out/r18_d_rootcause.json", ["out/r19_pool_813_definition.json"],
      "部分成立", True, "「数据排除」被 R19 推翻一半：旧 panel 来自 12-13 单位修正前 factor_values（turnover 100×），非纯池差"),
    E("R17-F1", "F1 越界写入 data/factor_values 已追认（RULING-R18-1）", "ASSUMPTIONS.md",
      ["ASSUMPTIONS.md"], "成立", False, ""),
    E("R17-221", "D 面板对拍「221/248 列逐值一致」", "RESULT.md:866 / REPORT_R17_SUMMARY.md",
      ["scripts/r17_d_panel.py"], "不成立", True,
      "NaN 盲统计：true equal 3 / differ 27 / both-null 218（nanmax 跳过空列）"),
    E("R18-ISOOS", "IS/OOS 变差 = 暖机 −1.21pp + 相位错位 −1.14/−1.35pp + 数据修订 −0.12pp（可加和闭合）",
      "out/r18_is_oos_change.json", ["out/r18_is_oos_change.json"], "成立", False,
      "但见 R19 相位影响面（全轴 4119 口径与其他结果不可比）"),
    E("R18-TVNUM", "TV 数字守恒：210=27+183, 183=27+17+139, 139=129+10, 141=129+12", "out/r18_tv_numbers.json",
      ["out/r19_fixed.json"], "成立", False, "R19 又发现 7 对 exp≡tv_c 已合并"),
    E("R18-P5", "⑤ 数据正确×10：12.85~15.51× 不计入 → 维持部分成立 6.01~7.25×", "out/r18_principles_fix.json",
      ["out/r19_pool_813_definition.json"], "部分成立", True,
      "R19：真实差异是「宇宙 + 数据代际」；理由需改写"),
    E("R18-OPT", "R18 新 IS 下 IS 最优 ≠ 定稿基线；定稿排 584/1350（56.8 分位）", "out/r18_is_opt_recheck.json",
      ["out/r18_is_opt_recheck.json"], "部分成立", True,
      "全轴口径（相位+暖机不同）；旧轴口径 R14 的 1350 最优也不是基线"),
    E("R18-CAL", "R18「旧 panel = 813 池 vs 重建 = 全池」是口径差 → 统一到全池",
      "out/r18_d_rootcause.json", ["out/r19_pool_813_definition.json"], "部分成立", True,
      "更准确的表述：旧 panel=静态813(非PIT) 且数据代际不同（单位 100×）；重建= PIT 宇宙"),
    E("R19-POOL", "R19：universe_813 静态名单非 PIT；universe_pit 203 月度快照×800 为合法 PIT 宇宙",
      "out/r19_pool_813_definition.json", ["out/r19_pool_813_definition.json"], "成立", False, ""),
    E("R19-PHASE", "R19：相位错位只影响全轴族 4 份产出（r17_d_backtest/r18_d_rootcause/r18_is_oos_change CDE/r18_is_opt_recheck）",
      "out/r19_phase_audit.json", ["out/r19_phase_audit.json"], "成立", False, ""),
    E("R19-FIXED", "R19：7 对 exp≡tv_c 合并 → effective 743（alias 11）", "out/r19_fixed.json",
      ["out/r19_fixed.json"], "成立", False, ""),
    E("R19-DATA", "R19：factor_values 停 12-18 vs kline_daily 12-21；adj_factor/raw 停 12-14", "out/r19_data_inventory.json",
      ["out/r19_data_inventory.json"], "成立", False, ""),
]


def main() -> None:
    out = {"round": "R19", "n": len(LEDGER),
           "status_legend": "成立 / 部分成立 / 不成立 / 无法验证 / 已作废",
           "ledger": LEDGER,
           "counts": {s: sum(1 for e in LEDGER if e["status"] == s)
                      for s in ("成立", "部分成立", "不成立", "无法验证", "已作废")},
           "needs_retro_label": sum(1 for e in LEDGER if e["needs_retro_label"])}
    (OUT / "r19_conclusion_ledger.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(out["counts"], out["n"], out["needs_retro_label"])


if __name__ == "__main__":
    main()
