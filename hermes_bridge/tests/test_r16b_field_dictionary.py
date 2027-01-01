"""R16B：字段字典 / 数据契约 / 策略可用性重跑 的不变量测试。"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]


def test_field_dictionary_check_passes():
    r = subprocess.run(
        [sys.executable, str(HERE / "scripts" / "r16_field_dictionary.py"), "--check"],
        cwd=str(HERE), capture_output=True, text=True,
    )
    assert r.returncode == 0, r.stdout[-800:] + r.stderr[-800:]


def test_field_dictionary_counts_and_fields():
    d = json.loads((HERE / "out" / "r16_field_dictionary.json").read_text(encoding="utf-8"))
    # 表数不硬编码 88：ext_data 表会随研究轮次增减。改为与字典自身内容一致 +
    # 与磁盘实际分区数对齐（r16_field_dictionary.py 已打印 PASS 校验）。
    assert d["counts"]["tables"] == len(d["tables"]), d["counts"]
    assert d["counts"]["fields"] == len(d["fields"]), d["counts"]
    # 不设数量下限：ext_data 表会随研究轮次与归档增减（2026-12-25 归档 70 张研究表后
    # 由 89 表/1064 字段降到 19 表/806 字段）。改为断言「磁盘上每张 ext_data 表都在
    # 字典里」，这才是真正的不变量。
    on_disk = {p.name for p in (HERE.parent / "data" / "ext_data").iterdir() if p.is_dir()}
    in_dict = {k.split("/", 1)[1] for k in d["tables"] if k.startswith("ext_data/")}
    assert on_disk == in_dict, {"missing": sorted(on_disk - in_dict), "stale": sorted(in_dict - on_disk)}
    req = ["table", "column", "dtype", "unit", "adjust_basis", "source_layer", "definition",
           "formula_if_derived", "lookback", "causal", "missing_semantics", "aliases",
           "audit_status", "version"]
    for f in d["fields"]:
        for k in req:
            assert k in f, (f.get("table"), f.get("column"), k)


def test_factor_dictionary_legacy_mapping():
    d = json.loads((HERE / "out" / "r16_factor_dictionary.json").read_text(encoding="utf-8"))
    leg = d["legacy_2010_2018"]
    assert len(leg["mapping_uf_mid_to_mid"]) == 95
    assert leg["n_old_uf_mid"] == 95 and leg["n_new_mid_cols"] == 101


def test_strategy_rerun_unchanged():
    d = json.loads((HERE / "out" / "r16_strategy_rerun.json").read_text(encoding="utf-8"))
    t = d["tsp_trunc"]["cases"]["trunc"]
    assert abs(t["delta"]["annual_return"]) < 0.005
    assert t["delta"]["max_drawdown"] == 0.0
    assert t["delta"]["calmar"] == 0.0
    assert d["simulator_oos"]["identical"] is True


def test_panel_coverage_feasible():
    d = json.loads((HERE / "out" / "r16_panel_coverage.json").read_text(encoding="utf-8"))
    assert d["verdict"]["feasible_to_compute_248_for_2010_2018"] is True
    assert d["verdict"]["n_defs_computable"] == 992


def test_schema_union_scans_every_partition(tmp_path):
    """_schema_or_none 必须扫全部分区，不能只抽样首/末分区。

    反例（真实踩过）：原实现只取 files[:2] + files[-2:]。当「末两个分区」都不带
    某个漂移列（如 quote_ts）时，并集就丢掉了这列，于是 --check 把「字典里多了一列」
    报成 FAIL —— 事实上那列在中间的分区里一直存在。
    这里构造 5 个分区、只有中间那个带 extra 列，断言并集能看见它。
    """
    import importlib.util

    import polars as pl
    import pytest

    spec = importlib.util.spec_from_file_location(
        "_r16_fd", HERE / "scripts" / "r16_field_dictionary.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    for i in range(5):
        d = tmp_path / f"date=2026-12-0{i + 1}"
        d.mkdir(parents=True)
        df = pl.DataFrame({"symbol": ["000001.SZ"], "close": [1.0]})
        if i == 2:  # 只有中间分区带漂移列
            df = df.with_columns(pl.lit(1).alias("quote_ts"))
        df.write_parquet(d / "part.parquet")

    monkey = pytest.MonkeyPatch()
    monkey.setattr(mod, "PROJECT", tmp_path)
    try:
        cols, nvar = mod._schema_or_none("date=*/part.parquet")
    finally:
        monkey.undo()
    assert "quote_ts" in cols, f"抽样漏掉了中间分区的漂移列：{sorted(cols)}"
    assert nvar > 0, "schema 漂移计数应大于 0"
