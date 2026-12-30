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

## 2. 周循环（`weekly`）

- 对 `r82_search_log.jsonl` 的 **全部 100 条累计候选** 做 BH-FDR(q=0.10)（vs C00 的 OOS 日收益差 t）
- **结果：累计候选 100 → BH 拒绝 43 → 观察池 20 → 接受 2（硬上限 ≤2/周）**
  - `blend70_h30_m20_equal_s1.5`：t=2.97，holdout 2026 Calmar 1.04
  - `blend60_h20_m20_equal_s1.5`：t=2.94，holdout 2026 Calmar 0.86
- 硬上限 ≤2/周已执行（accept 截断到 2）；≤10/年未到。

## 3. 月循环（`monthly`）

- 策略池同口径重打分（holdout 2026）→ **池 2 / 保留 2 / 剔除 0**

## 4. 未做 / 缺口（如实列）

- **整手约束未实现**（预注册里写了但代码没做）→ 下一步补
- **walk-forward / purged CV / embargo 未做**（周循环只做了 holdout + 累积 BH）→ 缺口
- **与池内策略相关性检查未做**（策略池只有 2 条，下一步补）
- **Cron 未注册**：日循环目前是手动可跑；注册 cron 需要用户批准调度卡
- 只有 **1 天**的日循环数据（累计 100 候选，季度预算 2500 的 4%）

## 5. 诚实结论

工厂「三循环」的骨架跑通了（日→观察池→周→策略池→月→剔除），但接受出来的 2 条策略
**尚未经过 walk-forward / purged CV / 相关性检查**，且 holdout Calmar 只有 1.04 / 0.86
（低于 C00 的 1.33）→ **不能当「达标策略」**，只能算观察池产物。
10× 目标不变，仍是 0 命中。
