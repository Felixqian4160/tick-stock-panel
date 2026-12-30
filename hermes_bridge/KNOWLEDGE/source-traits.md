<!-- 自建 wiki 五类条目（goal §5.5）· 生成脚本 scripts/r82_knowledge_wiki.py · 时间不可逆：条目写入即冻结 -->

# source-traits

---
date: 2026-12-30
round: R80
source: DATA_FIELD_DICTIONARY.md
evidence: data/factor_values/2025.parquet
conclusion: factor_values: close=复权价、raw_close=未复权实际价、amount=元、volume=股；close 用于收益/打分，raw_close 用于盘口/整手。
scope: L4 面板
expiry: 永久
---

---
date: 2026-12-30
round: R80
source: REPORT_R80_VALUE_FACTORS.md
evidence: data/research/r35_daily_basic/year=2019.parquet
conclusion: Tushare daily_basic（pe_ttm/pb/ps_ttm/dv_ratio/circ_mv）仅 2019 起 → 新列 2010-2018 为 null；凭据走 app.secrets_store。
scope: 估值/红利/市值因子
expiry: 数据源仍可用期间
---

---
date: 2026-12-30
round: R81
source: REPORT_R81_VALUE_COMBO.md
evidence: out/_score_icw_w20.npy
conclusion: _score_icw_w20.npy 覆盖率 3.94%（每日中位 43 只）→ 候选池极稀疏，混合必须先限制到候选池。
scope: harness 打分矩阵
expiry: 永久
---

---
date: 2026-12-30
round: R77
source: REPORT_R77_BASELINE_GAP_AUDIT.md
evidence: data/research/st_history.parquet
conclusion: ST 时间轴来自 Tushare namechange（8202 行/5092 标的）；data/instruments 只有单一 as_of 快照，不能当 PIT。
scope: ST 排除
expiry: 永久
---

