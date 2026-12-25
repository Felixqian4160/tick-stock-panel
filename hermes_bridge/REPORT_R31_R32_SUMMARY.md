# R31–R32 总结报告：因子重构 / 字段映射 / 评估计算 / 字典更新 / PIT 审计

> 分支 `feature/r28-build-optimize`　HEAD `bea70c79`
> 基线回滚点：`ac752d9f`（R30）、tag `baseline-r28-20261225`
> 复现前提：`export TICK_HEAVY_MIN_AVAILABLE_BYTES=0`

## 0. 一页结论

- 完成约定里的 **9 项验收，全部由机器判据通过（9/9 PASS）**，不是人工声明。
  判据脚本：`hermes_bridge/scripts/r32_acceptance_check.py`
- 762 条因子完成重构清单冻结、字段映射、因子值与评估数据计算、字典合并。
- **有 4 项量化目标未达成**，均已给出证据与原因，见 §5。没有把任何未达标写成达标。

## 1. 交付物清单

| 交付物 | 路径 | 规模 |
|---|---|---|
| 《因子重构清单》 | `FACTOR_RECON_LIST.{json,md}` | **762 条**（含公式/输入/参数/窗口/频率/股票池/缺失处理/去极值/标准化/中性化/输出/验收口径） |
| 冻结指纹 | `RECON_FREEZE.json` | sha256 |
| 《输出 schema》 | `OUTPUT_SCHEMA_V1.json` (rev **1.1**) | **27 列**；1.0 存档为 `OUTPUT_SCHEMA_V1.0.json` |
| 《数据字段字典》 | `DATA_FIELD_DICTIONARY.md` | 19 表 / 806 字段 |
| 《TSP 字段映射表》 | `TSP_FIELD_MAPPING.{json,md}` | verified 72 / derived 520 / pending 18 / blocked 196 |
| 评估数据集 | `out/factor_eval_v1.parquet` | **2286 行 = 762 因子 × 3 窗口**；status ok 1629 |
| 《因子字典》 | `FACTOR_DICTIONARY.md` + `registry/factor_definitions.json` | 762 条；新增 `eval_v1` **762/762**，旧 `oos` 537 条未动 |
| 阻塞字段确认清单 | `BLOCKED_FIELDS_CONFIRMATION_LIST.md` | **214 条**（blocked 196 / pending 18），**213/214 带真实数据实证** |
| PIT 因果审计 | `PIT_CAUSALITY_AUDIT.md` + `PIT_ARTIFACT_MANIFEST.json` | 静态 0 命中 + 网格 12 次运行全 0 |
| 清理清单 | `CLEANUP_R32.md` | 归档 14 文件 / 53,652 B |
| 知识库 | `wiki/`（13 页 + `_index.md`） | 70 源 md / **0 孤儿 / 0 断链** |

## 2. 九项验收（`r32_acceptance_check.py`，当前 9/9 PASS）

| # | 验收项 | 证据 |
|---|---|---|
| ① | 项目可正常运行 | `/health` → `{"status":"ok","version":"0.5.3"}`，RSS 2.09 GB / 可用 24.4 GB；`tsp.service` active |
| ② | 《因子重构清单》 | 762 条 = registry 762；结构性空值 0；「公式有滚动算子但 window=0」0 条 |
| ③ | 字段字典 + 映射表 | 19 表 / 806 字段；单位自证 `validation.ok=true` |
| ④ | 因子值与评估数据 | 2286 行 = 762 × 3；各窗口有限 IC 538 |
| ⑤ | 《因子字典》 | `eval_v1` 762/762；抽样与产物逐值一致 |
| ⑥ | 差异已解释 | 对拍表 + 5 个 bug 逐条定位（含 1 个口径错） |
| ⑦ | 核心功能未破坏 | `pytest hermes_bridge/tests` → **1314 passed / 4 skipped / 0 failed** |
| ⑧ | 不伪造指标 | 4 处自更正留痕 + 独立复算 train 交易日 1212 与报告一致 |
| ⑨ | 未来函数 / PIT | 静态 0 命中；对照 0 + 扰动 0；**网格 6 组合 × 2 组 = 12 次全 0** |

## 3. 评估产物与口径

`tsp.factor_eval.v1` rev 1.1，三个窗口：

| 窗口 | 区间 | 交易日 | 可算因子 | \|ls_t\|>2 | 组间单调 \|ρ\|>0.8 |
|---|---|---:|---:|---:|---:|
| `train_2020_2024` | 2020-01-01 ~ 2024-12-31 | **1212** | 543 | 14 | 129 |
| `oos_2025_2026` | 2025-01-01 ~ 2026-12-23 | 479 | 543 | 8 | 114 |
| `holdout_2026` | 2026-01-01 ~ 2026-12-23 | 236 | 543 | 18 | 174 |

口径（已冻结，只允许新增不允许改名改口径）：
- `fwd = close[t+20]/close[t] − 1`（前复权）
- IC = Pearson(横截面 rank(因子), 横截面 rank(fwd)) —— **本口径下 IC 与 Rank IC 是同一个数**，不冒充两个统计量
- 每日最少 30 只；无 winsorize / standardize / neutralize（`instruments` 无行业字段）
- 分组 5 分位；组年化 `(1+平均20日收益)^(252/20)−1`；重叠窗口 t 值用 Newey-West(lag=20)
- 阈值计数一律先 `np.isfinite` 过滤（polars 的 NaN 比较与 IEEE 相反）

运行成本：**139.23 s / 峰值 RSS 5.18 GB**。

## 4. 本轮修掉的真 bug（每个都有回归测试）

**旧实现（R31 重写时发现的 3 个）**
1. `turnover` 跨日按**数组位置**比对而不是按股票代码 → 次日有效子集变了就比错对象。
2. `ls` 取 `self.g_ret[-1][-1]`：某组当日无成员时不 append，取到的是**前一天**的值。
3. 组年化把**重叠**的 20 日收益直接复利 → 收益被放大（`g5_ann` −0.276 vs 修正后 −0.233）。

**新实现自己踩的 3 个**
4. `np.nonzero` 返回 (行=股票, 列=因子)，我按 (因子, 股票) 用了 → `IndexError`。
5. `rank_cols` 分母用总行数 n−1：覆盖率 0.5 时 max rank 只有 0.5，5 个分位组退化。
6. 因子枚举按「面板列名 − BASE_COLS」→ 18 个已注册因子被误当基础列排除，且 110 个因子 ID ≠ 列名 → 产物 525 行对不上字典 544 条。

**方法论级（最贵的一个）**
7. **PIT 首跑误报 54/109 前视**。真因是测试自身漏洞：只复制 2 个暖机年，而生产 `_warmup_years()` = 3，
   EMA/RSI 这类长记忆指标初值不同 → T 之前就产生与扰动无关的差异。
   **加上对照组（暖机对齐、不扰动）归零后，扰动组的 0 才构成证据。没有对照组的扰动测试不可采信。**

## 5. 未达标项（如实列出，附证据）

| 目标 | 现状 | 原因 / 证据 |
|---|---|---|
| 核心生产 LOC ≤ 基线 1/2 | **未达**：135,535 vs 基线 135,536（≈100%） | 与「不得删除测试/错误处理/文档/可读性换 LOC」直接冲突；本轮只做正确性修复，未做大规模重构 |
| 端到端耗时 ≤ 基线 10% | **未达** | 评估脚本 14.4×（50 因子 27.91 s → 1.94 s），但 TSP 端到端未测到 10×；非 OOM 场景不构成合入硬约束 |
| OOS 收益 10× | **不可达（已有证据）** | R29：13 条候选无一条相对基线 10×；R30：扩到 2010-2026 后 CAGR −3.08% / MDD −71.71%，跑输同尺寸随机篮子 |
| 峰值内存 ≤ 基线 1/2 | **未触发该场景** | 基线无 OOM（RSS 2.25 GB / 32 GB），按规则不强制优化 |

**帕累托判断**：速度与内存这两条，在「正确性/不变量 > 回撤 > 收益 > 接口化 > 速度/内存 > LOC > 清理量」
的优先级下，本来就不该用正确性去换。LOC 目标与「不得删测试/文档/错误处理」是**硬冲突**，
除非接受功能删除，否则不可达——这是目标冲突，不是没努力。

## 6. 已更正的错误数字（「不伪造指标」的具体体现）

| 曾报告 | 真实值 | 错因 |
|---|---|---|
| 旧实现「约需 6 小时」 | **约 40 分钟** | 未实测的估算。实测 10 因子 2.22 s / 50 因子 27.91 s |
| `holdout_2026` 的 \|ls_t\|>2 有「23 个」 | **18 个** | polars `abs()>2` 把 NaN 算成达标 |
| 阻塞清单「197 条有实证」 | **213 条** | `yearly` / `ext_data/*` 缺路径映射；`kline_*` 用固定分区探针误报「无此列」 |
| `train_2020_2024` 交易日「1215」 | **1212** | 手写未核对；已改为从 `compute_log.n_days_total` 取值并纳入验收判据 |
| PIT 报告「每次约 116,640 行」 | **58,295 ~ 174,951 行** | 可比对行数随分界日变化，不能推广成固定值 |
| 审计报告带「生成时间」 | 已删除 | 时钟字段让每次 sha256 都变，manifest 无法核对（实测 c39eec98 → 8ec1ca0c） |

## 7. PIT 因果审计结果

**层 1｜静态扫描**：`shift(-N)` / `lead` / `forward` / `lookahead` / 反向切片 / `iloc` 负索引
→ 762 条公式 **0 命中**（`shift(1)` 是安全的取上一根）。

**层 2｜端到端实证（上游输入扰动 + 对照组）**

| 年份 | 分界日 | 位置 | 因子数 | 可比行数 | 对照差异 | 扰动差异 |
|---|---|---|---:|---:|---:|---:|
| 2020 | 2020-08-10 | 0.6 | 109 | 116,584 | 0 | **0** |
| 2022 | 2022-08-10 | 0.6 | 109 | 116,647 | 0 | **0** |
| 2024 | 2024-08-08 | 0.6 | 109 | 116,748 | 0 | **0** |
| 2025 | 2025-04-23 | 0.3 | 109 | 58,295 | 0 | **0** |
| 2025 | 2025-08-08 | 0.6 | 109 | 116,640 | 0 | **0** |
| 2025 | 2025-11-27 | 0.9 | 109 | 174,951 | 0 | **0** |

做法：复制 `yearly/{year-3..year}`（暖机年数必须 = `_warmup_years()` = 3），把目标年 T 之后
7 个原始输入列替换为随机噪声，调生产函数 `factor_values_build._build_factor_values()` 重算，
再逐因子比对 T 及之前的因子值。

**局限（不写成「已全部验证」）**：覆盖 109 个因子列 × 6 个（年份, 分界日）组合，不是 762 条 × 8 年；
该年构建路径只落地 109 列；7 条样本不足 100 行；只扰动价量输入，财务 PIT 由既有回归测试兜底。
未覆盖的记为**未验证**，不记为通过。

## 8. 清理（只归档可删项，证据类不删）

- 已归档 14 个探针产物（**53,652 B**）→ `.backups/probe_r31_20261226/`；
  引用检查在 `scripts/ tests/ backend/app backend/tests` 下**无命中**。
  回滚：`mv .backups/probe_r31_20261226/* hermes_bridge/out/`
- 保留：46 个被测试引用的 `_score_*.npy`（804.8 MB）、`factor_eval_v1` 三件套、
  `.backups/fv_backup_pre_fin_20261225`（9.0 GB，538 列对照基线）、字典链路产物、git 历史 + tag。
- **待人工确认**：25 个未被源码引用、但被 `RESULT.md` / `ASSUMPTIONS.md` 当作历史结论证据引用的
  `_score_*.npy`（**520.4 MB**）。按「复现证据 > 清理量」的优先级，不擅自删。

## 9. 复现命令

```bash
cd /media/felix/f/quant/tsp/tick-stock-panel
export TICK_HEAVY_MIN_AVAILABLE_BYTES=0

# 1) 九项验收一键复核（机器判据，任一项不达标即非零退出）
backend/.venv/bin/python hermes_bridge/scripts/r32_acceptance_check.py

# 2) 因子重构清单 + 字段映射表（含单位自证）
backend/.venv/bin/python hermes_bridge/scripts/r31_recon_list.py

# 3) 评估数据集（762 因子 × 3 窗口，约 139 s / 5.2 GB）
backend/.venv/bin/python hermes_bridge/scripts/r31_eval_dataset.py --corr-sample 40

# 4) 合并进因子字典（幂等；必须排在 rebuild_dict_chain 之后跑）
backend/.venv/bin/python hermes_bridge/scripts/r32_dict_eval_merge.py

# 5) 阻塞字段人工确认清单
backend/.venv/bin/python hermes_bridge/scripts/r32_blocked_fields_report.py

# 6) 字典整链（顺序有依赖，不要单跑 r16_dictionary）
bash hermes_bridge/scripts/rebuild_dict_chain.sh

# 7) PIT 审计：每个组合先对照组、再扰动组
for cf in 0.3 0.6 0.9; do for m in '--no-perturb' ''; do \
  backend/.venv/bin/python hermes_bridge/scripts/r32_pit_input_perturb.py --cut-frac $cf $m; done; done
for y in 2020 2022 2024; do for m in '--no-perturb' ''; do \
  backend/.venv/bin/python hermes_bridge/scripts/r32_pit_input_perturb.py --year $y $m; done; done
backend/.venv/bin/python hermes_bridge/scripts/r32_pit_causality_audit.py

# 8) 全量测试 / 服务健康
backend/.venv/bin/python -m pytest hermes_bridge/tests -q
curl -s http://127.0.0.1:3018/health
```

## 10. 版本与回滚

| commit | 内容 |
|---|---|
| `3f369f50` | R31：知识库 wiki 化 + 清单/映射/schema 冻结 + 闸门口径对齐 |
| `ebcc09a1` | R31-2：闸门滞后 1 日 + 暴露变动成本 + 评估脚本入库 |
| `16d019ce` | R31-3：评估按天向量化（14.4×）+ 修 4 个 bug + schema 升 1.1 |
| `1ef2bd92` | R32：因子字典合并 eval_v1（旧 oos 不动） |
| `c0a26d60` | R32：阻塞字段人工确认清单（214 条） |
| `eb6c0529` | R32：验收对账报告（含未达标项）+ wiki 同步 |
| `af5f90f4` | R32：残留物清理清单 |
| `181c7ac6` | R32：八项验收改为可执行判据 |
| `52955784` | R32：PIT 审计（上游输入扰动 + 对照组） |
| `0e10ce4b` | R32：报告与 9/9 判据对齐（新增 §6b） |
| `bea70c79` | R32：PIT 铺成网格（12 次全 0）+ 配对口径去重 + 报告逐位可复现 |

回滚：`git reset --hard ac752d9f`（R30 末）或 `git checkout baseline-r28-20261225`。

## 11. 下一步的可行方向（不是承诺）

按冲突优先级排序，剩下的都是「要新证据源」而不是「再调一次参数」：

1. **行业中性化**：需要 `instruments` 补行业列（当前无）。这是 IC 口径里唯一还缺的标准环节。
2. **因子库扩容**：本轮已把 762 条纳入统一口径；新增因子走查重（公式等价 / 数据依赖 / IC 相关 /
   收益相关 / 换手相关）后并入，字典条目只增不删。
3. **OOS 10× 的真实边界**：R29/R30 已证伪纯价量路线；要突破需外部数据（另类数据、分钟级），
   且必须重新做预注册与多重比较校正，不能拿新数据回头调旧判据。
