# 总结报告 — R47~R52 闭环 + 18 项验收包

> 分支 `feature/r28-build-optimize` · HEAD `751c2e16`
> 机器判据 `scripts/r32_acceptance_check.py`（30 项，非零退出即失败）
> 本报告不含时钟字段；所有数字取自本轮工具实测输出。

**验收状态：30/30 PASS · 测试 1527 passed / 5 skipped · wiki 106 源 md · 核心 LOC 135,535（未改 TSP 核心一行）**

---

## 一、本轮完成（6 项验收包 + 汇总）

| 轮次 | 验收项 | 做法 | 实测证据 |
|---|---|---|---|
| R47 | 15 闭环模拟交易 | TSP paper 引擎跑一轮「预测→买入→监测→卖出」 | 9 买 9 卖全成交，+10.89%，回合 9，FIFO 持有 29 天 |
| R48 | 14 每日同步 | 只 `git fetch` 不合并 | 上游 `56a0b785`，behind 0，契约测试 rc=0，日志 3 条 |
| R49 | 13 前端集成 | TSP Page Pack v1，零依赖单文件 ES 模块 | camofox 实测 5 页签渲染，605 因子 / 1,108,853.28 / 55.56% / −2.60% |
| R50 | 16 实时监控 | Hermes Cron 门控层，只读阈值 | 自检 OK；1 个 info 事件（账户空仓 13 日，核对为真实） |
| R51 | 17 Hermes 数据源 | 预注册 source_authority + failover | 3 源全 ok，failover 0，许可齐，明文 Key 泄露 0 |
| R52 | 18 搜索日志+多重比较 | 聚合 12 轮 120 条尝试 | **全局 BH 校正后 0 条显著**，假阳性期望 6.0 条 |

**18 项汇总**：`ACCEPTANCE_18_ITEMS_CURRENT.md`（每项本轮产物 + 实测数字，不跨轮引用充数）。

---

## 二、最严重的问题：判据本身会骗人

㉗ 判据**曾输出「服务不可达（分项未验证）」却判 PASS**，而同一次运行 ① 明确报 `status=ok`。

三条根因链（逐层剥开才对）：

1. 用**扩展 id** `hb.research` 拼 URL → 后端白名单只允许字母数字下划线 → **HTTP 400**
2. 宽 `except` 把 400 吞成「服务不可达」
3. 判定写成 `served_ok is not False` → **None（未验证）也算通过**

这比功能 bug 严重，因为它让「没验证」看起来像「验证过了」。

**修复三处**：区分两种 id（扩展 id `hb.research` / 存储 id `hb_research`）；异常分支显式置
`served_ok = enabled_ok = False`；判定改 `and served_ok and enabled_ok`。

修复后 ㉗ 输出真实证据：`ext_id=hb.research store_id=hb_research id一致=True / 分发sha=True /
已启用=True label=研究线数据 path=/hb-research`。

| bug | 现象 | 根因 | 测试 |
|---|---|---|---|
| B1 | 时间锁 dry-run 报 FATAL，机制其实正常 | `check()` 返回「是否放行」按「是否拒绝」用 | `test_L1_timelock_accepts_past_rejects_future` |
| B2 | `read_daily_bar` 参数类型错 | 第 4 参是 `str`，传了 `date` 对象 | `test_L4_fill_price_near_raw_open` |
| B3 | 传 `days=1` 全判「无收盘价」 | TSP 参数下界 10（422） | `test_L4_fill_price_near_raw_open` |
| B4 | lint 报 `SyntaxError` | `kvBox` 重复声明 | `test_F7_bundle_parses_as_esm` |
| B5 | 胜率显示 5556.0% | `win_rate` 已是百分数，又过 ×100 | `test_F3_paper_stats_units_are_percent` |
| B6 | 回撤显示 260.00% | `max_drawdown` 是正数幅值且已是百分数 | `test_F3_paper_stats_units_are_percent` |
| B7 | 误报「命中 llm」 | 整份源码 grep 命中文档串「不调 LLM」 | `test_M1_no_llm_client` |
| **B8** | **未验证被当通过** | 见上 | `test_F8_store_id_url_works_extension_id_url_400` / `test_F9_acceptance_check_fails_on_unverifiable` |
| B9 | `NameError: winre` | 批量替换 `_re.`→`re.` 误伤已有变量 `win_re` | 由 30 项全跑覆盖 |

---

## 三、关键数字

| 项 | 值 |
|---|---|
| 基线 C00 OOS | CAGR 7.93% / MDD −6.0210% / Sharpe 0.949 / **Calmar 1.3297** |
| 目标 | **OOS Calmar ≥ 13.30**（1.3297 × 10） |
| 最高候选 | **2.2175**（R44 · H08_buyback_boost）→ **差 6.0×** |
| 尝试总数 | 12 轮 / **120 条** |
| 命中 10× 目标 | **0** |
| MDD 不劣化通过 | **69 / 120** |
| 两者同时满足 | **0** |
| 全局 BH(q=0.10) 显著 | **0 条** |
| 闭环模拟账户 | `acc_r47loop`，1,000,000 → **1,108,853.28（+10.89%）**，HS300 同期 +1.29% |
| 回测对拍 | 回测 +14.98% vs paper +10.89% → 暴露 71.44% 已解释，**残差 +0.18pp** |
| 时间不可逆 | 合法接受 1 / 拒绝 0；构造越界 → **被拒**（`out/r47_timelock_rejects.jsonl`） |
| 前端分发 | `hb_research` 21,382 B，sha256 与上传逐位一致，enabled=true |

---

## 四、必须如实说的未达标

| 未达标 | 距离 | 性质 |
|---|---|---|
| **收益 10×** | 最高 OOS Calmar **2.2175** vs 目标 **13.30** → **差 6.0×** | **目标冲突非未努力**：MDD 不劣化硬约束下，R46 实测达标需 Sharpe 9.71，实测 max 1.390 |
| 全局 BH 校正后 0 条显著 | 120 条全落 1.30–2.22 窄带 | 正确性体现，不把假阳性当成果 |
| 分钟级数据 | 路径阻塞 | akshare 6 次 `ConnectionError` + TSP `sync_minute` 403 权限 |
| Hermes Cron 未接入 | 手动可跑 | **边界冲突**：cron `script` 必须在 `~/.hermes/profiles/buffett/scripts/`，超出「只改本项目目录」 |
| 前端「回测指标」页签 | 取不到数据 | 宿主 api 未暴露 backtest runs 端点 |
| 前端分组收益 | 未展示 | 需计算型 backtest，与「页面只读」冲突 |
| LOC 软目标 | 135,535 | 本轮不改 TSP 核心，与「不删测试/文档」冲突时不强制 |

**不降目标**，已预注册扩展路径：分钟级数据 / 另类数据 / 预注册新判据。

---

## 五、需要你定的一件事

**cron 边界冲突** —— 是否允许我在 `~/.hermes/profiles/buffett/scripts/` 放两行启动器
（R48 每日同步、R50 监控门控）？放行后这两项才能从「可手动跑」变成「真自动化」。
**我没越界写入**，启动器命令已写进各轮 `ACCEPTANCE_PACKAGE_R48.md §11` 与 `R50 §11`。
你说不行就保持现状。

---

## 六、复现

```bash
cd /media/felix/f/quant/tsp/tick-stock-panel/hermes_bridge
export TICK_HEAVY_MIN_AVAILABLE_BYTES=0

# 机器判据（30 项，非零退出即失败）
../backend/.venv/bin/python scripts/r32_acceptance_check.py

# 全量测试
../backend/.venv/bin/python -m pytest tests -q      # 1527 passed / 5 skipped

# 各轮产物重生成
../backend/.venv/bin/python scripts/r47_paper_loop.py --submit --account acc_r47loop
../backend/.venv/bin/python scripts/r48_daily_sync.py
../backend/.venv/bin/python scripts/r50_monitor_gate.py --self-test
../backend/.venv/bin/python scripts/r51_datasource_ledger.py
../backend/.venv/bin/python scripts/r52_search_log.py
```

---

## 一句话结论

**18 项验收包全部有本轮产物、判据 30/30 通过；收益 10× 目标未达成（差 6.0×）且已给出证据与
不降目标的扩展路径；过程中修掉 9 个 bug，其中 B8（未验证当通过）属最严重一类，已用两条
测试永久锁死。**
