# STEP3_5_AUDIT — 上一轮（Step 0–3）文件与索引审计

> 只读审计。结论：**上一轮披露「新增 7 个 md」是笔误 —— 实际是 6 个 md + 1 个 csv + 1 个脚本**（commit `a212ec00`）。

## 1. 第 7 个 md 的澄清

**不存在第 7 个 md。** commit `a212ec00` 的 `--stat` 实测：

| 文件 | 行数 |
|---|---:|
| `hermes_bridge/DATA_SOURCE_INVENTORY.md` | 86 |
| `hermes_bridge/FIELD_MAPPING.csv` | 1410 |
| `hermes_bridge/GAP_REGISTER.md` | 76 |
| `hermes_bridge/STEP0_3_SUMMARY.md` | 46 |
| `hermes_bridge/STEP0_DELTA_NOTES.md` | 39 |
| `hermes_bridge/TSP_TRANSLATION_CONTRACT.md` | 74 |
| `hermes_bridge/TUSHARE_CAPABILITY_MATRIX.md` | 37 |
| `hermes_bridge/scripts/r90_inventory_gen.py` | 161 |
| `hermes_bridge/scripts/wiki_build.py` | +6 |
| `hermes_bridge/wiki/{_index,_wiki_meta,experiments}.md` | wiki 重建 |

- md = **6 个**；csv = `FIELD_MAPPING.csv`；脚本 = `scripts/r90_inventory_gen.py`
- 另有 `out/step1_stats.json`（在 `out/` 下，**被 gitignore 不跟踪**）—— 可能是「第 7 个」的来源，但它是 json 不是 md。
- **结论**：上一轮汇报的「7 个 md」计数错误，已在 `STEP0_3_SUMMARY.md` 与本文件更正为 **6 md + 1 csv + 1 脚本**。

## 2. wiki 索引实况

`scripts/wiki_build.py` 本轮实际加入索引的 **6 个 md**（与上表 6 个完全一致）：

1. `STEP0_DELTA_NOTES.md`
2. `DATA_SOURCE_INVENTORY.md`
3. `TUSHARE_CAPABILITY_MATRIX.md`
4. `TSP_TRANSLATION_CONTRACT.md`
5. `GAP_REGISTER.md`
6. `STEP0_3_SUMMARY.md`

- `STEP0_3_SUMMARY.md` **在索引内** ✓
- 实测 `wiki_build.slug_files()` = **163**，`covered()` = 166，**orphans = []**（无漏项）
- `tests/test_wiki_structure.py` → **5 passed**（本轮未重跑门禁；这是上一轮索引确认时跑的）

## 3. 是否存在索引漏项风险

- 当前：**无漏项**（orphans = []）。
- 风险点：`tests/test_wiki_structure.py::test_all_source_md_are_indexed` 要求每份源 md 被某主题页引用；新增 md 不挂索引会红。本轮新增的 `STEP3_5_AUDIT.md` / `ONLINE_FALSE_POSITIVE_CRITERIA.md` / `PREREG_D1_TRANSLATION_DRAFT.md` 必须同样挂进 `wiki_build.py` 并重建 wiki（本轮会做）。

## 4. 本轮新增/修改文件清单与 git 状态

| 文件 | 状态 |
|---|---|
| `STEP3_5_AUDIT.md` | 新增 |
| `ONLINE_FALSE_POSITIVE_CRITERIA.md` | 新增（D2） |
| `PREREG_D1_TRANSLATION_DRAFT.md` | 新增（D1 草案） |
| `GAP_REGISTER.md` | 修改（仅 GAP-E1 行） |
| `scripts/wiki_build.py` | 修改（索引 +3 个新 md） |
| `scripts/r87_cross_asset.py` / `r89b_sentiment_gate.py` / `r90_inventory_gen.py` | 修改（ruff 修复） |
| `out/r90_verify_621dabc6.json` / `out/r90_pytest_621dabc6.json` | 新增（out/ 被 gitignore，不跟踪） |
| `wiki/*` | 重建（166 源 md） |

git 状态：提交后工作区干净（见本轮末尾汇报）。

## 5. 与本轮任务的关系

- 审计确认不影响 D1–D6 的既定选择；
- D5 授权的一次 GAP-E1 复核 → 见 `out/r90_verify_*.json`、`out/r90_pytest_*.json` 与 `GAP_REGISTER.md` 的 GAP-E1 行。
