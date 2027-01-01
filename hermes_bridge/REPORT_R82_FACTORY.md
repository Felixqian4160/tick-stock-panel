# R82 —— 自动策略工厂（日 / 周 / 月三循环）首轮跑通

> 预注册 `PREREG_R82_FACTORY.md` ｜ 脚本 `scripts/r82_factory.py`（daily / weekly / monthly）
> 产物：`out/r82_daily.json`、`out/r82_watch_pool.json`、`out/r82_daily_failures.jsonl`、
> `out/r82_search_log.jsonl`、`out/r82_weekly.json`、`out/r82_strategy_pool.json`、`out/r82_monthly.json`

## 1. 日循环（`daily --date 2026-12-11`）

- 搜索空间（预注册）：score × hold × m_pos × weight × sticky = 4×3×3×2×2 = 144 网格；
  按日期种子确定性抽 **100** 条（每日上限 100）
- 硬过滤：IS Calmar>0 / 部分 OOS(2025-01~2026-06) Calmar>0 / 换手≤1 / 中位 ADTV≥1e7 / 成本 0.0014 已含
- **结果：候选 100 → 过过滤 67 → 进观察池 20**（失败原因 Top：`is_calmar<=0` 33 条）
- 观察池头部（按 `mean(IS,部分OOS) Calmar`）：`blend70_h30_m20_equal_s1.0`（IS 0.13 / poos 4.72 / 换手 0.39）等

## 1b. 列口径修正（用户指出后）

- 整手可买性原本用 `close`（**复权价**，10.62）判断 → 错；应为 `raw_close`（实际价 11.81）。
  已重建 `out/_cache_raw_close.npy`（从 `factor_values.raw_close`）并改 `r82_factory.py`。
  字段字典原话：「单因子打分/回测用 close（复权）；盘口/涨跌停判断用 raw_close + prev_close」。
- `_cache_ret.npy` 由 `factor_values.close`（复权）构建 → 收益口径正确，未动。
- `_cache_amount.npy` 用 `factor_values.amount`（单位 元）→ ADTV 口径正确。

## 2. 周循环（`weekly`）

- 对 `r82_search_log.jsonl` 的 **全部 100 条累计候选** 做 BH-FDR(q=0.10)（vs C00 的 OOS 日收益差 t）
- 结果（加入 walk-forward + 相关性检查后）：**累计候选 100 → BH 拒绝 43 → 观察池 20 → 接受 0**
  - 之前「接受 2」的 `blend70_h30_m20_equal_s1.5` / `blend60_h20_m20_equal_s1.5` 被拒：
    与 C00 日收益相关 **0.933 / 0.925**（>0.7 冗余阈值），walk-forward 仅 **3/6** 年为正
    （2021..2026: `[5.23,-0.8,-0.62,0.82,6.33,0.4]` / `[3.5,-0.92,-0.69,1.06,6.28,0.54]`）
  - 周循环硬条件：holdout Calmar>0 **且** walk-forward ≥4/6 年正 **且** |corr| vs C00 <0.7
- 硬上限 ≤2/周仍生效（本轮接受 0）。

## 3. 月循环（`monthly`）

- 策略池同口径重打分（holdout 2026）→ **池 2 / 保留 2 / 剔除 0**

## 4. 未做 / 缺口（如实列）

- **整手约束未实现**（预注册里写了但代码没做）→ 下一步补
- ~~walk-forward / purged CV / embargo 未做~~ → **已补**（R82e）：周循环加 walk-forward（2021-2026 逐年，≥4/6 年正）与 purged CV（2020-2026 五折连续时间块，每折首尾各 embargo=hold 天，≥4/5 折正）
- **与池内策略相关性检查未做**（策略池只有 2 条，下一步补）
- **Cron 不注册（用户裁定 2026-12-30「不需要这种循环」）**：三循环脚本保留为**手动工具**（`r82_factory.py daily|weekly|monthly`），不做定时自动化
- 只有 **1 天**的日循环数据（累计 100 候选，季度预算 2500 的 4%）

## 4b. 累计披露（goal §5.2，常驻）

`out/r82_weekly.json` 的 `cumulative` 字段（实测）：

| 项 | 值 |
|---|---|
| 累计候选数 | 100 |
| 累计接受数 | 0 |
| 累计拒绝率 | 1.0 |
| 季度预算用量 | 100 / 2500 |
| 假阳性期望（α=0.10 × 100，理论上限） | 10.0 |

## 5. 诚实结论

工厂「三循环」的骨架跑通了（日→观察池→周→策略池→月→剔除），但接受出来的 2 条策略
**尚未经过 walk-forward / purged CV / 相关性检查**，且 holdout Calmar 只有 1.04 / 0.86
（低于 C00 的 1.33）→ **不能当「达标策略」**，只能算观察池产物。
10× 目标不变，仍是 0 命中。

## 6. wiki 五类条目（goal §5.5，R82d）

`hermes_bridge/KNOWLEDGE/` 五个文件，**21 条**条目，每条带 front-matter
（date / round / source / evidence / conclusion / scope / expiry），evidence 全部指向真实产物：

| 文件 | 条目数 | 内容 |
|---|---:|---|
| `lessons.md` | 6 | 前视滞后、blend 宇宙、date cast、raw_close、wiki 流程、5 offset |
| `failures.md` | 4 | R78 四条全负 / R79 双模式破 MDD / R81 纯价值负 / R82 接受 0 |
| `factor-sources.md` | 3 | 4 个价值红利因子 IC / V2a 弱正 / R82 观察池 |
| `source-traits.md` | 4 | close vs raw_close、daily_basic 2019 起、ICW 覆盖 3.94%、ST 时间轴 |
| `decisions.md` | 4 | 单一基线、ST 排除、工厂规则、结构性预注册 |

生成脚本 `scripts/r82_knowledge_wiki.py`（幂等）；回归测试 `tests/test_r82_knowledge_wiki.py`（3 条：
五文件存在 / 每条 7 字段 + evidence 存在 / 重生成幂等）。pytest 1664 passed / 4 skipped。
