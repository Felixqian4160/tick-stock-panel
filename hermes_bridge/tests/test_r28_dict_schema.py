# ruff: noqa: N814
"""R28 字典 schema 契约测试（对应审计缺口 A1/A2/A3/A5、B11/B13）。

这些用例锁的是**结构性不变量**，不是快照数字：
- 每张表都必须有 frequency 与 dedup_key（新增表若漏登记会直接失败）；
- dedup_key 必须真的唯一（对真实 parquet 用 unique().height 验证）；
- 因子条目必须能解析出 panel_column，218 条 tv_* 必须显式 in_panel=false。
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

pl = pytest.importorskip("polars")

HERE = Path(__file__).resolve().parents[1]
FIELD = HERE / "registry" / "field_definitions.json"
FACTOR = HERE / "registry" / "factor_definitions.json"
PROJECT = HERE.parent

# 非因子列（时间戳 / 市场收益），不应有因子统计
ID_LIKE = {"quote_ts", "mkt_ret_1d", "symbol", "date"}


@pytest.fixture(scope="module")
def field_dict() -> dict:
    return json.loads(FIELD.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def factor_dict() -> dict:
    return json.loads(FACTOR.read_text(encoding="utf-8"))


def test_field_dict_has_timezone(field_dict):
    """A2：全局时区必须显式声明，不能靠读者猜。"""
    assert field_dict.get("timezone") == "Asia/Shanghai"


def test_every_table_has_frequency_and_dedup_key(field_dict):
    """A1/A3：19 张表逐张必须有 frequency + dedup_key，漏登记直接失败。"""
    tables = field_dict["tables"]
    assert len(tables) >= 10
    for name, meta in tables.items():
        assert meta.get("frequency"), f"{name} 缺 frequency"
        dk = meta.get("dedup_key")
        assert isinstance(dk, list) and dk, f"{name} 缺 dedup_key"


def test_quote_ts_declares_epoch_unit(field_dict):
    """A2：quote_ts 是 epoch 毫秒，字典必须写清楚单位与时区。"""
    hit = 0
    for meta in field_dict["tables"].values():
        col = meta["columns"].get("quote_ts")
        if col:
            hit += 1
            assert col.get("epoch_unit") == "ms", col
            assert col.get("timezone") == "Asia/Shanghai", col
    assert hit > 0, "没有任何表含 quote_ts，用例失效"


def test_dedup_key_is_actually_unique(field_dict):
    """A3 的验收核心：去重键必须真唯一，不能只是写进字典。

    对真实 parquet 断言 unique().height == height。只读 2023 年面板，
    避免全量扫描。
    """
    p = PROJECT / "data" / "factor_values" / "2023.parquet"
    if not p.is_file():
        pytest.skip("缺少 factor_values 快照")
    key = field_dict["tables"]["factor_values"]["dedup_key"]
    df = pl.read_parquet(p, columns=key)
    assert df.unique().height == df.height, (
        f"{key} 不唯一: {df.height - df.unique().height} 行重复")


def test_factor_entries_schema_keys(factor_dict):
    """A5/B11/B13：条目级 schema、频率、复权口径、面板列解析必须齐备。"""
    entries = factor_dict["factors"]
    assert entries
    for e in entries:
        assert e.get("schema") == "tsp.factor.v2", e["id"]
        assert e.get("frequency") == "1d", e["id"]
        assert e.get("adjust_basis"), e["id"]
        assert "in_panel" in e, e["id"]
        assert "panel_column" in e, e["id"]
        # 一致性：in_panel 与 panel_column 必须互相印证
        assert e["in_panel"] == (e["panel_column"] is not None), e["id"]
        assert (e.get("panel_table") == "factor_values") == e["in_panel"], e["id"]


def test_tv_factors_marked_not_in_panel(factor_dict):
    """B11：218 条 tv_* 在面板里没有列，必须显式标 in_panel=false。

    否则「762 条定义」会被误读成 762 个可评估因子。
    """
    entries = factor_dict["factors"]
    tv = [e for e in entries if e["id"].startswith("tv_")]
    assert len(tv) > 0
    bad = [e["id"] for e in tv if e["in_panel"]]
    assert not bad, f"tv 因子不该命中面板列: {bad[:5]}"


def test_panel_column_really_exists_in_panel(factor_dict):
    """A5 的反向校验：字典说命中的面板列，必须真在面板 schema 里。"""
    p = PROJECT / "data" / "factor_values" / "2023.parquet"
    if not p.is_file():
        pytest.skip("缺少 factor_values 快照")
    cols = set(pl.scan_parquet(p).collect_schema().names())
    claimed = {e["panel_column"] for e in factor_dict["factors"] if e["in_panel"]}
    missing = sorted(claimed - cols)
    assert not missing, f"字典声称的面板列不存在: {missing[:5]}"


def test_oos_bound_by_panel_column_not_id(factor_dict):
    """A4 绑定口径回归：base 因子 id 是 std_xxx、面板列是 xxx。

    只按 id 查统计表会漏掉全部 base 因子（实测 429 → 537，差 108 条）。
    判据：in_panel 但没绑上 oos 的条目，必须能在统计脚本的「跳过清单」里
    找到（即列本身全 NaN / 有效观测不足），不能有来历不明的缺失。
    """
    entries = factor_dict["factors"]
    in_panel = [e for e in entries if e["in_panel"]]
    assert in_panel
    meta_p = HERE / "out" / "factor_oos_stats.meta.json"
    skipped: set[str] = set()
    if meta_p.is_file():
        meta = json.loads(meta_p.read_text(encoding="utf-8"))
        for lst in (meta.get("skipped_no_stats") or {}).values():
            skipped |= set(lst)
    missing = [e["panel_column"] for e in in_panel if not e.get("oos")]
    unexplained = [c for c in missing if c not in skipped and c not in ID_LIKE]
    assert not unexplained, f"in_panel 但既无 oos 也不在跳过清单: {unexplained[:5]}"
    # 覆盖率下界：绝大多数面板列都必须有统计
    assert len(in_panel) - len(missing) >= 0.95 * len(in_panel), (
        f"oos 覆盖过低: {len(in_panel) - len(missing)}/{len(in_panel)}")


def test_audit_status_three_tiers_consistent(factor_dict):
    """B7 三档必须与 evidence 自洽，不允许无证据却标「值级审计」。"""
    entries = factor_dict["factors"]
    tiers = {e["audit_status"] for e in entries}
    assert tiers <= {"未审计", "静态审计", "值级审计"}, tiers
    assert len(tiers) >= 2, "全部同一档 = 没有区分度（B7 要解决的正是这个）"
    for e in entries:
        ev = e.get("evidence") or {}
        st = ev.get("static") or {}
        va = ev.get("value") or {}
        if e["audit_status"] == "值级审计":
            assert st.get("has_description") and st.get("formula_present") and st.get("col_ref_ok"), e["id"]
            assert va.get("in_oos_stats") and not va.get("lookahead_suspect"), e["id"]
        elif e["audit_status"] == "静态审计":
            assert st.get("has_description") and st.get("formula_present"), e["id"]
            assert not (va.get("in_oos_stats") and not va.get("lookahead_suspect")), e["id"]
        else:
            assert not (st.get("has_description") and st.get("formula_present") and st.get("col_ref_ok")), e["id"]


def test_oos_stats_parquet_has_required_columns():
    """A4 产物列契约：缺列会让下游静默算出 None。"""
    p = HERE / "out" / "factor_oos_stats.parquet"
    if not p.is_file():
        pytest.skip("尚未生成 factor_oos_stats.parquet")
    cols = set(pl.read_parquet_schema(p))
    need = {"factor", "window", "n_dates", "ic_mean", "ic_std", "ic_ir", "ic_pos",
            "ls_mean", "ls_t", "turnover_proxy", "cover_rate"}
    assert need <= cols, sorted(need - cols)


def test_b6_bare_column_refs_are_extracted(factor_dict):
    """B6 回归：DSL 裸列名（rank(open)）也必须解析出 data_source。

    修前只认 ctx.col("x")，导致 209 条 uf 因子 data_source 为空。
    剩余为空只允许是「公式引用了不存在的列」这一类，不能是解析器漏抓。
    """
    entries = factor_dict["factors"]
    uf = [e for e in entries if e["kind"] == "uf"]
    assert uf
    empty = [e for e in uf if not e.get("data_source")]
    assert len(empty) < 0.05 * len(uf), f"data_source 空的比例过高: {len(empty)}/{len(uf)}"
    for e in empty:
        # 这些必须是公式里引用了面板不存在的列（否则就是解析器漏抓）
        assert not e["evidence"]["static"]["col_ref_ok"], e["id"]


def test_b8_schema_version_and_factor_version_separated(factor_dict):
    """B8 回归：schema_version（文档格式版本）与 factor_version（因子版本）不能混用。"""
    for e in factor_dict["factors"]:
        assert e.get("schema_version") == "r16b.1", e["id"]
        assert "factor_version" in e, e["id"]


def test_b5_definition_quality_declared(factor_dict):
    """B5 回归：自动生成的模板定义必须标 definition_quality=auto_from_formula。

    不允许「把模板文本冒充人工描述」。
    """
    for e in factor_dict["factors"]:
        assert e.get("definition_quality") in {"manual", "auto_from_formula"}, e["id"]
        if e["definition_quality"] == "auto_from_formula":
            assert not e["evidence"]["static"]["has_description"], e["id"]


def test_b10_pit_precision_matches_measured_reality(field_dict):
    """B10 回归：shares 的 announce_date == period_end（100%），必须标成 period_end 近似。

    这条防止有人把「披露日」当成真实可得日做 point-in-time 对齐。
    """
    t = field_dict["tables"]
    for name, meta in t.items():
        if not name.startswith("financials_"):
            continue
        assert meta.get("pit_precision") in {
            "period_end(近似，非真实披露日)", "announce_date(真实披露日)", "unknown"
        }, (name, meta.get("pit_precision"))
    if "financials_shares" in t:
        assert "period_end" in t["financials_shares"]["pit_precision"]


def test_a8_source_reads_preferences_not_hardcoded(field_dict):
    """A8 回归：来源必须来自 preferences.json，且每张表都要有 source。"""
    for name, meta in field_dict["tables"].items():
        src = meta.get("source")
        assert isinstance(src, dict) and src.get("vendor"), name


def test_a7_derived_columns_have_inputs(field_dict):
    """A7 回归：有公式的派生列必须有 inputs，且 inputs 不能指向自身。"""
    checked = 0
    for name, meta in field_dict["tables"].items():
        for col, m in meta["columns"].items():
            fml = m.get("formula_if_derived") or ""
            if not fml:
                continue
            checked += 1
            assert "inputs" in m, (name, col)
            # base 因子的公式写法是 pointer（factor_values[ma5]），不算自引用；
            # 真正的计算型公式里引用自身才是错。
            if not fml.startswith("factor_values["):
                assert col not in (m.get("inputs") or []), (name, col, "自引用")
    assert checked > 100, f"带公式的列太少，用例可能失效: {checked}"


def test_b9_all_null_columns_marked_not_deleted(field_dict):
    """B9 回归：全空列必须标「不可用」，且**不许删**（用户禁止删字段）。

    实测 8 个全空字段：quote_ts ×3、uf_gith_resmom_6m、uf_idio20、
    instruments.limit_up/limit_down（设计如此）、operating_cash_to_revenue。
    """
    nulls = []
    for name, meta in field_dict["tables"].items():
        for col, m in meta["columns"].items():
            if m.get("null_rate") is not None and m["null_rate"] >= 1.0:
                nulls.append((name, col))
                assert "不可用" in m["audit_status"], (name, col, m["audit_status"])
    assert nulls, "没有检测到任何全空列，用例可能失效"
    # 字段必须还在（没被删）
    cols = {c for v in field_dict["tables"].values() for c in v["columns"]}
    assert "quote_ts" in cols
    assert "limit_up" in cols and "limit_down" in cols


def test_b12_dup_notes_derived_from_measurement():
    """B12 回归：等价清单必须带实测差值，不能是手写的「同源公式」口号。"""
    d = json.loads((HERE / "out" / "r16_factor_dictionary.json").read_text(encoding="utf-8"))
    notes = d.get("duplicates_as_alias") or []
    assert notes
    measured = [x for x in notes if "max_abs_diff" in (x.get("note") or "")]
    assert measured, "没有任何条目带实测差值"


def test_a8_ext_tables_also_declare_inputs_and_real_path(field_dict):
    """A8 回归：ext_data 表与主表同口径 —— 派生列必须有 inputs，且路径按真实 mode 写。

    事故：字段字典生成器把 ext_data/* 表单独分支处理，漏了 A7 的 inputs 步骤，
    于是 ext 表里任何带全局公式的列（如 turnover_rate）都没有 inputs。
    同时该分支把快照表（mode=snapshot，落 part.parquet）的路径一律写成
    timeseries/date=*/part.parquet —— 「表在哪」这条元数据直接说错。
    """
    import json as _json
    from pathlib import Path as _P

    ext = {k: v for k, v in field_dict["tables"].items() if k.startswith("ext_data/")}
    assert ext, "字典里没有 ext_data 表"
    data = _P(__file__).resolve().parents[2] / "data"
    checked_inputs = 0
    for name, meta in ext.items():
        for col, m in meta["columns"].items():
            fml = m.get("formula_if_derived") or ""
            if not fml:
                continue
            checked_inputs += 1
            assert "inputs" in m, (name, col, "ext 表派生列缺 inputs")
            if not fml.startswith("factor_values["):
                assert col not in (m.get("inputs") or []), (name, col, "自引用")
        # 路径必须与磁盘真实布局一致
        tid = name[len("ext_data/"):]
        cfg = data / "ext_data" / tid / "config.json"
        if cfg.is_file():
            mode = _json.loads(cfg.read_text(encoding="utf-8")).get("mode")
            if mode == "snapshot":
                assert meta["path"].endswith("/part.parquet"), (name, meta["path"])
                assert "timeseries/date=" not in meta["path"], (name, meta["path"])
            elif mode == "timeseries":
                assert "timeseries/date=" in meta["path"], (name, meta["path"])
    assert checked_inputs > 0, "没有检查到任何 ext 派生列，用例可能失效"
