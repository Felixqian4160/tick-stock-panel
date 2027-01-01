# R32 残留物清理清单（2026-12-26）

> 口径来自 goal 的【残留物清理】：清理前先出清单，逐项标 保留 / 删除 / 待确认，
> 写路径、类型、大小、理由；删除用可恢复方式；必须保留数据快照、基线结果、复现证据、测试、文档、锁文件、版本历史。
>
> 本次只执行**已归档**的那一项（可逆），其余两项标为 待确认，等人工裁定。

## 已执行：归档（可逆）

| 路径 | 类型 | 大小 | 处置 | 理由 |
|---|---|---:|---|---|
| `hermes_bridge/out/_probe_old*.parquet/json` | 探针产物 | 10.0 KB | **归档** | 旧实现计时探针（R31「为什么不可用」的实测依据），结论已写进 `REPORT_R32_VERIFICATION.md` §5，产物本身无消费者 |
| `hermes_bridge/out/_probe_old_10/50.*` | 探针产物 | 7.9 KB | **归档** | 同上 |
| `hermes_bridge/out/_probe_new_50.*` | 探针产物 | 4.7 KB | **归档** | 向量化版对拍探针，结论已落报告 |
| `hermes_bridge/out/_dbg.*` | 调试产物 | 13.6 KB | **归档** | 排查 `DuplicateError: close` 时的中间产物 |
| `hermes_bridge/out/_smoke_eval.*` | 冒烟产物 | 13.1 KB | **归档** | 冒烟测试输出，已被全量 `factor_eval_v1` 取代 |

- 合计 **14 个文件 / 53,652 字节**，移至 `.backups/probe_r31_20261226/`（14 个文件，92 KB 含目录开销）
- **回滚命令**：`mv .backups/probe_r31_20261226/* hermes_bridge/out/`
- 引用检查：`grep -rlE '_probe_old|_probe_new_50|_dbg\.|_smoke_eval'` 在 `scripts/ tests/ backend/app backend/tests` 下**无命中**，确认无消费者

## 保留（不动）

| 路径 | 类型 | 大小 | 理由 |
|---|---|---:|---|
| `hermes_bridge/out/_score_*.npy` 等 **46 个** | 分数矩阵缓存 | **804.8 MB** | 被 `hermes_bridge/tests/test_r9_invariants.py`、`test_r11_*` 等直接读取；删了测试会红 |
| `hermes_bridge/out/factor_eval_v1.{parquet,compute_log.parquet,meta.json}` | 本轮评估产物 | 208 KB | 八项验收的证据，登记在 `EVAL_ARTIFACT_MANIFEST.json` |
| `.backups/fv_backup_pre_fin_20261225/` | 数据快照备份 | **9.0 GB** | 财务因子并入前的 538 列逐位对照基线（RESULT.md 引用），属「数据快照 + 复现证据」 |
| `.backups/ext_cleanup_r27/` | 归档 | 1.9 GB | R27 清理的可恢复归档，保留回滚能力 |
| `git` 历史 / `baseline-r28-20261225` tag | 版本控制 | — | 回滚点 |
| `hermes_bridge/out/r16_*.json`、`r17_corr_merge.json`、`r19_fixed.json` | 字典链路产物 | ~1 MB | `rebuild_dict_chain.sh` 的输入/输出，删了链路会断 |

## 待确认（需人工裁定，本次不动）

| 路径 | 类型 | 大小 | 建议 | 风险 |
|---|---|---:|---|---|
| `hermes_bridge/out/_score_*.npy` 中**未被源码引用**的 **25 个** | 旧轮次分数矩阵 | **520.4 MB** | 倾向归档 | 其中 `_score_icw_w20_L120/L60`、`_score_icw_w250/w60`、`_score_icw_w20_ext_bs`、`_score_icw_w20_r29embed` 等被 `RESULT.md` / `ASSUMPTIONS.md` 当作**历史结论的证据**引用。删掉后那些报告的 IC/回测数字无法原样复现，只能重算（需重跑评估链路） |
| `hermes_bridge/out/_tv_ohlcv.npz` | TradingView OHLCV 缓存 | **58.3 MB** | 倾向保留 | 网络可重拉，但重拉受出口带宽限制；作为 R15 的输入快照留着更省事 |
| `hermes_bridge/out/_cache_ret_pre_r17.npy` / `_score_icw_w20k10/k15/k35/k40.npy` 等 | 旧参数扫描缓存 | 含在上面的 520.4 MB 内 | 倾向归档 | 与上面同一批，扫描结论已写进 REPORT_R13/R20 |
| `hermes_bridge/out/__pycache__/` | 字节码 | 12 KB | 可删 | 可再生 |
| `hermes_bridge/out/_bench_*.py`（3 个） | 临时压测脚本 | 1.4 KB | 可删 | 一次性压测，无消费者 |
| `backend/_diag_start.py` | 一次性诊断脚本 | 223 B | 已归档→`.backups/cleanup_r32/`（sha 7ae0aff9…，2026-12-28） | 内容为「启动 uvicorn 并在 60s 后 dump 卡点栈」；`grep -rn _diag_start` 在 scripts/tests/backend/md/json 下**零命中**，`git log --all` 显示**从未入库**，无任何报告引用 |

## 不清理（明确不在范围）

- `data/`（41 GB 数据快照，gitignore 但不可再生）
- `.venv` / `backend/.venv`（环境）
- `registry/*.bak_*`（已有约定纳入版本控制，作为字段演化历史）

## 验证

清理（归档）后已复跑：

```
pytest hermes_bridge/tests -q  →  1302 passed, 4 skipped
curl -s http://127.0.0.1:3018/health  →  {"status":"ok","version":"0.5.3"}
```

指标未退化（测试数与清理前一致）。

## 空间小结

| 项 | 数值 |
|---|---:|
| 本次实际释放 | **53,652 字节**（0.05 MB） |
| `out/` 当前总量 | 7.6 GB |
| 待确认项可释放上限 | **约 520 MB**（若人工同意归档那 25 个旧分数矩阵） |

> 说明：本轮清理**不追求节省空间**。goal 的冲突优先级里「清理量」排在最后，
> 而「复现证据」排在最前——25 个旧分数矩阵正是历史结论的证据，故只标待确认、不擅自删。
