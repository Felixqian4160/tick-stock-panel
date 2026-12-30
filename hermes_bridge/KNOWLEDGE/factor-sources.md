<!-- 自建 wiki 五类条目（goal §5.5）· 生成脚本 scripts/r82_knowledge_wiki.py · 时间不可逆：条目写入即冻结 -->

# factor-sources

---
date: 2026-12-30
round: R80
source: REPORT_R80_VALUE_FACTORS.md
evidence: out/factor_eval_v1.parquet
conclusion: 价值/红利 4 因子三窗口 IC 全正：uf_val_dy holdout IC 0.152/IR 0.508；uf_val_ep 0.131/0.488；uf_val_bp 0.099/0.357；uf_val_sp 0.055/0.254。
scope: 2019-2026，逐日横截面 spearman IC
expiry: 数据源仍可用期间
---

---
date: 2026-12-30
round: R81
source: REPORT_R81_VALUE_COMBO.md
evidence: out/r81_value_combo.json
conclusion: V2a（0.8 ICW + 0.2 价值，候选池内）OOS Calmar 1.42 vs C00 1.33、MDD −5.65% vs −6.02%，t=−0.02 不显著。
scope: harness 1927×1337
expiry: 下一轮复核前
---

---
date: 2026-12-30
round: R82
source: REPORT_R82_FACTORY.md
evidence: out/r82_watch_pool.json
conclusion: 观察池 20 条候选（blend70_h30_m20_equal_s1.0 等）IS Calmar 0.13 / 部分 OOS 4.72。
scope: R82 日循环
expiry: 下月循环重打分
---

