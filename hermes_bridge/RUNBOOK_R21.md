# RUNBOOK_R21 — TSP 策略目标落地 & 自动更新操作手册

> 面向：钱先生日常使用 ｜ 依据：R21 实测（2026-12-22）
> 所有命令在 `/media/felix/f/quant/tsp/tick-stock-panel/hermes_bridge` 下执行。

---

## 0. 一句话结论

TSP 的 15:35 主管道**只管行情**（kline/enriched/regime），**不管因子面板和打分**。
所以「自动更新」必须补一条日更脚本：`scripts/r21_daily_refresh.py`。

---

## 1. 四层结构（TSP 里各层的更新状态）

| 层 | 数据 | 谁更新 | 状态 |
|---|---|---|---|
| L1 行情 | `data/kline_daily/` | 15:35 主管道 | ✅ 自动 |
| L2 复权+指标 | `data/kline_daily_enriched/` | 15:35 主管道 | ✅ 自动（新版已含） |
| L3 因子面板 | `data/yearly/` + `data/factor_values/` | **无人** | ❌ 不自动 |
| L4 策略打分 | `data/ext_data/hb_r20_pit_score/` | **无人** | ❌ 不自动 |

**主管道阶段实测**：`init → sync_instruments → resolve_universe → sync_daily → sync_adj → sync_index → sync_etf → compute_regime → compute_mainline → paper_settle → refresh_views → done`
`factor_values_build|rebuild_latest_year|rebuild_enriched` 在 `daily_pipeline.py` 中 **0 命中**。

---

## 2. 每个交易日怎么做（手工，约 12 分钟）

```bash
cd /media/felix/f/quant/tsp/tick-stock-panel/hermes_bridge

# ① 体检：单位 + 新鲜度（不写盘，秒级）
../backend/.venv/bin/python scripts/r21_daily_refresh.py --check

# ② 更新：补数 → enriched → 因子面板（约 12 分钟）
../backend/.venv/bin/python scripts/r21_daily_refresh.py --run
```

`--run` 内部顺序：
1. 单位守卫（不合格直接退出码 3，**不写任何数据**）
2. `POST /api/kline/repair_daily`（补最近 7 天缺口）
3. 单位复检
4. `POST /api/kline/rebuild_enriched`
5. `rebuild_latest_year()`（当前年因子面板）
6. 输出新鲜度对比

退出码：`0` 成功 / `3` 单位不合格 / `4` 数据未同步

---

## 3. 挂 systemd timer（因子面板日更）

**为什么必须用外部 timer**（B 项调研结论，已查证）：
`run_now()` 阶段序列里**没有** `yearly`/`factor_values`；`rebuild_latest_year`
在 `backend/app/` 中只被自己引用，**无 API 端点、无调度器注册、无 hook 机制**，
`start_scheduler()` 是硬编码 `add_job` 列表。不改源码就只能外部挂。

unit 文件已备好在 `hermes_bridge/systemd/`，**你执行一条命令即可安装**：

```bash
cd /media/felix/f/quant/tsp/tick-stock-panel/hermes_bridge/systemd
bash install.sh
```

安装后：
- `tsp-factor-refresh.timer`：工作日 **16:00** 触发（主管道 15:35 启动约 12 分钟，
  脚本内部还有 `wait_pipeline_idle` 兜底，跑不完就继续等）
- 日志：`tail -f hermes_bridge/out/r21_refresh.log`
- 手动跑一次：`systemctl --user start tsp-factor-refresh.service`
- 卸载：`bash install.sh --uninstall`

**脚本内部顺序**：等主管道空闲 → 单位守卫 → `repair_daily` → 单位复检 →
`rebuild_enriched` → `rebuild_latest_year` → 输出新鲜度。退出码 `0` 成功 /
`3` 单位不合格 / `4` 数据未同步。

> 旧的 cron 方案仍可用（若你偏好 crontab）：
> ```cron
> 0 16 * * 1-5 cd /media/felix/f/quant/tsp/tick-stock-panel/hermes_bridge && ../backend/.venv/bin/python scripts/r21_daily_refresh.py --run >> out/r21_cron.log 2>&1
> ```

---

## 4. 每天拿选股排名

```bash
curl -s -X POST http://127.0.0.1:3018/api/screener/run_preset \
  -H 'Content-Type: application/json' -d '{"preset_id":"<你的策略id>"}'
```

按 `rank` 升序买入，`rank` 靠前优先。**不设持仓上限**（memory：60 只是自然甜点）。

---

## 5. 出问题怎么办

### 5.1 数据没更新到 T
```bash
# 看主管道 job 状态
curl -s http://127.0.0.1:3018/api/pipeline/jobs | python3 -m json.tool | head -40
```
- `sync_daily` 失败 → 看错误是否 `No module named 'tushare'` → provider 配置错
- `sync_adj` 失败且报 `column 'ex_factor' is duplicate` → adj provider 被设成 tushare → 改回 fuyao

### 5.2 单位被污染（ratio≈100）
```bash
# 扫描（只审计）
../backend/.venv/bin/python scripts/r21_clean_hand_volume.py --scan 2026-12-01 2026-12-22
# 清理（自动备份到 data/_archive/r21_hand_volume_cleanup/）
../backend/.venv/bin/python scripts/r21_clean_hand_volume.py --date 2026-12-18 --apply
```

### 5.3 provider 正确配置（**必须**是这个组合）
```bash
curl -s http://127.0.0.1:3018/api/settings/preferences/data-providers
```
期望：
```json
{"daily_data_provider":"tushare","adj_factor_provider":"fuyao",
 "realtime_data_provider":"tickflow","financial_data_provider":"tushare",
 "minute_data_provider":"tickflow"}
```

**为什么必须这样**（R21 实测）：

| provider | daily volume 单位 | adj_factor |
|---|---|---|
| `tushare` | ✅ 股（做了 `vol_hand*100`） | ❌ 报 `ex_factor is duplicate` |
| `fuyao` | ❌ 手（做了 `floor(v/100)`，方向错） | ✅ 正常（schema 规范） |
| `tickflow` | ❌ 手 | 无此能力 |

→ **daily 用 tushare，adj 用 fuyao**。任何把 daily 设成 fuyao/tickflow 的操作都会污染数据。

---

## 6. 每周做什么

```bash
# 因子池自动更新（build_auto_pool 目前无调用方，需手工）
cd /media/felix/f/quant/tsp/tick-stock-panel
backend/.venv/bin/python -c "
import sys; sys.path.insert(0,'backend')
from app.services.factor_pool_auto import build_auto_pool
print(build_auto_pool())
"
```

---

## 7. 验收自检

```bash
cd /media/felix/f/quant/tsp/tick-stock-panel/hermes_bridge
bash bin/verify                    # 全量验收（约 15 分钟）
../backend/.venv/bin/python -m pytest tests -q   # 单跑测试（约 10 秒）
```

R21 终态：**209 PASS / 0 FAIL / 1 SKIPED**，pytest **1179 passed / 3 skipped**，ruff 全过。

---

## 8. 单位契约（唯一判别式）

```
ratio = amount / (volume × close)
  ≈ 1.0   → volume 单位是「股」（正确，契约要求）
  ≈ 100   → volume 单位是「手」（污染）
```

字段契约真源：`backend/app/field_contract.py`
- `volume` = 股
- `vol_hand` = 手
- `amount` = 元
- `turnover_rate` = 百分比（5.0 = 5%）
