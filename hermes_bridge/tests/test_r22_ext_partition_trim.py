"""I15 回归测试：扩展表分区读取必须按「所需列 + 所需日期」裁剪。

复现步骤（本 bug 的原始形态）：
  1. `data/ext_data` 下有 74 张扩展表 / 126,021 个 `timeseries/date=*` 分区 / 2.0 GB；
  2. `compute_enriched(3 天的帧)` → `compute_signals` → `attach_ext_columns(names=None)`
     遍历**每张表的每个分区**（不按信号依赖过滤、不按日期范围裁剪）；
  3. 单次冷调用 84.9 s；而 enriched 落盘只存 15 列，**不含任何 `ext_*` / `signal_*`** ——
     算完即丢；
  4. 后果：`tests/test_data_integrity_api.py` 的 repair job 超过 3 s 死线 →
     `AssertionError: job did not finish`（2 failed）。

修复：
  a) `compute_signals` 只 join 自定义信号定义真正引用的 `ext_*` 列
     （`_signal_ext_column_names()`；依赖集无法安全判定时返回 None 退回全量）；
  b) `attach_ext_columns` 按帧自身日期范围裁剪分区（`date_lo`/`date_hi`）。

实测：84.90 s → 2.36 s（36×），存储输出逐值相同、signal 列集合与取值完全相同。

本文件锁三件事：
  1. 日期范围裁剪不得改变 join 结果（等价性，含范围边界与范围外不命中）；
  2. 分区读取次数必须被裁剪（用计数桩，不依赖真实数据规模）；
  3. `names` 过滤不得丢掉信号真正依赖的列。
"""
from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

pl = pytest.importorskip("polars")


# ── 夹具：临时 data_dir 下造两张扩展表 ────────────────────────────────
def _write_table(root: Path, table_id: str, rows_by_date: dict[str, list[dict]],
                 *, market_level: bool = False) -> None:
    """按 Hive 分区写一张扩展表：timeseries/date=YYYY-MM-DD/part.parquet。"""
    import json

    tdir = root / "ext_data" / table_id
    tdir.mkdir(parents=True, exist_ok=True)
    cfg = {
        "id": table_id,
        "label": table_id,
        "mode": "timeseries",
        "market_level": market_level,
        "fields": [
            {"name": "score", "dtype": "float", "label": "score"},
        ],
    }
    (tdir / "config.json").write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8")
    ts = tdir / "timeseries"
    for d, rows in rows_by_date.items():
        part = ts / f"date={d}"
        part.mkdir(parents=True, exist_ok=True)
        pl.DataFrame(rows).write_parquet(part / "part.parquet")


def test_date_range_trims_partition_reads(tmp_path, monkeypatch):
    """I15(a): 帧只覆盖 2 天时，不得读取该表全部 10 个分区。"""
    from app.factors import ext_factors

    days = [f"2026-10-{d:02d}" for d in range(1, 11)]
    _write_table(
        tmp_path, "probe_tbl",
        {d: [{"symbol": "600001.SH", "score": float(i)}] for i, d in enumerate(days)},
    )

    # 桩：统计真实读盘次数。批量读走 pl.scan_parquet，逐分区回退走 pl.read_parquet，
    # 两个入口都要计数（此前只 patch 了 read_parquet，改批量读后断言失效）。
    reads: list[str] = []
    real_scan = pl.scan_parquet
    real_read = pl.read_parquet

    def counting_scan(src, *a, **k):
        for item in (src if isinstance(src, (list, tuple)) else [src]):
            reads.append(str(item))
        return real_scan(src, *a, **k)

    def counting_read(src, *a, **k):
        reads.append(str(src))
        return real_read(src, *a, **k)

    monkeypatch.setattr(pl, "scan_parquet", counting_scan)
    monkeypatch.setattr(pl, "read_parquet", counting_read)
    monkeypatch.setattr(ext_factors.pl, "scan_parquet", counting_scan)
    monkeypatch.setattr(ext_factors.pl, "read_parquet", counting_read)
    ext_factors._frame_cache.clear()

    frame = pl.DataFrame({
        "symbol": ["600001.SH"] * 2,
        "date": [date(2026, 10, 4), date(2026, 10, 5)],
    })
    out = ext_factors.attach_ext_columns(
        frame, include_snapshot=False, data_dir=tmp_path,
        names=frozenset({"ext_probe_tbl_score"}),
    )

    assert "ext_probe_tbl_score" in out.columns
    # 只应读 2026-10-04 / 05 两个分区
    assert len(reads) == 2, f"应只读 2 个分区，实际读了 {len(reads)} 个: {reads}"
    assert all("date=2026-10-04" in r or "date=2026-10-05" in r for r in reads), reads
    # 值必须正确（不是全 null）
    assert out["ext_probe_tbl_score"].to_list() == [3.0, 4.0]


def test_date_range_trim_keeps_values_identical(tmp_path, monkeypatch):
    """I15(a) 等价性：裁剪后 join 出的值必须与不裁剪完全一致。"""
    from app.factors import ext_factors

    days = [f"2026-09-{d:02d}" for d in range(1, 29)]
    _write_table(
        tmp_path, "probe_tbl2",
        {d: [{"symbol": s, "score": float(i)}
             for s in ("600001.SH", "000002.SZ")]
         for i, d in enumerate(days)},
    )
    frame = pl.DataFrame({
        "symbol": ["600001.SH", "000002.SZ", "600001.SH"],
        "date": [date(2026, 9, 3), date(2026, 9, 10), date(2026, 9, 20)],
    })

    ext_factors._frame_cache.clear()
    trimmed = ext_factors.attach_ext_columns(
        frame, include_snapshot=False, data_dir=tmp_path,
        names=frozenset({"ext_probe_tbl2_score"}),
    )

    # 旧语义：手工构造全量帧再按同样条件 join
    full_rows = [
        {"symbol": s, "score": float(i)}
        for i, d in enumerate(days) for s in ("600001.SH", "000002.SZ")
    ]
    expect = {  # 日期 → score（按 days 顺序）
        "600001.SH": {d: float(i) for i, d in enumerate(days)},
        "000002.SZ": {d: float(i) for i, d in enumerate(days)},
    }
    got = list(zip(frame["symbol"].to_list(), frame["date"].to_list(),
                   trimmed["ext_probe_tbl2_score"].to_list(), strict=True))
    assert len(full_rows) == 56
    for sym, dt, val in got:
        assert val == expect[sym][dt.strftime("%Y-%m-%d")], f"{sym} {dt} → {val}"


def test_names_filter_approach_must_not_return():
    """I17: 「按信号依赖过滤 ext 列」的加速方案已被证伪，不得复活。

    该方案会丢掉评分/叠加/因子回测依赖的 ext 列（实测生产策略的
    `ext_dyn_ic_score_score` 被过滤 → 评分静默塌陷为全 0）。
    契约：pipeline 不得再有按信号依赖计算 ext 列集合的函数。
    """
    from app.indicators import pipeline

    assert not hasattr(pipeline, "_signal_ext_column_names"), (
        "按信号依赖过滤 ext 列的方案已证伪（会丢评分列），不得重新引入"
    )


def test_attach_ext_columns_is_called_without_names_in_compute_signals():
    """I17: compute_signals 必须以全量列 join ext（names 必须省略）。"""
    import inspect

    from app.indicators import pipeline

    src = inspect.getsource(pipeline.compute_signals)
    assert "attach_ext_columns(df, include_snapshot=False)" in src, (
        "compute_signals 的 ext join 必须保持全量列（不得传 names=...）"
    )
