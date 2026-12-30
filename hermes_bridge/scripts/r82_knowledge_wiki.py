#!/usr/bin/env python3
"""R82d —— 自建 wiki 五类条目（goal §5.5）。

五类：教训 / 失败案例 / 有效因子与数据源 / 数据源特性 / 决策记录。
每类一个 md，**每条**带 front-matter（date / round / source / evidence / conclusion /
scope / expiry），evidence 必须指向真实产物路径（可追溯）。

写权限：本脚本 = 主代理合并（含审计记录：每条来源 round + evidence）。
时间不可逆：条目写入即冻结，之后不得回溯改结论；失效用 expiry 标注。

用法：../backend/.venv/bin/python scripts/r82_knowledge_wiki.py
产物：hermes_bridge/KNOWLEDGE/{lessons,failures,factor-sources,source-traits,decisions}.md
"""
from __future__ import annotations

from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
OUT_DIR = HERE / "KNOWLEDGE"

ENTRIES = {
    "lessons": [
        dict(date="2026-12-30", round="R79", source="PREREG_R79_DUALMODE.md",
             evidence="out/r79_dualmode.json",
             conclusion="状态/闸门用当日信息算出就必须滞后 1 日再乘当日收益；未滞后 D3 36.69% → 滞后 23.54%。",
             scope="所有 harness 模拟（r29/r78/r79/r81）", expiry="永久"),
        dict(date="2026-12-30", round="R81", source="REPORT_R81_VALUE_COMBO.md",
             evidence="out/r81_value_combo.json",
             conclusion="blend 必须在同一宇宙内：ICW 只覆盖 ~43 只/日(3.94%)，与 800 只价值 rank 直接混合会把候选挤出去（全变 −1.6%）。",
             scope="任何多分数合成", expiry="永久"),
        dict(date="2026-12-30", round="R80", source="REPORT_R80_VALUE_FACTORS.md",
             evidence="out/factor_eval_v1.parquet",
             conclusion="追加列后 date 列被 cast 成 String → r28_factor_oos_stats 报 'str' object has no attribute 'year'；追加脚本必须还原 Date。",
             scope="scripts/r80_append_value_columns.py 类", expiry="永久"),
        dict(date="2026-12-30", round="R82", source="REPORT_R82_FACTORY.md",
             evidence="out/r82_daily.json",
             conclusion="整手可买性要用 raw_close（实际价），不能用 close（复权价）；字段字典：打分用 close、盘口/涨跌停用 raw_close。",
             scope="执行层约束", expiry="永久"),
        dict(date="2026-12-30", round="R77", source="REPORT_R77_BASELINE_GAP_AUDIT.md",
             evidence="out/r77_acceptance.json",
             conclusion="新增 md 必须挂进 scripts/wiki_build.py 的源清单，否则 2 条 wiki 测试红；面板重发要用 --reset；acceptance json 要 cp 到 r76_acceptance.json。",
             scope="hermes_bridge 流程", expiry="永久"),
        dict(date="2026-12-30", round="R78", source="REPORT_R78_STRUCTURAL.md",
             evidence="out/r78_structural.json",
             conclusion="单 offset 数字不可信；所有结论用 5 offset 均值 + BH-FDR 校正。",
             scope="所有策略评估", expiry="永久"),
        dict(date="2026-12-30", round="R83", source="REPORT_R77_BASELINE_GAP_AUDIT.md",
             evidence="out/r83_acceptance.json",
             conclusion="判据里的硬编码计数会过期：因子数 762→766、字段字典表数 19→24 都曾让判据误报 FAIL；计数必须绑定 registry 单一真相源，不得硬编码。",
             scope="r32_acceptance_check 全部计数类判据", expiry="永久"),
    ],
    "failures": [
        dict(date="2026-12-30", round="R78", source="REPORT_R78_STRUCTURAL.md",
             evidence="out/r78_structural.json",
             conclusion="结构性 4 条全负：最小方差 0.44 / 随机化 0.78 / 排名跳变 0.86 / 日历暴露 0.65（C00 1.33）。",
             scope="2019-2026 harness", expiry="永久（勿重试）"),
        dict(date="2026-12-30", round="R79", source="REPORT_R79_DUALMODE.md",
             evidence="out/r79_dualmode.json",
             conclusion="双模式框架 D3 OOS 23.54% 但 MDD −23.25%（破 −6.02% 硬约束）→ 否决。",
             scope="双模式（趋势/修复）", expiry="永久"),
        dict(date="2026-12-30", round="R81", source="REPORT_R81_VALUE_COMBO.md",
             evidence="out/r81_value_combo.json",
             conclusion="纯价值（全宇宙）−1.53%、候选池内纯价值 0.67、V2b 0.94、V2c 0.79、V3 否决闸 0.49 → 全部负。",
             scope="价值因子作为主信号", expiry="永久"),
        dict(date="2026-12-30", round="R82", source="REPORT_R82_FACTORY.md",
             evidence="out/r82_weekly.json",
             conclusion="工厂首轮接受 0：20 条观察池候选与 C00 相关 0.933/0.925（>0.7）且 walk-forward 仅 3/6 年为正。",
             scope="R82 搜索空间", expiry="本轮"),
    ],
    "factor-sources": [
        dict(date="2026-12-30", round="R80", source="REPORT_R80_VALUE_FACTORS.md",
             evidence="out/factor_eval_v1.parquet",
             conclusion="价值/红利 4 因子三窗口 IC 全正：uf_val_dy holdout IC 0.152/IR 0.508；uf_val_ep 0.131/0.488；uf_val_bp 0.099/0.357；uf_val_sp 0.055/0.254。",
             scope="2019-2026，逐日横截面 spearman IC", expiry="数据源仍可用期间"),
        dict(date="2026-12-30", round="R81", source="REPORT_R81_VALUE_COMBO.md",
             evidence="out/r81_value_combo.json",
             conclusion="V2a（0.8 ICW + 0.2 价值，候选池内）OOS Calmar 1.42 vs C00 1.33、MDD −5.65% vs −6.02%，t=−0.02 不显著。",
             scope="harness 1927×1337", expiry="下一轮复核前"),
        dict(date="2026-12-30", round="R82", source="REPORT_R82_FACTORY.md",
             evidence="out/r82_watch_pool.json",
             conclusion="观察池 20 条候选（blend70_h30_m20_equal_s1.0 等）IS Calmar 0.13 / 部分 OOS 4.72。",
             scope="R82 日循环", expiry="下月循环重打分"),
    ],
    "source-traits": [
        dict(date="2026-12-30", round="R80", source="DATA_FIELD_DICTIONARY.md",
             evidence="data/factor_values/2025.parquet",
             conclusion="factor_values: close=复权价、raw_close=未复权实际价、amount=元、volume=股；close 用于收益/打分，raw_close 用于盘口/整手。",
             scope="L4 面板", expiry="永久"),
        dict(date="2026-12-30", round="R80", source="REPORT_R80_VALUE_FACTORS.md",
             evidence="data/research/r35_daily_basic/year=2019.parquet",
             conclusion="Tushare daily_basic（pe_ttm/pb/ps_ttm/dv_ratio/circ_mv）仅 2019 起 → 新列 2010-2018 为 null；凭据走 app.secrets_store。",
             scope="估值/红利/市值因子", expiry="数据源仍可用期间"),
        dict(date="2026-12-30", round="R81", source="REPORT_R81_VALUE_COMBO.md",
             evidence="out/_score_icw_w20.npy",
             conclusion="_score_icw_w20.npy 覆盖率 3.94%（每日中位 43 只）→ 候选池极稀疏，混合必须先限制到候选池。",
             scope="harness 打分矩阵", expiry="永久"),
        dict(date="2026-12-30", round="R77", source="REPORT_R77_BASELINE_GAP_AUDIT.md",
             evidence="data/research/st_history.parquet",
             conclusion="ST 时间轴来自 Tushare namechange（8202 行/5092 标的）；data/instruments 只有单一 as_of 快照，不能当 PIT。",
             scope="ST 排除", expiry="永久"),
    ],
    "decisions": [
        dict(date="2026-12-30", round="R77d", source="PREREG_R77D_SINGLE_BASELINE.md",
             evidence="out/r52_search_log.json",
             conclusion="全局多重比较统一为单一基线 vs_base（覆盖 120/120），旧混用口径保留在 historical_mixed_record。",
             scope="全局 BH-FDR", expiry="永久"),
        dict(date="2026-12-30", round="R77h", source="PREREG_R80_VALUE_FACTORS.md",
             evidence="out/r77h_st_mask.json",
             conclusion="适配层排除 ST（PIT 名称时间轴），基线 top50 命中 ST 0 次 → 引擎 ST 5% 缺口 E13 不可达。",
             scope="策略执行路径", expiry="永久"),
        dict(date="2026-12-30", round="R82", source="PREREG_R82_FACTORY.md",
             evidence="out/r82_daily.json",
             conclusion="工厂：每日 100 候选（预注册 144 网格按日期种子抽）→ 硬过滤 → 前 20 观察池；周循环 BH-FDR + walk-forward ≥4/6 年 + 相关 <0.7，接受硬上限 ≤2/周。",
             scope="自动策略工厂", expiry="季度预算 2500 用尽前"),
        dict(date="2026-12-30", round="R78", source="PREREG_R78_STRUCTURAL.md",
             evidence="out/r78_structural.json",
             conclusion="结构性假设一律预注册后跑；4 条全负后记路径级失败，不重试同一路径。",
             scope="研究纪律", expiry="永久"),
    ],
}

HEADER = ("<!-- 自建 wiki 五类条目（goal §5.5）· 生成脚本 scripts/r82_knowledge_wiki.py · "
          "时间不可逆：条目写入即冻结 -->\n\n")


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for name, entries in ENTRIES.items():
        lines = [HEADER, f"# {name}\n\n"]
        for e in entries:
            lines.append("---\n")
            for k in ("date", "round", "source", "evidence", "conclusion", "scope", "expiry"):
                lines.append(f"{k}: {e[k]}\n")
            lines.append("---\n\n")
        (OUT_DIR / f"{name}.md").write_text("".join(lines), encoding="utf-8")
        print(f"wrote {name}.md ({len(entries)} entries)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
