# ROUND R99 — 回填两列全空因子（GAP-T7）+ 复核 freshness

## 1. GAP-T7 已修：两列全空因子回填

- **现象**：`uf_idio20` / `uf_gith_resmom_6m` 在 `factor_values` 里**全为 null**（2019–2026 实测 non-null 0.0）。
- **根因**：两列公式是「多语句 + 嵌套窗口」（`over("date")` 套 `over("symbol")`），TSP 因子引擎对其**静默返回全 null**（定义文件 description 自己也写着曾试改分步物化仍未生效）。
- **修法**：`scripts/r99_fill_null_factors.py` 按**定义文件公式原样**用 polars 计算（跨年暖机：y-1 + y），回填 17 年；备份 `.backups/r99_null_factors/`；其它 550 列 hash 校验不变。
- **结果**：2025 年 `uf_idio20` 非空 192,456 / 194,097；`uf_gith_resmom_6m` 183,660。

### 回填后的 IC（eval_v1 重跑，2304 行）

| 因子 | train 2020-24 | oos 2025-26 | holdout 2026 |
|---|---|---|---|
| `uf_idio20` | −0.0876 | −0.0657 | −0.0929 |
| `uf_gith_resmom_6m` | +0.0090 | −0.0255 | −0.0165 |

（`uf_idio20` 三段为负 → 方向稳定；**单因子 IC 正 ≠ 策略有效**，未做策略层。）

## 2. freshness 现状：7/9（两项都是判定/时点问题，不是数据错）

| check | 证据 | 判定 |
|---|---|---|
| 2 除权面板最新日期 | `adj_factor_max=2026-12-31`，`expect=2026-12-30` | **时点错位**：adj 有今天(12-31)的行，kline_daily 最新完整日仍是 12-30（`expect=raw[-1]`） |
| 5 因子面板结构 | `uf=440`，`all_null=[]` | **阈值过期**：检查写 `len(uf) > 500`，实际 440 列（`all_null` 已为空） |

## 3. 新发现：上游缺陷会持续复现

- 日常管道重跑后，**12-30 的 4 行 + 12-31 的 2 行 `date` 又变回 null**（R98 回填被覆盖）——
  因为 `_align_adj_factor_frame` 丢列的上游缺陷仍在，每天新同步的除权事件行都会再产生 null date。
- 本轮再跑一次 `r98_fix_adj_date.py` 把 6 个 null 补回（date null→0）。
- **根治需上游改 `kline_sync._align_adj_factor_frame`**（本轮未改 backend）。

## 4. 未做

- 未改 `verify_panel_freshness.py` 的阈值（避免「改判据制造通过」），只如实报告。
- 未做策略层验证；未跑 10×（**本轮未重测**，R86 上限证据仍为最近有效上界）。
