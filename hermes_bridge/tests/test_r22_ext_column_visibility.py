"""回归测试：扩展表列注入的**列可见性语义**（I17/I18）。

来源：一次性能优化（`compute_signals` 只 join「信号定义引用的 ext 列」）被独立审计
判为不等价，真实数据上可复现。本文件把审计发现的三条反例固化成测试。

反例 1（最严重）：`names` 过滤丢掉评分/叠加/因子回测需要的 ext 列
  `compute_signals` 的输出帧被下游复用：策略评分（`SCORING={"ext_x_score":1.0}`）、
  叠加条件、因子回测都从这一帧取 ext 列。这些列**不在**信号定义依赖集里。
  实测：生产策略的 `ext_dyn_ic_score_score` 被过滤掉 → `apply_panel_score` 对取不到值
  的因子静默剔除 → 评分全 0（min=0 max=0），回测选股完全改变且无告警。
  修复：`compute_signals` 保持 `names=None`（全量列）。

反例 2：日期裁剪把「列存在但全 null」变成「列不存在」
  74 张 ext 表中 70 张起始于 2019-01-02，而 enriched 从 2010-01-04 开始。
  按帧日期范围裁剪后，2019 年前的窗口区间内无分区 → 旧代码返回空 DataFrame →
  `attach_ext_columns` 直接 `continue` → 列根本不 join。
  实测 2018 年窗口：新代码 0 个 ext 列 / 旧代码 119 个，103 个 signal_* 消失 →
  下游 required-column 校验硬失败。
  修复：区间内无分区时返回「有列、零行」的空帧，left join 仍产出全 null 列。

反例 3：缓存键不含请求列集合 → 窄调用污染宽调用
  `_timeseries_frame` 的缓存键若只有 (root, cfg.id, 模式, date_lo, date_hi)，
  窄调用（`names=frozenset({"ext_tbl_a"})`）先写缓存，随后的宽调用（`names=None`）
  在同一区间命中窄帧 → `ext_tbl_b` 静默丢失。
  修复：缓存键加入 `tuple(sorted(字段名))`。
"""
from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

pl = pytest.importorskip("polars")


def _write_table(root: Path, table_id: str, rows_by_date: dict[str, list[dict]]) -> None:
    import json

    tdir = root / "ext_data" / table_id
    (tdir / "timeseries").mkdir(parents=True, exist_ok=True)
    (tdir / "config.json").write_text(
        json.dumps(
            {
                "id": table_id,
                "label": table_id,
                "mode": "timeseries",
                "market_level": False,
                "fields": [
                    {"name": "score", "dtype": "float", "label": "score"},
                ],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    for d, rows in rows_by_date.items():
        part = tdir / "timeseries" / f"date={d}"
        part.mkdir(parents=True, exist_ok=True)
        pl.DataFrame(rows).write_parquet(part / "part.parquet")


# ── 反例 2：区间内无分区时必须「有列、全 null」 ─────────────────────────
def test_no_partition_in_range_keeps_columns_as_null(tmp_path):
    """日期范围内没有分区时，列仍须存在（值全 null），不能整列消失。"""
    from app.factors import ext_factors

    _write_table(
        tmp_path, "later_tbl",
        {"2020-01-02": [{"symbol": "600001.SH", "score": 1.0}]},
    )
    ext_factors._frame_cache.clear()

    # 帧在 2010 年 —— 该表此时还没有任何数据
    frame = pl.DataFrame({
        "symbol": ["600001.SH"],
        "date": [date(2010, 1, 4)],
    })
    out = ext_factors.attach_ext_columns(frame, include_snapshot=False, data_dir=tmp_path)

    assert "ext_later_tbl_score" in out.columns, "列必须存在（旧语义：列存在、值 null）"
    assert out["ext_later_tbl_score"].null_count() == out.height


def test_no_partition_range_does_not_change_row_count(tmp_path):
    """零行空帧 join 后不得改变行数。"""
    from app.factors import ext_factors

    _write_table(
        tmp_path, "later_tbl",
        {"2020-01-02": [{"symbol": "600001.SH", "score": 1.0}]},
    )
    ext_factors._frame_cache.clear()

    frame = pl.DataFrame({
        "symbol": ["600001.SH", "000002.SZ", "600001.SH"],
        "date": [date(2010, 1, 4)] * 3,
    })
    out = ext_factors.attach_ext_columns(frame, include_snapshot=False, data_dir=tmp_path)
    assert out.height == 3


# ── 反例 3：缓存键必须含列集合 ────────────────────────────────────────
def test_narrow_then_wide_call_does_not_lose_columns(tmp_path):
    """窄调用（指定 1 列）之后，同区间的宽调用（names=None）必须拿到全部列。"""
    from app.factors import ext_factors

    days = {"2026-10-05": [{"symbol": "600001.SH", "score": 1.0}]}
    _write_table(tmp_path, "tbl_a", days)
    _write_table(tmp_path, "tbl_b", days)
    ext_factors._frame_cache.clear()

    frame = pl.DataFrame({"symbol": ["600001.SH"], "date": [date(2026, 10, 5)]})

    narrow = ext_factors.attach_ext_columns(
        frame, include_snapshot=False, data_dir=tmp_path,
        names=frozenset({"ext_tbl_a_score"}),
    )
    assert "ext_tbl_a_score" in narrow.columns

    wide = ext_factors.attach_ext_columns(frame, include_snapshot=False, data_dir=tmp_path)
    assert "ext_tbl_a_score" in wide.columns
    assert "ext_tbl_b_score" in wide.columns, (
        "宽调用命中了窄调用的缓存帧 → ext_tbl_b 被静默丢弃"
    )


# ── 缓存复用语义：超集安全、子集不安全 ─────────────────────────────
def test_wide_then_narrow_call_reuses_frame(tmp_path):
    """宽区间请求后，窄区间请求必须命中同一份帧（只读一次盘）。

    全量重建按 symbol 分批，各批覆盖的日期段不同（新上市股起始更晚）。
    若缓存按日期范围分键，同一张表会被重复读 3 次 —— 实测让端到端
    从 42 s 退化到 214 s。修复后按「区间覆盖」复用。
    """
    from app.factors import ext_factors

    days = {f"2026-10-{d:02d}": [{"symbol": "600001.SH", "score": float(d)}] for d in range(1, 11)}
    _write_table(tmp_path, "cov_tbl", days)
    ext_factors._frame_cache.clear()

    wide = pl.DataFrame({
        "symbol": ["600001.SH"] * 10,
        "date": [date(2026, 10, d) for d in range(1, 11)],
    })
    out_wide = ext_factors.attach_ext_columns(wide, include_snapshot=False, data_dir=tmp_path)
    assert out_wide["ext_cov_tbl_score"].to_list() == [float(d) for d in range(1, 11)]

    # 窄区间（10-04..10-05）→ 必须复用上面那份帧，值仍正确
    narrow = pl.DataFrame({
        "symbol": ["600001.SH"] * 2,
        "date": [date(2026, 10, 4), date(2026, 10, 5)],
    })
    out_narrow = ext_factors.attach_ext_columns(narrow, include_snapshot=False, data_dir=tmp_path)
    assert out_narrow["ext_cov_tbl_score"].to_list() == [4.0, 5.0]
    # 一张表只该有一条缓存（不是按区间分键）
    tbl_keys = [k for k in ext_factors._frame_cache if k[1] == "cov_tbl"]
    assert len(tbl_keys) == 1, f"按区间分键了，实际 {len(tbl_keys)} 条"


def test_narrow_then_wide_call_reads_more(tmp_path):
    """窄区间请求后，宽区间请求**不得**复用窄帧（子集不安全），必须补读。"""
    from app.factors import ext_factors

    days = {f"2026-10-{d:02d}": [{"symbol": "600001.SH", "score": float(d)}] for d in range(1, 11)}
    _write_table(tmp_path, "cov_tbl", days)
    ext_factors._frame_cache.clear()

    narrow = pl.DataFrame({
        "symbol": ["600001.SH"] * 2,
        "date": [date(2026, 10, 4), date(2026, 10, 5)],
    })
    ext_factors.attach_ext_columns(narrow, include_snapshot=False, data_dir=tmp_path)

    wide = pl.DataFrame({
        "symbol": ["600001.SH"] * 10,
        "date": [date(2026, 10, d) for d in range(1, 11)],
    })
    out = ext_factors.attach_ext_columns(wide, include_snapshot=False, data_dir=tmp_path)
    # 若误复用窄帧，10-01/10-10 会是 null
    assert out["ext_cov_tbl_score"].to_list() == [float(d) for d in range(1, 11)], (
        "宽请求复用了窄帧 → 区间外的值缺失"
    )


# ── 反例 1：compute_signals 不得按信号依赖过滤 ext 列 ─────────────────
def test_compute_signals_keeps_ext_columns_for_scoring():
    """compute_signals 的 ext join 必须是全量列 —— 下游评分/叠加/因子回测都依赖它。

    断言方式：`compute_signals` 调用 `attach_ext_columns` 时 `names` 必须为 None。
    这是行为契约的静态锁；配合 `test_ext_factors.py` 的真实路径测试。
    """
    import inspect

    from app.indicators import pipeline

    src = inspect.getsource(pipeline.compute_signals)
    assert "attach_ext_columns(df, include_snapshot=False)" in src, (
        "compute_signals 的 ext join 被加了列过滤；"
        "评分列 (如 ext_dyn_ic_score_score) 会因此静默丢失"
    )
    assert "names=" not in src.split("attach_ext_columns")[1].split(")")[0], (
        "compute_signals 不得向 attach_ext_columns 传 names"
    )
