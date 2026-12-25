"""回归测试：例行扩展数据刷新不得清空扩展帧缓存（I26）。

事故（2026-12-25，服务不可用）：
  `invalidate_ext_caches(keep_strategy_cache=True)` 无条件清空整个 `_frame_cache`。
  `ext_pull` 每隔几分钟就写一次扩展表并走这条路径，于是「扩展表写入 + 多批
  计算」场景下每一批都要重读全部扩展表：

      单批 (200 只 × 210 日) attach_ext_columns = 197 s
      74 张扩展表 × 约 27 个 symbol 批 ≈ 5400 s

  实测后果：启动期 enriched warmup 从 14.3 s 恶化到 3416 s（57 分钟），
  13 个 polars 线程占满 CPU，FastAPI 事件循环被堵死，`/health` 连续 10 s 超时
  （curl 返回 000），6 个 MCP 集成测试假失败。

根因性质：整表清空是**多余**的 —— 两条读取路径本来就按 (分区名, mtime_ns, size)
签名校验，已落盘的新值下次读取会自动重读。

不变量 I26：
  1. 例行刷新 (keep_strategy_cache=True) 后，扩展帧缓存必须仍然命中；
  2. 但已被写入的表下次读取必须返回新值（签名校验保证正确性，不靠清空）；
  3. 手动变更 (keep_strategy_cache=False) 仍必须全清。
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

pl = pytest.importorskip("polars")


def _write_cfg(root: Path, cid: str, mode: str = "timeseries") -> None:
    d = root / "ext_data" / cid
    d.mkdir(parents=True, exist_ok=True)
    (d / "config.json").write_text(json.dumps({
        "id": cid, "label": cid, "mode": mode,
        "fields": [{"name": "score", "dtype": "float", "label": "分"}],
        "symbol_map": {}, "code_map": {}, "market_level": False,
    }), encoding="utf-8")


def _write_day(root: Path, cid: str, day: str, value: float) -> None:
    d = root / "ext_data" / cid / "timeseries" / f"date={day}"
    d.mkdir(parents=True, exist_ok=True)
    pl.DataFrame({
        "symbol": ["000001.SZ"], "score": [value],
    }).write_parquet(d / "part.parquet")


def _load(root: Path, cid: str):
    from app.factors import ext_factors

    cfgs = {c.id: c for c in ext_factors._load_configs(root)}
    return cfgs[cid]


def _frame(root: Path, cid: str) -> pl.DataFrame:
    from app.factors import ext_factors

    cfg = _load(root, cid)
    return ext_factors._timeseries_frame(root, cfg, list(cfg.fields))


def _col(cid: str) -> str:
    from app.factors.ext_factors import ext_column_name

    return ext_column_name(cid, "score")


def test_routine_refresh_keeps_frame_cache(tmp_path):
    from app.factors import ext_factors

    ext_factors.invalidate_ext_caches(tmp_path, keep_strategy_cache=False)
    _write_cfg(tmp_path, "cfg_a")
    _write_day(tmp_path, "cfg_a", "2026-01-05", 1.0)

    first = _frame(tmp_path, "cfg_a")
    assert first.height == 1
    key = (str(tmp_path), "cfg_a", "timeseries", None)
    assert key in ext_factors._frame_cache, "首次读取后应写入帧缓存"

    # 例行刷新（定时拉取路径）
    ext_factors.invalidate_ext_caches(tmp_path, keep_strategy_cache=True)
    assert key in ext_factors._frame_cache, (
        "例行刷新清空了帧缓存 → 多批计算会反复重读全部扩展表（I26-1）"
    )


def test_signature_still_detects_new_data_after_routine_refresh(tmp_path):
    """缓存保留不等于读到旧值：写入新值后必须自动重读。"""
    from app.factors import ext_factors

    ext_factors.invalidate_ext_caches(tmp_path, keep_strategy_cache=False)
    _write_cfg(tmp_path, "cfg_b")
    _write_day(tmp_path, "cfg_b", "2026-01-05", 1.0)
    assert float(_frame(tmp_path, "cfg_b")[_col("cfg_b")][0]) == 1.0

    _write_day(tmp_path, "cfg_b", "2026-01-05", 9.0)  # 原地改写
    ext_factors.invalidate_ext_caches(tmp_path, keep_strategy_cache=True)
    got = float(_frame(tmp_path, "cfg_b")[_col("cfg_b")][0])
    assert got == 9.0, f"缓存未按签名失效，读到旧值 {got}（I26-2）"


def test_manual_change_still_clears_frame_cache(tmp_path):
    from app.factors import ext_factors

    ext_factors.invalidate_ext_caches(tmp_path, keep_strategy_cache=False)
    _write_cfg(tmp_path, "cfg_c")
    _write_day(tmp_path, "cfg_c", "2026-01-05", 1.0)
    _frame(tmp_path, "cfg_c")
    key = (str(tmp_path), "cfg_c", "timeseries", None)
    assert key in ext_factors._frame_cache

    ext_factors.invalidate_ext_caches(tmp_path, keep_strategy_cache=False)
    assert key not in ext_factors._frame_cache, "手动变更必须全清帧缓存（I26-3）"


def test_other_tables_stay_cached_when_one_is_written(tmp_path):
    """写一张表不得让其它表的缓存失效（否则批处理仍会整体退化）。"""
    from app.factors import ext_factors

    ext_factors.invalidate_ext_caches(tmp_path, keep_strategy_cache=False)
    for cid in ("cfg_x", "cfg_y"):
        _write_cfg(tmp_path, cid)
        _write_day(tmp_path, cid, "2026-01-05", 1.0)
    _frame(tmp_path, "cfg_x")
    _frame(tmp_path, "cfg_y")

    _write_day(tmp_path, "cfg_x", "2026-01-06", 2.0)
    ext_factors.invalidate_ext_caches(tmp_path, keep_strategy_cache=True)

    assert (str(tmp_path), "cfg_x", "timeseries", None) in ext_factors._frame_cache
    assert (str(tmp_path), "cfg_y", "timeseries", None) in ext_factors._frame_cache
