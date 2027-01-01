# TSP Hermes Bridge 阶段总结 R90–R94（2026-12-31）

> 分支 `feature/r28-build-optimize` ｜ HEAD `1acee0a1` ｜ PR #1 = OPEN
> 上一版阶段总结：`REPORT_SUMMARY_R77_R89.md`（HEAD 213fa623）

## 1. 门禁现状（实测）

| 项 | 结果 |
|---|---|
| 32 项判据（默认） | **PASS 29 / PASS_WITH_GAPS 3 / PARTIAL 0 / FAIL 0** |
| `bin/verify` | **211 PASS / 0 FAIL / 0 SKIPED**（HEAD 621dabc6 复核；本轮再跑 211/0） |
| `hermes_bridge` pytest | **1664 passed / 4 skipped** |
| ruff | **All checks passed** |
| TSP 服务 | v0.5.4 `/health` ok |
| wiki 源 md | **171** |

> 未全 PASS → **不得宣称全绿**。

## 2. 本轮做了什么

| 轮次 | 内容 | 结果 |
|---|---|---|
| **R90 Step0–3** | 只读盘点：数据源资产 / Tushare 能力矩阵 / 翻译层契约 / 缺口登记 | 7 份交付（`STEP0_DELTA_NOTES` / `DATA_SOURCE_INVENTORY` / `TUSHARE_CAPABILITY_MATRIX` / `TSP_TRANSLATION_CONTRACT` / `FIELD_MAPPING.csv` 1409 行 / `GAP_REGISTER` 36 条 / `STEP0_3_SUMMARY`） |
| **R90 Step3.5** | 审计确认 + GAP-E1 复核（D5 授权）+ D2 口径 + D1 草案 | `STEP3_5_AUDIT` / `ONLINE_FALSE_POSITIVE_CRITERIA` / `PREREG_D1_TRANSLATION_DRAFT` |
| **GAP-E1 复核** | HEAD `621dabc6` 重跑 verify + pytest | verify **211/0/0**、pytest **1664/4**，与旧证据 `569ad25b` 一致 |
| **R91** | D1 选项 A 第 1 批：财务 3 因子三窗口 eval | `uf_fin_ocf_ratio` **过门槛**；`uf_fin_accrual` 三段同号但为负；`uf_fin_roa` train 为负 |
| **R92** | D1 选项 A 第 2 批：财务 4 因子 | **0/4 过门槛**（current_ratio 三段负、其余符号翻转） |
| **R93** | 用户「接受」→ 2 因子写入面板 | 面板 **550→552**、registry **766→768**、eval_v1 **2298→2304** |
| **R94** | 新因子 C00 harness 策略层验证 | **无 alpha**（单因子 OOS Calmar −0.31 / 0.09；混合 −0.08 / 0.36；基线 1.33） |

## 3. 因子层结果（R91 / R92，三窗口 IC）

| 因子 | train 2020-24 | oos 2025-26 | holdout 2026 | 判定 |
|---|---|---|---|---|
| `uf_fin_ocf_ratio` | +0.0230 | +0.0147 | +0.0564 | ✅ 过门槛（已入面板） |
| `uf_fin_accrual_inv`（取反） | +0.0347 | +0.0184 | +0.0403 | ✅ 过门槛（已入面板） |
| `uf_fin_roa` | −0.0032 | +0.0157 | +0.0380 | ❌ train 为负 |
| `uf_fin_current_ratio` | −0.0239 | −0.0069 | −0.0154 | ❌ 三段同为负 |
| `uf_fin_asset_turnover` | +0.0021 | +0.0082 | −0.0051 | ❌ 符号翻转 |
| `uf_fin_capex_ratio` | −0.0169 | +0.0106 | −0.0031 | ❌ 符号翻转 |
| `uf_fin_selling_exp_ratio` | −0.0192 | −0.0289 | +0.0042 | ❌ 符号翻转 |

门槛（R80 同款）：三段 IC 同号为正 且 holdout |IC| ≥ 0.02。**7 条候选通过 2 条**。
PIT：`announce_date` 后 T+1 生效、取最新报告期；4 张表生效日取最晚。

## 4. 策略层（R94，C00 harness）

| 候选 | IS CAGR/Calmar | OOS CAGR/Calmar | OOS MDD |
|---|---|---|---|
| **C00 基线** | 2.57% / 0.20 | **7.93% / 1.33** | −6.02% |
| F1 `uf_fin_ocf_ratio` | −0.10% / −0.01 | −2.83% / −0.31 | −9.10% |
| F2 `uf_fin_accrual_inv` | −0.96% / −0.05 | 0.44% / 0.09 | −5.16% |
| F3 基线+F1 50/50 | −0.09% / −0.01 | −0.71% / −0.08 | −7.40% |
| F4 基线+F2 50/50 | −1.06% / −0.06 | 1.82% / 0.36 | −5.17% |

**结论**：因子层 IC 正 ≠ 策略层有效；按目标 §4 记为**路径级失败**，不推广为「财务因子无效」。

## 5. 数字变动

| 项 | R89 | 现在 |
|---|---:|---:|
| 因子定义 | 766 | **768** |
| 面板列 | 550 | **552** |
| 字段映射字段 | 1409 | **1411** |
| eval_v1 行 | 2298 | **2304**（768×3） |
| effective | 753 | **755**（alias 13 不变） |
| 6 条 uf_* alias | 保持不动 | 保持不动（D4-A） |
| `uf_val_size` | 已撤列 | 未复活 |

## 6. 关键发现 / 必须披露

1. **`metrics.operating_cash_to_revenue` 100% 全空**（267,679/267,679）→ 改用 `cash_flow.net_operating_cash_flow / income.revenue` 现算（用户已接受）。
2. **`r42_sw_l1.out_date` 全 null** → 行业 PIT 不成立，GAP-T6 建议不做。
3. **改面板后必踩的两个连带点**：ruff（未用变量）+ 判据 ②③（`FACTOR_RECON_LIST.json`、`TSP_FIELD_MAPPING.json` 需重跑 `r31_recon_list.py`）→ 已修，判据回 29/3/0/0。
4. verify 曾 210/1（R76 判据）、209/2（R11+R76，新 md 未挂 wiki 索引）→ 已全部修。

## 7. 剩余 / 未做

- **10× 未达**（0 命中，R86 已给上限 + 帕累托 + 扩展路径）
- **㉘ 在线误报率**：口径已写死（`ONLINE_FALSE_POSITIVE_CRITERIA.md`），现有 warn/crit 仅 3 条 → 维持 PASS_WITH_GAPS
- **not done**：GAP-T6 行业（PIT 不成立）、GAP-T1（enriched 几乎已在面板）、D1 选项 A 的其余财务字段、策略层组合搜索
- **PR #1 仍 OPEN**（D3-A）；cron 未接（D6-A）；数据未采购

## 8. 复现命令

```bash
cd hermes_bridge
../backend/.venv/bin/python scripts/r91_d1_fin_factors_eval.py
../backend/.venv/bin/python scripts/r92_d1_fin_factors_batch2.py
../backend/.venv/bin/python scripts/r93_append_fin_columns.py
../backend/.venv/bin/python scripts/r93_register_fin_factors.py
../backend/.venv/bin/python scripts/r31_eval_dataset.py
../backend/.venv/bin/python scripts/r31_recon_list.py
../backend/.venv/bin/python scripts/r94_fin_factors_harness.py
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 bash bin/verify
```
