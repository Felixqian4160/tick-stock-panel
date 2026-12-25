# CLEANUP R27 — ext_data 研究残留三件套归档（2026-12-25）

## 结论

| 指标 | 清理前 | 清理后 |
|---|---|---|
| `data/ext_data` 表数 | 74 | **4** |
| `data/ext_data` 体积 | 2.0 GB | **26 MB** |
| 已注册信号 | 127 | **21** |
| 策略文件 | 911 | **858**（含生产 `custom_dyn_ic_composite`） |
| enriched warmup | 25.7 s | **4.2 s** |
| 回测可用性 | OK | **OK（逐位一致）** |
| hermes_bridge 套件 | 1244 passed | **1243 passed / 4 skipped / 0 failed** |

## 判据

**「未被信号引用」不能当唯一依据** —— 上一轮只按这个判据删表，导致所有回测报
`回测特征准备失败: 回测字段依赖未生成: ['signal_w120_...']`：引擎要求生成**全部已注册**
`signal_*` 列，表没了但信号还在注册表里，任何一个策略都启动不了（包括完全不碰 ext 的
`custom_ab_atr_neg`）。所以必须**表 + 信号 + 策略三件套同批动**。

硬保留（生产/活跃写入）：
- `dyn_ic_score` — 生产打分列 `ext_dyn_ic_score_score`
- `ext_gn_ths` / `ext_hy_ths` — `ext_pull` 每分钟在写
- `ext_auction_scan` — 盘口扫描

## 两阶段清单

| 阶段 | 内容 | 条目 | 释放 |
|---|---|---|---|
| phaseB | 不被任何信号 JSON 引用的研究表 | 27 表 | 423.0 MB |
| phaseC | 被信号引用的研究表 + 依赖信号 + 依赖策略 | 43 表 + 106 信号 + 53 策略 = 202 | 816.1 MB |
| 合计 | | 229 | **1239 MB** |

phaseC 覆盖的族：`w60_K*`、`w250_K*`、`w120_K*`、`w20_K*`、`hb_r7_*`、`hb_r20_pit_score`、
`dynic_dims4*`、`dynic_veto20`、`b_variant_score*`、`ext_regime_score`。

## 工具与可恢复性

`hermes_bridge/scripts/r27_archive.py`：

```bash
python hermes_bridge/scripts/r27_archive.py inventory      # 出清单，不动文件
python hermes_bridge/scripts/r27_archive.py apply phaseB   # 归档
python hermes_bridge/scripts/r27_archive.py restore phaseB # 还原
```

备份：`.backups/ext_cleanup_r27/{phaseB,phaseC}.json` + 同目录下的原始相对路径树（1.9 GB）。
**回滚演练已实测**：phaseB 27→31→27 表；phaseC 还原到 74 表 / 127 信号 / 911 策略，
再归档回 4 / 21 / 858。往返无残留。

## 验收证据

```
/health                     200（重启 12 s 内就绪）
enriched warmup             4.2 s（清理前 25.7 s）
strategy engine loaded      863 strategies
custom_ab_atr_neg           年化 51.34% / MDD −2.42% / 60 笔   ← 与清理前逐位一致
custom_dyn_ic_composite     年化  5.69% / MDD −17.08% / 120 笔 ← 生产策略正常
factor_values               546 列 × 17 年
uf_acad_v_bm ≡ 1/pb_latest  最大差 0.0
字段字典                    19 表 / 806 字段 PASS
hermes_bridge/tests         1243 passed / 4 skipped
```

## 附带修复（本轮发现的真实 bug，与清理无关）

`backend/app/backtest/scoring_compat.py` 的补丁版 `apply_panel_score` 参数名是 `descending`，
而上游 0.5.3 的 `backtest/strategy.py` 两处调用点已改成 `score_descending` → **每一个策略回测**
在 worker 里抛 `TypeError`，API 只回一个没有任何内容的 HTTP 500。已加别名兼容，并在
docstring 里写明原因。

## 遗留

- `data/cache/factor_columns`（15 GB）未动 —— 未验证能否安全重建，属"待确认"。
- `.backups/ext_cleanup_r27`（1.9 GB）保留，确认无需回滚后可删。
- 恢复研究能力的方式是 `restore phaseC` + `restore phaseB`，不是 git。
