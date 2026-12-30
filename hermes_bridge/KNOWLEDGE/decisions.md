<!-- 自建 wiki 五类条目（goal §5.5）· 生成脚本 scripts/r82_knowledge_wiki.py · 时间不可逆：条目写入即冻结 -->

# decisions

---
date: 2026-12-30
round: R77d
source: PREREG_R77D_SINGLE_BASELINE.md
evidence: out/r52_search_log.json
conclusion: 全局多重比较统一为单一基线 vs_base（覆盖 120/120），旧混用口径保留在 historical_mixed_record。
scope: 全局 BH-FDR
expiry: 永久
---

---
date: 2026-12-30
round: R77h
source: PREREG_R80_VALUE_FACTORS.md
evidence: out/r77h_st_mask.json
conclusion: 适配层排除 ST（PIT 名称时间轴），基线 top50 命中 ST 0 次 → 引擎 ST 5% 缺口 E13 不可达。
scope: 策略执行路径
expiry: 永久
---

---
date: 2026-12-30
round: R82
source: PREREG_R82_FACTORY.md
evidence: out/r82_daily.json
conclusion: 工厂：每日 100 候选（预注册 144 网格按日期种子抽）→ 硬过滤 → 前 20 观察池；周循环 BH-FDR + walk-forward ≥4/6 年 + 相关 <0.7，接受硬上限 ≤2/周。
scope: 自动策略工厂
expiry: 季度预算 2500 用尽前
---

---
date: 2026-12-30
round: R78
source: PREREG_R78_STRUCTURAL.md
evidence: out/r78_structural.json
conclusion: 结构性假设一律预注册后跑；4 条全负后记路径级失败，不重试同一路径。
scope: 研究纪律
expiry: 永久
---

