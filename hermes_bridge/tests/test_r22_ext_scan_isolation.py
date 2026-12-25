"""R22 回归测试 (I15): compute_enriched 的耗时不得依赖生产 data/ 的规模。

复现步骤（这条 bug 的实测证据）：
  `tests/test_data_integrity_api.py` 的 app_env fixture 没有 monkeypatch
  `settings.data_dir`，于是 compute_enriched → compute_signals →
  ext_factors.attach_ext_columns(include_snapshot=False) 用 `_resolve_dir(None)`
  回落到 **生产目录** `settings.data_dir`，扫描全部 74 张 ext 表 / 126,021 个分区
  / 2.0 GB，单次约 **46 s**；repair 任务因此超过测试的 3 s 死线
  → `AssertionError: job did not finish`（2 failed）。
  把 settings.data_dir 指到空目录后，同一调用 **0.048 s**。

  纯 HEAD 工作树因不含 `data/` 目录而通过 —— 所以这是**测试隔离缺陷**，
  不是某次代码改动引入的回归；但它同时暴露了生产侧的真实性能特征：
  compute_enriched 的成本随 `data/ext_data` 的表数 × 分区数增长。

本测试锁两件事：
  1. 隔离 data_dir 后，compute_enriched 必须足够快（< 2 s），
     即它**不得**读取生产 ext_data；
  2. 上述隔离是通过 monkeypatch settings.data_dir 达成的，
     任何让 compute_enriched 重新回落生产目录的改动都会让本测试超时失败。
"""
from __future__ import annotations

import time
from datetime import date
from pathlib import Path

import pytest

pl = pytest.importorskip("polars")


def _tiny_frame():
    return pl.DataFrame({
        "symbol": ["600001.SH"] * 3,
        "date": [date(2026, 10, 27), date(2026, 10, 28), date(2026, 10, 29)],
        "open": [10.0] * 3,
        "high": [11.0] * 3,
        "low": [9.0] * 3,
        "close": [10.0] * 3,
        "volume": [100.0] * 3,
        "amount": [100000.0] * 3,
    })


def _tiny_instruments():
    return pl.DataFrame({
        "symbol": ["600001.SH"],
        "float_shares": [1_000_000.0],
        "total_shares": [2_000_000.0],
        "name": ["x"],
        "limit_up": [11.0],
        "limit_down": [9.0],
    })


def test_compute_enriched_does_not_read_production_ext_data(tmp_path, monkeypatch):
    """I15: 隔离 data_dir 后 compute_enriched 不得扫描生产 ext_data。"""
    from app.config import settings
    from app.factors import ext_factors
    from app.indicators import pipeline

    # 关键：把 data_dir 指到空目录。生产目录里有 74 张 ext 表 / 12.6 万分区，
    # 一旦回落过去单次就是几十秒。
    monkeypatch.setattr(settings, "data_dir", tmp_path)
    # 顺带清掉进程内 ext 帧缓存，保证本次确实重新解析目录
    ext_factors._frame_cache.clear()

    t0 = time.monotonic()
    out = pipeline.compute_enriched(
        _tiny_frame(),
        factors=pl.DataFrame(),
        instruments=_tiny_instruments(),
        historical_shares=pl.DataFrame(),
    )
    elapsed = time.monotonic() - t0

    assert out.height == 3
    assert "turnover_rate" in out.columns
    # 生产目录下同一调用约 46 s；隔离后应远小于 2 s。
    assert elapsed < 2.0, (
        f"compute_enriched 在隔离 data_dir 下耗时 {elapsed:.2f}s —— 疑似回落到了"
        " 生产 data/ext_data（74 张表 / 126,021 个分区）"
    )


def test_turnover_rate_is_percent_not_ten_thousandths(tmp_path, monkeypatch):
    """回归：turnover_rate 是百分比口径（5.0 = 5%），不是万分比。

    volume 契约是「股」、float_shares 也是「股」→ turnover = volume/float*100。
    历史 bug 写成 volume*10000/float，放大 100 倍。
    用真实数据独立复核过：enriched 的 turnover_rate 中位 1.5476%，
    volume/float_shares*100 中位 1.5464%，比值中位 1.0。
    """
    from app.config import settings
    from app.factors import ext_factors
    from app.indicators import pipeline

    monkeypatch.setattr(settings, "data_dir", tmp_path)
    ext_factors._frame_cache.clear()

    out = pipeline.compute_enriched(
        _tiny_frame(),
        factors=pl.DataFrame(),
        instruments=_tiny_instruments(),
        historical_shares=pl.DataFrame(),
    )
    # volume=100 股, float_shares=1,000,000 股 → 100/1e6*100 = 0.01 %
    got = out["turnover_rate"].to_list()
    assert all(g is not None for g in got), got
    assert all(abs(g - 0.01) < 1e-9 for g in got), (
        f"turnover_rate 应为 0.01(%)（volume=100 股 / float=1e6 股），实际 {got}；"
        "若得到 1.0 说明用了 ×10000 的万分比公式"
    )
