<!-- 自建 wiki 五类条目（goal §5.5）· 生成脚本 scripts/r82_knowledge_wiki.py · 时间不可逆：条目写入即冻结 -->

# lessons

---
date: 2026-12-30
round: R79
source: PREREG_R79_DUALMODE.md
evidence: out/r79_dualmode.json
conclusion: 状态/闸门用当日信息算出就必须滞后 1 日再乘当日收益；未滞后 D3 36.69% → 滞后 23.54%。
scope: 所有 harness 模拟（r29/r78/r79/r81）
expiry: 永久
---

---
date: 2026-12-30
round: R81
source: REPORT_R81_VALUE_COMBO.md
evidence: out/r81_value_combo.json
conclusion: blend 必须在同一宇宙内：ICW 只覆盖 ~43 只/日(3.94%)，与 800 只价值 rank 直接混合会把候选挤出去（全变 −1.6%）。
scope: 任何多分数合成
expiry: 永久
---

---
date: 2026-12-30
round: R80
source: REPORT_R80_VALUE_FACTORS.md
evidence: out/factor_eval_v1.parquet
conclusion: 追加列后 date 列被 cast 成 String → r28_factor_oos_stats 报 'str' object has no attribute 'year'；追加脚本必须还原 Date。
scope: scripts/r80_append_value_columns.py 类
expiry: 永久
---

---
date: 2026-12-30
round: R82
source: REPORT_R82_FACTORY.md
evidence: out/r82_daily.json
conclusion: 整手可买性要用 raw_close（实际价），不能用 close（复权价）；字段字典：打分用 close、盘口/涨跌停用 raw_close。
scope: 执行层约束
expiry: 永久
---

---
date: 2026-12-30
round: R77
source: REPORT_R77_BASELINE_GAP_AUDIT.md
evidence: out/r77_acceptance.json
conclusion: 新增 md 必须挂进 scripts/wiki_build.py 的源清单，否则 2 条 wiki 测试红；面板重发要用 --reset；acceptance json 要 cp 到 r76_acceptance.json。
scope: hermes_bridge 流程
expiry: 永久
---

---
date: 2026-12-30
round: R78
source: REPORT_R78_STRUCTURAL.md
evidence: out/r78_structural.json
conclusion: 单 offset 数字不可信；所有结论用 5 offset 均值 + BH-FDR 校正。
scope: 所有策略评估
expiry: 永久
---

---
date: 2026-12-30
round: R83
source: REPORT_R77_BASELINE_GAP_AUDIT.md
evidence: out/r83_acceptance.json
conclusion: 判据里的硬编码计数会过期：因子数 762→766、字段字典表数 19→24 都曾让判据误报 FAIL；计数必须绑定 registry 单一真相源，不得硬编码。
scope: r32_acceptance_check 全部计数类判据
expiry: 永久
---

