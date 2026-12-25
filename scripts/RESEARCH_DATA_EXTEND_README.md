# TSP 数据历史扩展工具（一次性研究脚本）

不改 TSP 引擎代码，仅复用项目原生服务函数（与盘后管道同一路径），
用于把历史数据扩展回数据源支持的最早日期。

## 脚本

| 脚本 | 数据 | 数据源最早 | 用法 |
|---|---|---|---|
| `research_etf_extend.py` | ETF 日K（kline_etf_daily + enriched） | 约 2012-05 | 见下 |
| `research_index_extend.py` | 指数日K（kline_index_daily + enriched） | 约 2010-01 | 见下 |

## 用法

```
# 冒烟（单标的）
backend/.venv/bin/python scripts/research_index_extend.py --symbol 000300.SH --start 2010-01-01
backend/.venv/bin/python scripts/research_etf_extend.py   --symbol 510300.SH --start 2012-01-01

# 全量
systemd-run --user --scope -p MemoryMax=8G backend/.venv/bin/python \
  scripts/research_index_extend.py --start 2010-01-01 --end 2026-11-20
```

参数：
- `--symbol` 仅补指定标的（默认全部）
- `--start` 起始日 `YYYY-MM-DD`（默认 2010-01-01）
- `--end`   截止日（默认 2026-11-20）
- `--days`  向前 N 天（与 `--start` 互斥）

## 2026-11-23 实际执行记录

| 项 | 之前 | 之后 | 写入行数 |
|---|---|---|---|
| 指数日K | 2013-03-05 起 | 2010-01-04 起（4101 天 / 599 只） | 2,139,785 |
| ETF 日K | 2025-11-11 起（250 天） | 2012-05-28 起（3520 天 / 1723 只） | 384,865(增量) |

enriched 由同步函数自动连带重建。ETF enriched 未补（用户 2026-11-23 指示忽略）。

验证：`GET /api/kline/daily?symbol=000300.SH&start_date=2010-01-04` 返回
2010-01-04 真实数据（close 3535.229，与磁盘文件逐位一致）。