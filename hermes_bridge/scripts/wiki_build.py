#!/usr/bin/env python
# ruff: noqa: N806
"""按 Karpathy LLM Wiki 模式，把 hermes_bridge/ 下平铺的 66 个 md 组织成 wiki。

原则（来自 research-content-pipeline/references/llm-wiki.md）
------------------------------------------------------------
1. 一主题一页；页太长就拆
2. 每个交叉引用都用 [[Topic Name]]
3. 每条结论都指到源文件（frontmatter `source:`）
4. 只更新不替换：**原 md 一律不动**，wiki 只做索引与引用
5. `_index.md` 置顶，列出所有页面 + 一行说明

为什么要这个脚本而不是手写
--------------------------
66 个文件会继续增加（每轮迭代产出新 REPORT/AUDIT）。
手写的 wiki 必然过期；这里把「页面 → 源文件」的映射写成数据，
重跑一次就把新文件挂进去，且能立刻报出「有 md 没被任何页面引用」。

用法:
  backend/.venv/bin/python scripts/wiki_build.py            # 生成
  backend/.venv/bin/python scripts/wiki_build.py --check    # 只检查孤儿文件，不写
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]      # hermes_bridge/
WIKI = HERE / "wiki"

# ── 页面定义：page 名 → (标题, 标签, 源文件列表, 要点列表) ──────────────
PAGES: dict[str, dict] = {
    "architecture": {
        "title": "TSP 架构与集成桥",
        "tags": ["architecture", "tsp", "integration"],
        "sources": ["ARCHITECTURE.md", "README.md", "RUNBOOK_R21.md",
                    "cron_launchers/README.md"],
        "ideas": [
            "hermes_bridge 是 **只读** 集成桥：Hermes 侧做研究，TSP 侧做生产回测与选股，桥不写生产数据。",
            "cron 门控启动器必须部署在 `~/.hermes/profiles/buffett/scripts/`（Hermes 只按该目录解析 script），"
            "但判定逻辑留在项目内 `scripts/r4*/r5*`；权威副本在 `cron_launchers/`，"
            "`tests/test_cron_launchers.py` 做逐字节漂移检测与「启动器不得含判定逻辑」检查。",
            "数据分层 L0 源站原样 → L1 标准化 → L2 富化 → L3 按年分片 + PIT 宇宙 → L4 因子值面板。",
            "字段契约唯一真源是 `backend/app/field_contract.py`：volume=股、amount=元、turnover_rate=百分比、symbol=CODE.EXCH。",
            "自动更新链路：15:35 主管道只跑到 enriched；yearly / factor_values 需另跑 `scripts/split_yearly.py` + `build_factor_values_one.py`，这条缺口是已知风险。",
            "操作手册见 RUNBOOK_R21：策略目标落地的完整命令序列。",
        ],
        "related": ["data-field-dictionary", "factor-recon", "invariants-and-caliber"],
    },
    "data-field-dictionary": {
        "title": "数据字段字典",
        "tags": ["dictionary", "fields", "pit"],
        "sources": ["DATA_FIELD_DICTIONARY.md", "TSP_FIELD_MAPPING.md",
                    "BLOCKED_FIELDS_CONFIRMATION_LIST.md",
                    "DICT_AUDIT_R28.md", "DICT_GAPS_STATUS_R28.md"],
        "ideas": [
            "19 张表 / 806 字段，每字段记录单位、复权口径、PIT 可得性、空值语义、来源、版本、审计状态。",
            "映射状态只有三档且不凭名字猜：verified（源字段名与 dtype/单位对得上）/ derived（由哪些 TSP 字段派生）/ blocked 或 pending（语义不明，需人工确认）。",
            "实测分布：verified 72 / derived 520 / pending 18 / blocked 196；核心字段单位自证通过（kline_daily 的 amount/(volume*close) ≈ 1）。",
            "已修正的单位错误：`change_pct`/`amplitude` 由「%」改为比例；`financials_shares.float_shares` 由「股」改为「万股」。",
            "R28 字典审计列出 16 条缺口（A1–A8 结构性、B1–B13 数据/值错误），状态见 DICT_GAPS_STATUS_R28。",
            "214 条 blocked/pending 的人工确认清单见 BLOCKED_FIELDS_CONFIRMATION_LIST.md："
            "每条附真实 parquet 的 dtype / 空值率 / 样本值 / 数值范围（213/214 取到实证），"
            "按理由归类并写明消除路径 —— **不猜字段语义**。",
            "该清单已确认的既有事实：`quote_ts` 在 factor_values / kline_daily_enriched / yearly "
            "三处 100% 全空（死列）；`financials_shares.float_shares` 量级跨度 6 个数量级，"
            "对应「单位是万股」而非脏数据。",
        ],
        "related": ["architecture", "factor-dictionary", "invariants-and-caliber"],
    },
    "factor-dictionary": {
        "title": "因子字典",
        "tags": ["dictionary", "factors", "registry"],
        "sources": ["FACTOR_DICTIONARY.md"],
        "ideas": [
            "registry 共 **762 条**因子（kind: uf 434 / tv 218 / base 110），其中 in_panel 544 条有实际落盘列。",
            "每条含：公式、输入字段、参数、窗口、频率、复权口径、因果标记、OOS 表现、审计状态、冗余别名。",
            "审计三档：值级审计 329 / 静态审计 225 / 未审计 208 —— 未审计不等于无效，只等于还没做值级对拍。",
            "因子库整体不缩小是硬约束：任何新增只能追加，不能删既有定义。",
        ],
        "related": ["factor-recon", "data-field-dictionary", "experiments"],
    },
    "factor-recon": {
        "title": "因子重构与输出 schema",
        "tags": ["factor-recon", "schema", "ic"],
        "sources": ["FACTOR_RECON_LIST.md", "OUTPUT_SCHEMA_V1.json",
                    "OUTPUT_SCHEMA_V1.0.json", "RECON_FREEZE.json"],
        "ideas": [
            "《因子重构清单》冻结 762 条，逐条给出：原公式、输入字段、参数、窗口、频率、股票池、缺失处理、去极值/标准化/中性化、输出字段、验收口径。",
            "口径统一声明：不做去极值、不做标准化、**不做行业中性**（instruments 无行业字段，这是数据缺失，不是已验证无效）。",
            "《输出 schema》`tsp.factor_eval.v1` 冻结：覆盖度 / IC / Rank IC / 5 分组年化 / 组间单调性 / 换手代理 / 最高相关因子 / 样本外表现 / 计算日志。",
            "IC 定义先定义再计算：fwd = close[t+20]/close[t]−1；IC = 两侧横截面 rank 后的 Pearson（等价 Spearman）；每日最少 30 只股票。",
            "冻结指纹写在 RECON_FREEZE.json（sha256 + 计数）；清单外新增需变更单。",
            "评估数据已按冻结口径跑全量：**762 条字典因子 × 3 窗口 = 2286 行**，"
            "`out/factor_eval_v1.parquet`，139 s / 峰值 RSS 5.3 GB。"
            "其中 543 个面板因子三窗口全部可算，654 条未入面板、`quote_ts` 是时间戳不可当因子。",
            "输出口径的版本纪律：改口径必须升 version 并存双份 —— v1.0 里「按实际日收益计价」"
            "这句从未实现，1.1 改成实际的「平均 20 日收益 → (1+m)^(252/20)−1，重叠窗口用 NW(lag=20)」，"
            "原文留在 OUTPUT_SCHEMA_V1.0.json。",
        ],
        "related": ["factor-dictionary", "data-field-dictionary", "pitfalls"],
    },
    "strategy": {
        "title": "策略与当前结论",
        "tags": ["strategy", "result", "oos"],
        "sources": ["STRATEGY.md", "RESULT.md", "APPLICABILITY.md",
                    "REPORT_FINAL_SUMMARY.md", "SIGNAL_BACKTEST_REPORT.md"],
        "ideas": [
            "构造：ICW 复合分（trailing 平均 |IC| 加权，K=25 / L=120 / lag=21）+ 最小市值 150 只宇宙 + 排名进出 + 三档暴露闸门。",
            "扩到 2010-2026（4122 日 × 1862 标的）后**没有 alpha**：434 原始定义因子 CAGR −3.08% / MDD −71.71%；210 同源窗口变体 −2.94% / −69.49%。",
            "同一分数嵌入扩展轴（2019-2026 子区间）仍有 +2.82% / MDD −14.05%，说明**轴扩展本身不破坏策略，差异来自因子池**。",
            "基准对照：全池等权 3.59% / −61.36%；纯小市值 150 只 2.83% / −64.69%。策略跑输同尺寸随机篮子 = 选股环节没有 alpha。",
            "适用性边界写在 APPLICABILITY.md：滚动 3 年窗口 15 个里只有 2–3 个正收益。",
        ],
        "related": ["experiments", "audits", "pitfalls", "invariants-and-caliber"],
    },
    "invariants-and-caliber": {
        "title": "不变量、口径与预注册",
        "tags": ["invariants", "caliber", "preregistration"],
        "sources": ["R22_INVARIANTS_AND_BASELINES.md", "ASSUMPTIONS.md",
                    "DECISIONS.md", "R22_OOS_PREREGISTRATION.md",
                    "PIT_CAUSALITY_AUDIT.md", "PREREG_EXTERNAL_DATA_R34.md",
                    "PREREG_VALUATION_R35.md", "PREREG_EXPRESS_R36.md",
                    "PREREG_FORECAST_R37.md", "PREREG_BEHAVIORAL_R38.md",
                    "PREREG_ANALYST_R39.md", "PREREG_NEUTRAL_R40.md",
                    "PREREG_FULLU_R41.md", "PREREG_SW_R42.md",
                    "PREREG_EVENT_R43.md", "PREREG_NOTICE_R44.md", "PREREG_INDCAP_R45.md", "PREREG_BOUND_R46.md",
                    "PREREG_R77D_SINGLE_BASELINE.md", "PREREG_R78_STRUCTURAL.md", "PREREG_R79_DUALMODE.md"],
        "ideas": [
            "单位契约 / 不变量 / 基线口径集中记录：任何指标改动必须先过这张表。",
            "样本外预注册（R22）写明判定窗口、成本模型、通过阈值；事后不得改判据。",
            "前提与冲突裁定写在 ASSUMPTIONS.md，自动决策记录写在 DECISIONS.md。",
            "**单 offset 数字不可信**：必须 5 offset 取均值；单相位与均值差 3–5pp 是常态。",
            "PIT 因果审计（PIT_CAUSALITY_AUDIT.md）：762 条因子的 `causal: True` 只是标签。"
            "实证做法是扰动 **T 之后的上游原始输入** 再用生产管线重算，比对 T 之前的值。"
            "**必须有对照组**：暖机年数不等于 `_warmup_years()`（=3）时，EMA/RSI 长记忆指标"
            "初值不同会大面积误报（实测 54/109）。对照组 0 差异 + 扰动组 0 差异才算通过。",
        ],
        "related": ["architecture", "pitfalls", "strategy"],
    },
    "experiments": {
        "title": "各轮实验台账",
        "tags": ["experiments", "iterations", "reports"],
        "sources": ["ITERATIONS.md", "ITERATIONS_R22.md",
                    "REPORT.md", "REPORT_R7.md", "REPORT_R8.md", "REPORT_R10.md",
                    "REPORT_R12.md", "R12_ALL.md", "REPORT_R13.md", "REPORT_R14.md",
                    "REPORT_R15.md", "REPORT_R16.md", "REPORT_R16_SUMMARY.md",
                    "REPORT_R17_SUMMARY.md", "REPORT_R19_SUMMARY.md",
                    "REPORT_R20_SUMMARY.md", "REPORT_R29_CANDIDATES.md",
                    "REPORT_R30_EXPAND.md", "REPORT_R32_VERIFICATION.md",
                    "REPORT_R31_R32_SUMMARY.md", "ACCEPTANCE_PACKAGE_R33.md",
                    "ACCEPTANCE_PACKAGE_R35.md", "ACCEPTANCE_PACKAGE_R36.md",
                    "ACCEPTANCE_PACKAGE_R37.md",
                    "ACCEPTANCE_PACKAGE_R38.md",
                    "ACCEPTANCE_PACKAGE_R39.md",
                    "ACCEPTANCE_PACKAGE_R40.md",
                    "ACCEPTANCE_PACKAGE_R41.md",
                    "ACCEPTANCE_PACKAGE_R42.md",
                    "ACCEPTANCE_PACKAGE_R43.md",
                    "ACCEPTANCE_PACKAGE_R44.md",
                    "ACCEPTANCE_PACKAGE_R45.md",
                    "ACCEPTANCE_PACKAGE_R46.md",
                    "ACCEPTANCE_PACKAGE_R47.md",
                    "ACCEPTANCE_PACKAGE_R48.md",
                    "ACCEPTANCE_PACKAGE_R49.md",
                    "ACCEPTANCE_PACKAGE_R50.md",
                    "ACCEPTANCE_PACKAGE_R51.md",
                    "ACCEPTANCE_PACKAGE_R52.md",
                    "ACCEPTANCE_18_ITEMS_CURRENT.md",
                    "GOAL_PROMPT_ADDENDUM.md",
                    "REPORT_SUMMARY_R47_R52.md",
                    "R53_FRONTEND_DATA_AVAILABILITY.md",
                    "R54_TSP_CORE_REGRESSION.md",
                    "R55_DAILY_SYNC_RESTORE.md",
                    "R56_UPSTREAM_V054_MERGE.md",
                    "REPORT_R56_20261228.md",
                    "REPORT_R57_20261228.md",
                    "REPORT_R58_20261228.md",
                    "REPORT_R59_20261228.md",
                    "REPORT_R60_20261228.md",
                    "REPORT_R62_20261228.md",
                    "R61_EXTREME_FALSE_ALARM.md",
                    "DELEGATION_LOG_R61.md",
                    "REPORT_R63_20261228.md",
                    "REPORT_R64_20261228.md",
                    "GITHUB_COMPLIANCE_R64.md",
                    "REPORT_R65_R68_CI.md",
                    "REPORT_R70_UPSTREAM_SYNC.md",
                    "REPORT_R72_VERIFY_REANCHOR.md",
                    "REPORT_R73_SYNC_FAILURE_BRANCHES.md",
                    "REPORT_R74_CI_ACTIONS_DISABLED.md",
                    "REPORT_R76_PROGRESS_PANEL.md",
            "REPORT_R77_BASELINE_GAP_AUDIT.md",
            "REPORT_R78_STRUCTURAL.md",
            "REPORT_R79_DUALMODE.md",
            "FACTOR_PANORAMA_COVERAGE.md",
            "PREREG_R80_VALUE_FACTORS.md",
            "PREREG_R81_VALUE_COMBO.md",
            "PREREG_R82_FACTORY.md",
            "PREREG_R84_SENTIMENT.md",
            "PREREG_R87_CROSS_ASSET.md",
            "PREREG_R88_MAINLINE_LEADER.md",
            "PREREG_R89_SENTIMENT_REGIME.md",
            "REPORT_R80_VALUE_FACTORS.md",
            "REPORT_R81_VALUE_COMBO.md",
            "REPORT_R82_FACTORY.md",
            "REPORT_R84_SENTIMENT.md",
            "ACCEPTANCE_PACKAGE_R84.md",
            "REPORT_R85_ALIAS_AUDIT.md",
            "REPORT_R86_TENX_REACHABILITY.md",
            "REPORT_R87_CROSS_ASSET.md",
            "REPORT_R88_MAINLINE_LEADER.md",
            "REPORT_R89_SENTIMENT_REGIME.md",
            "REPORT_SUMMARY_R77_R89.md",
            "STEP0_DELTA_NOTES.md",
            "DATA_SOURCE_INVENTORY.md",
            "TUSHARE_CAPABILITY_MATRIX.md",
            "TSP_TRANSLATION_CONTRACT.md",
            "GAP_REGISTER.md",
            "STEP0_3_SUMMARY.md",
            "STEP3_5_AUDIT.md",
            "ONLINE_FALSE_POSITIVE_CRITERIA.md",
            "PREREG_D1_TRANSLATION_DRAFT.md",
            "REPORT_R91_D1_FIN_FACTORS.md",
            "PREREG_R92_D1_FIN_BATCH2.md",
            "REPORT_R92_D1_FIN_BATCH2.md",
            "REPORT_R93_FIN_FACTORS_ADDED.md",
            "REPORT_R94_FIN_FACTORS_HARNESS.md",
            "REPORT_SUMMARY_R90_R94.md",
            "REPORT_SUMMARY_R90_R110.md",
            "REPORT_SUMMARY_R90_R115.md",
            "REPORT_SUMMARY_R90_R117.md",
            "REPORT_SUMMARY_R90_R122.md",
            "REPORT_SUMMARY_R90_R123.md",
            "REPORT_SUMMARY_R90_R124.md",
            "REPORT_SUMMARY_R90_R133.md",
            "REPORT_SUMMARY_R90_R134.md",
            "REPORT_SUMMARY_R90_R138.md",
            "ACCEPTANCE_PACKAGE_R123.md",
            "REPORT_R112_NORM.md",
            "REPORT_R117_MID_FACTORS.md",
            "REPORT_R119_LOW_BETA.md",
            "FAILED_PATHS.md",
            "PREREG_R121_MID_BLEND.md",
            "REPORT_R121_MID_BLEND.md",
            "PREREG_R119_LOW_BETA.md",
            "PREREG_FORMULA_EXPLORATION.md",
            "REPORT_R128_FORMULA_EXPLORE.md",
            "REPORT_R129_FORMULA_EXPLORE.md",
            "REPORT_R130_FORMULA_EXPLORE.md",
            "REPORT_R131_FORMULA_DIAG.md",
            "REPORT_R132_TOP_EXCESS_SCAN.md",
            "REPORT_R133_FORMULA_GATE_V2.md",
            "PREREG_FORMULA_EXPLORATION_v2.md",
            "PREREG_R142_SCORE_COVERAGE.md",
            "REPORT_R142_SCORE_COVERAGE.md",
            "ACCEPTANCE_PACKAGE_R142.md",
            "ACCEPTANCE_PACKAGE_R148.md",
            "REPORT_R149_EXP_DECAY_IC.md",
            "PREREG_R151_EXPOSURE_AXIS.md",
            "REPORT_R151_EXPOSURE_AXIS.md",
            "REPORT_R152_FACTOR_POOL_EXPAND.md",
            "REPORT_R153_SCORE_SMOOTH.md",
            "REPORT_R154_SCORE_SIGN.md",
            "REPORT_R155_NOGATE_SPREAD.md",
            "REPORT_R156_VOL_TARGET.md",
            "REPORT_R157_PARETO_SUMMARY.md",
            "REPORT_SUMMARY_R90_R157.md",
            "REPORT_R159_DAILY_1PCT.md",
            "card_body_batch1.md",
            "card_body_batch2.md",
            "REPORT_R160_FACTORY_BATCH2.md",
            "card_body_batch3.md",
            "REPORT_R162_FACTORY_BATCH3.md",
            "card_body_batch4.md",
            "REPORT_R163_FACTORY_BATCH4.md",
            "card_body_batch5.md",
            "PREREG_R164_BATCH5.md",
            "PREREG_R163_MECHANISM2.md",
            "PREREG_R161_MECHANISM_AXIS.md",
            "PREREG_R159_DAILY_1PCT.md",
            "REPORT_R157_PARETO.md",
            "PREREG_R156_VOL_TARGET.md",
            "PREREG_R155_NOGATE_SPREAD.md",
            "PREREG_R154_SCORE_SIGN.md",
            "PREREG_R153_SCORE_SMOOTH.md",
            "PREREG_R152_FACTOR_POOL_EXPAND.md",
            "REPORT_R150_EXTERNAL_BENCHMARK.md",
            "PREREG_R149_EXP_DECAY_IC.md",
            "REPORT_R144_SIGNED_IC.md",
            "REPORT_R145_EXEC_TIMING.md",
            "REPORT_R145b_PLACEBO.md",
            "PREREG_R145_EXEC_TIMING.md",
            "PREREG_R144_SIGNED_IC.md",
            "PREREG_R117_MID_FACTORS.md",
            "PREREG_R112_NORM_RANK_VS_ZSCORE.md",
            "ROUND_R95.md",
            "ROUND_R96.md",
            "ROUND_R97.md",
            "ROUND_R98.md",
            "ROUND_R99.md",
            "ROUND_R101.md",
            "PREREG_R104_PEAD.md",
            "REPORT_R104_PEAD.md",
            "REPORT_R105_DB_FIELDS.md",
            "REPORT_R106_TURNOVER_INV.md",
            "PREREG_R106_TURNOVER_INV.md",
            "PREREG_R105_DB_FIELDS.md",
            "ACCEPTANCE_PACKAGE_R103.md",
                    "COVERAGE_REGISTRY.md",
                    "ACCEPTANCE_PACKAGE_R76.md",
                    "ALIGNMENT_LOG.md",
                    "REPORT_R34_R37_CONSOLIDATED.md",
                    "REPORT_ROUND3_20261217_CONSOLIDATED.md",
                    "REPORT_ROUND4_20261218_CONSOLIDATED.md",
                    "SUMMARY_REPORT_20261216.md", "SUMMARY_REPORT_20261217.md",
                    "SUMMARY_REPORT_20261218.md", "R28_PROGRESS.md"],
        "ideas": [
            "R7–R8：审计 + 适用性实测 + TSP 闸门通道。",
            "R12–R16：扩大回测范围、TradingView 资产集成、因子词典与字段字典统一化。",
            "R17–R22：遗留闭合、六层体检、PIT 口径重做、自动更新链路、纯因子暴露分解。",
            "R28：基线固化 + 残留清理 + 字典单位修正 + redundancy 持久化。",
            "R29：13 条候选策略 + BH-FDR / Deflated Sharpe 多重比较校正 —— **没有一条相对基线 10×**。",
            "R30：回测扩大到 2010-2026，并挖出一个 P0 前视 bug（详见 [[pitfalls]]）。",
            "R31–R32：因子重构清单 / 字段映射表 / 输出 schema 冻结；762 因子 × 3 窗口评估数据集；"
            "字典合并 eval_v1；阻塞字段人工确认清单。八项验收逐条对账见 REPORT_R32_VERIFICATION.md，"
            "未达标项（LOC / 速度 10× / 收益 10×）也在其中如实列出。",
        ],
        "related": ["strategy", "audits", "pitfalls"],
    },
    "audits": {
        "title": "审计记录",
        "tags": ["audit", "review"],
        "sources": ["AUDIT.md", "AUDIT_REPRO.md", "AUDIT_R8.md", "AUDIT_R9.md",
                    "AUDIT_R11.md", "AUDIT_R13.md", "AUDIT_R14.md", "AUDIT_R15.md",
                    "AUDIT_R16.md", "AUDIT_R17.md", "AUDIT_R18.md", "AUDIT_R19.md",
                    "AUDIT_R20.md", "AUDIT_R21.md", "AUDIT_R22.md",
                    "DICT_AUDIT_R28.md"],
        "ideas": [
            "审计与执行分离：关键结论必须由**没跑这个任务**的一方复核（见 [[delegation]]）。",
            "AUDIT_R20 推翻旧达标结论：PIT 口径重做后原「达标」不成立。",
            "AUDIT_R21 打通自动更新链路并验证单位契约。",
            "审计不通过不得合入：验收口径写在每份审计的头部。",
        ],
        "related": ["experiments", "delegation", "strategy"],
    },
    "pitfalls": {
        "title": "已踩坑清单与回归测试",
        "tags": ["pitfalls", "regression", "lookahead"],
        "sources": ["PITFALL_CHECKLIST.md"],
        "ideas": [
            "**P0 前视 bug（R30 确认）**：暴露闸门用当日 breadth/mom60 决定当日收益，等于先看当天收盘。扩展轴不滞后 CAGR 32.13% / Sharpe 2.276，滞后 1 日后 0.61% / 0.112。",
            "**短轴不显著 ≠ 没 bug**：R29 轴 1927 天闸门只变动 35 次（OOS 仅 3 次），同一 bug 只把 Calmar 从 1.318 抬到 1.507；扩展到 4122 天后被放大成 32pp。",
            "**暴露变动必须收费**，且只在有持仓的日子收费 —— 空仓日收费会在「分数未生成」的年份凭空造出 −0.5%/年成本噪声。",
            "**闸门信号必须与生产定义逐位一致**：breadth = raw 的 60 日滚动均值；mom60 = 几何、且已滞后 1 日。口径不一致时两套 breadth 相关仅 0.1947。",
            "**计算 fwd 必须除以 close[t]**：漏掉除法时 fwd 变成价格水平，IC 虚高到 0.995、组年化 5.7e9。",
            "**按日切块前必须按 date 排序**：不排序会让每块只有 1 行，全部被「<30 只股票」跳过，结果全 NaN。",
            "**polars 的 NaN 比较语义与 IEEE 相反**：`pl.Series([nan]).abs() > 2` 返回 True。"
            "用 polars 统计「|ls_t|>2 的因子数」把 NaN 行误计成达标（实测 18 误计成 55，全窗口口径 18→242）。"
            "阈值计数一律先 `is_finite()` 过滤，或在 numpy 里 `np.isfinite`。",
            "**rank 归一化分母按列算**：用总行数 n−1 时 NaN 占掉分母，覆盖率 0.5 时最大 rank 只有 0.5，"
            "`floor(rank*5)` 落不到 4 → 5 个分位组退化（ls_mean 偏 5.5e-2）。",
            "**fwd 的横截面秩必须在「该列 pair-valid 交集」内算**：先全局 rank 再取子集会让子集内秩间距变，"
            "Pearson 依赖间距 → IC 差 1.1e-3。",
            "**换手必须按 symbol 身份比，不能按数组位置**：`np.flatnonzero` 给的是当日有效子集里的下标，"
            "次日子集变了同一位置是另一只股票。",
            "每条坑都必须有回归测试；新增坑先写测试再改代码。",
        ],
        "related": ["strategy", "factor-recon", "invariants-and-caliber"],
    },
    "cleanup-and-version": {
        "title": "残留物清理与版本管理",
        "tags": ["cleanup", "version", "git"],
        "sources": ["CLEANUP_R22.md", "CLEANUP_R27.md", "CLEANUP_R32.md"],
        "ideas": [
            "清理必须先出清单（路径 / 类型 / 大小 / 保留或删除 / 理由），删除一律走归档或 `git rm`，可恢复。",
            "R27：ext_data 74 → 4 表（2.0GB → 26MB）；R22：其余残留分批归档。",
            "R32：只归档 14 个探针产物（53 KB，无消费者）；25 个旧分数矩阵（520 MB）**标待确认不删** —— "
            "它们被 RESULT.md / ASSUMPTIONS.md 当作历史结论的证据引用，删了那些数字无法原样复现。"
            "清理量在冲突优先级里排最后，复现证据排最前。",
            "基线打 tag（如 `baseline-r28-20261225`），每次迭代 commit 写清变更 / 证据 / 验收结果。",
            "数据快照、字典、映射表、架构文档全部 git 版本化；**不得覆盖基线结果与复现证据**。",
        ],
        "related": ["experiments", "architecture"],
    },
    "stop-and-plan": {
        "title": "停止条件与计划书",
        "tags": ["stop-reason", "plan"],
        "sources": ["STOP_REASON.md", "STOP_REASON_ROUND3.md",
                    "PLAN_R8_AUDIT_APPLICABILITY.md", "PLAN_R8_AUDIT_APPLICABILITY_v2.md"],
        "ideas": [
            "停止条件是**预注册**的，不是事后找理由：命中就停并写清证据，不许换个指标继续跑。",
            "R20 停止说明：PIT 口径重做后原达标结论不成立，因此停止而非继续调参。",
            "第三轮停止：停止规则命中（连续 N 轮无提升）。",
            "R8 计划书 v2 与 v1 并存：v2 按评审意见重排，v1 保留作对比，不删。",
        ],
        "related": ["invariants-and-caliber", "experiments", "audits"],
    },
    "delegation": {
        "title": "模型委派记录",
        "tags": ["delegation", "audit"],
        "sources": ["DELEGATION_LOG_R22.md", "DELEGATION_LOG_R28.md"],
        "ideas": [
            "委派必须写明：任务 ID、输入、输出、验收命令、边界、禁止项、最小上下文。",
            "关键审计不得由执行同一子任务的模型自审；Flash 产出必须经验收才能合入。",
            "同一错误重试 2 次仍失败 → 转更高一级模型或主代理，并记录失败原因。",
        ],
        "related": ["audits", "experiments"],
    },
}


# goal §5.5 五类（教训/失败案例/有效因子与数据源/数据源特性/决策记录）——
# 现有 wiki 按主题页组织；这里是「主题页 → 五类」的首版映射（一页归一类）。
CATEGORY = {
    "pitfalls": "教训",
    "stop-and-plan": "失败案例",
    "experiments": "失败案例",
    "factor-dictionary": "有效因子与数据源",
    "factor-recon": "有效因子与数据源",
    "data-field-dictionary": "数据源特性",
    "architecture": "数据源特性",
    "strategy": "决策记录",
    "invariants-and-caliber": "决策记录",
    "audits": "决策记录",
    "cleanup-and-version": "决策记录",
    "delegation": "决策记录",
}


def slug_files() -> list[str]:
    """所有被 wiki 消费的 md：顶层全部 + 子目录里被 sources 显式引用的。

    顶层 glob 会漏掉 `cron_launchers/README.md` 这类嵌套文档 —— 它们已被 architecture 页
    引用却不算进「源 md 总数」，会让计数与事实不符。这里把「已引用且存在于磁盘」的
    嵌套路径也计入，孤儿检查仍只针对顶层（顶层 md 必须被某个页面引用）。
    """
    top = sorted(p.name for p in HERE.glob("*.md"))
    nested = sorted(
        s for s in covered()
        if "/" in s and (HERE / s).is_file() and s not in top
    )
    return sorted(top + nested)


def covered() -> set[str]:
    out: set[str] = set()
    for spec in PAGES.values():
        out.update(spec["sources"])
    return out


def render_page(name: str, spec: dict) -> str:
    src = spec["sources"]
    src_fm = ", ".join(src)
    L = [
        "---",
        f"title: {spec['title']}",
        f"sources: [{src_fm}]",
        f"tags: [{', '.join(spec['tags'])}]",
        f"date: {date.today().isoformat()}",
        "---",
        "",
        f"# {spec['title']}",
        "",
        "## Key Ideas",
        "",
    ]
    L += [f"- {x}" for x in spec["ideas"]]
    L += ["", "## Summary", "", "本页只是索引层：**结论与证据在源文件里**，本页不复述细节，只标出"
          "「哪一份是权威、哪一份已被取代」。源文件一律保持原样，不因 wiki 而改写。", ""]
    L += ["## References", "", "### 源文件", ""]
    for s in src:
        L.append(f"- [`{s}`](../{s})")
    L += ["", "### 相关主题", ""]
    for r in spec["related"]:
        L.append(f"- [[{r}]]")
    L += ["", "- 返回 [[_index]]", ""]
    return "\n".join(L)


def render_index() -> str:
    files = slug_files()
    cov = covered()
    orphans = [f for f in files if f not in cov]
    L = [
        "---",
        "title: TSP / hermes_bridge 知识库索引",
        f"date: {date.today().isoformat()}",
        "tags: [index, wiki]",
        "---",
        "",
        "# 知识库索引",
        "",
        "hermes_bridge 下 66 个平铺 md 的主题索引。**源文件不动**，本 wiki 只做引用层。",
        "",
        "## 主题页",
        "",
        "| 主题 | 一行说明 | 源文件数 |",
        "|---|---|---:|",
    ]
    one_liners = {
        "architecture": "集成桥定位、数据分层、字段契约真源、自动更新链路",
        "data-field-dictionary": "19 表 806 字段的单位/复权/PIT/映射状态",
        "factor-dictionary": "762 条因子元数据（uf 434 / tv 218 / base 110）",
        "factor-recon": "因子重构清单 + 冻结的输出 schema 与 IC 口径",
        "strategy": "当前策略构造、扩展回测结论、适用性边界",
        "invariants-and-caliber": "单位契约、不变量、样本外预注册",
        "experiments": "R7–R30 各轮实验台账与结论",
        "audits": "R7–R28 独立审计记录",
        "pitfalls": "已踩坑清单 + 对应回归测试（含 P0 前视 bug）",
        "cleanup-and-version": "残留清理清单、归档方式、版本与基线 tag",
        "delegation": "模型委派与验收记录",
        "stop-and-plan": "预注册的停止条件命中记录 + 计划书 v1/v2",
    }
    for name, spec in PAGES.items():
        L.append(f"| [[{name}]] | {one_liners[name]} | {len(spec['sources'])} |")
    # 五类（goal §5.5）—— 按主题页归属统计源 md 数
    from collections import defaultdict
    cat_n: dict[str, int] = defaultdict(int)
    cat_pages: dict[str, list[str]] = defaultdict(list)
    for name, spec in PAGES.items():
        c = CATEGORY.get(name, "未分类")
        cat_n[c] += len(spec["sources"])
        cat_pages[c].append(name)
    L += ["", "## 五类（goal §5.5 口径）", "",
          "| 类别 | 主题页 | 源 md 数 |", "|---|---|---:|"]
    for c in ("教训", "失败案例", "有效因子与数据源", "数据源特性", "决策记录"):
        L.append(f"| {c} | {', '.join(cat_pages.get(c, []))} | {cat_n.get(c, 0)} |")
    L += [
        "",
        "## 当前状态（权威文件优先级）",
        "",
        "1. **结论**：`RESULT.md`（最新）> `STRATEGY.md`（定稿策略）> 各轮 REPORT",
        "2. **架构**：`ARCHITECTURE.md`",
        "3. **字典**：`DATA_FIELD_DICTIONARY.md` + `TSP_FIELD_MAPPING.md` + `FACTOR_DICTIONARY.md`",
        "4. **重构清单**：`FACTOR_RECON_LIST.md`（冻结）+ `OUTPUT_SCHEMA_V1.json`",
        "5. **坑**：`PITFALL_CHECKLIST.md`（先查这里再动手）",
        "",
        "> 优先级含义：冲突时以上面的为准；下面的是过程记录，保留但不推翻上面的。",
        "",
        "## 覆盖检查",
        "",
        f"- 源 md 总数：**{len(files)}**",
        f"- 已被页面引用：**{len([f for f in files if f in cov])}**",
        f"- 未引用（孤儿）：**{len(orphans)}**",
    ]
    if orphans:
        L += ["", "| 孤儿文件 |", "|---|"]
        L += [f"| `{o}` |" for o in orphans]
        L += ["", "> 孤儿不一定是垃圾：新产出的报告还没归类时会出现在这里。"
              "要消除它，在 `scripts/wiki_build.py` 的 PAGES 里挂到对应主题。"]
    L += ["", "## 维护规则", "",
          "1. 一主题一页；页太长就拆",
          "2. 交叉引用一律用双方括号语法（见各页 References → 相关主题）",
          "3. 每条结论必须能追到源文件（frontmatter `sources:`）",
          "4. 只更新不替换：旧结论标 `已作废` 并写明被什么取代，不删",
          "5. 新增 md 后重跑 `scripts/wiki_build.py`，孤儿清单会告诉你漏挂",
          ""]
    return "\n".join(L)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="只检查孤儿，不写文件")
    a = ap.parse_args()

    files = slug_files()
    cov = covered()
    orphans = [f for f in files if f not in cov]
    print(f"源 md {len(files)} 个 | 已引用 {len(files) - len(orphans)} | 孤儿 {len(orphans)}")
    for o in orphans:
        print(f"  孤儿: {o}")
    if a.check:
        return 0

    WIKI.mkdir(exist_ok=True)
    for name, spec in PAGES.items():
        (WIKI / f"{name}.md").write_text(render_page(name, spec), encoding="utf-8")
    idx = render_index()
    (WIKI / "_index.md").write_text(idx, encoding="utf-8")
    (WIKI / "index.md").unlink(missing_ok=True)   # 不要中间层，统一用 _index

    # 自检：任何 [[x]] 都必须能落到实际页面，否则本次生成算失败
    pages = {q.stem for q in WIKI.glob("*.md")}
    dangling = []
    for q in WIKI.glob("*.md"):
        for m in re.findall(r"\[\[([^\]]+)\]\]", q.read_text(encoding="utf-8")):
            if m not in pages:
                dangling.append((q.name, m))
    if dangling:
        print(f"FAIL 断链 {len(dangling)} 条: {dangling[:5]}")
        return 3
    print(f"链接自检通过：{len(pages)} 页，0 断链")

    h = hashlib.sha256()
    for p in sorted(WIKI.glob("*.md")):
        h.update(p.name.encode())
        h.update(p.read_bytes())
    meta = {
        "pages": len(PAGES) + 1,
        "source_md": len(files),
        "orphans": orphans,
        "sha256": h.hexdigest(),
        "built_by": "scripts/wiki_build.py",
    }
    (WIKI / "_wiki_meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"写入 {len(PAGES) + 1} 个页面 → {WIKI}")
    print(json.dumps({k: v for k, v in meta.items() if k != 'orphans'}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
