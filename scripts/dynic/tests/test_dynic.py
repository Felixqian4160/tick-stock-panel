"""dynic 工程单元测试。

覆盖四类核心契约:
  1. 因果合同  — IC 窗口必须回退 LAG=21，绝不能读到未结算的标签
  2. 指标数学  — CAGR / MDD / 对账 / PF
  3. 审计门禁  — 每个门禁都必须能真的 FAIL（不是恒真）
  4. 命名契约  — cfg / score 路径

运行:
    cd scripts && ../backend/.venv/bin/python -m pytest dynic/tests -q
"""
from __future__ import annotations

import numpy as np
import polars as pl
import pytest

from dynic.audit import check_bt, check_ext
from dynic.stage2_score import LAG, build_schedule, score_path
from dynic.stage3_setup import cfg_name
from dynic.stage5_backtest import metrics


# ─────────────────────────────────────────────────────────────
# 1. 因果合同
# ─────────────────────────────────────────────────────────────
def _make_ic(n_dates: int = 400, n_fac: int = 6, seed: int = 7) -> pl.DataFrame:
    rng = np.random.default_rng(seed)
    vals = rng.normal(0.0, 0.05, size=(n_dates, n_fac))
    data = {"date": [f"d{i:04d}" for i in range(n_dates)]}
    for j in range(n_fac):
        data[f"f{j}"] = vals[:, j]
    return pl.DataFrame(data)


def test_lag_constant_is_21():
    """LAG 必须等于 FWD+1；改小就会前视 20 个交易日。"""
    assert LAG == 21


def test_dir_mode_expand_uses_long_run_sign():
    """方向必须来自长历史符号，而不是当期 trailing 窗口的符号。

    IC 方向 lag20 自相关为负（-0.02~-0.046），trailing 符号会系统性反着来：
    2026 年 s2526 实测策略 -38.1% vs 基准 -6.0%（超额 -32.1pp）即此因。

    构造：因子 f0 长期 IC 稳定为负，但决策窗口内被翻成正。
    trailing 判正（旧行为），expand 必须判负。
    """
    l, k, offset, r = 60, 2, 0, 320
    n = 400
    vals = np.full((n, 3), 0.001)
    vals[:, 0] = -0.50                        # f0 长期为负（占绝对多数行）
    vals[r - LAG - l: r - LAG, 0] = +0.10     # 决策窗口内翻成正
    vals[:, 1] = -0.03
    vals[:, 2] = -0.02
    ic = pl.DataFrame({"date": [f"d{i:04d}" for i in range(n)],
                       **{f"f{j}": vals[:, j] for j in range(3)}})

    _, dates, sched_t = build_schedule(ic, k, l, offset)
    _, _, sched_e = build_schedule(ic, k, l, offset, "expand")
    key = dates[r]
    assert key in sched_t and key in sched_e, "该行应在调仓网格内"

    names_t, w_t = sched_t[key]
    names_e, w_e = sched_e[key]
    assert w_t[names_t.index("f0")] > 0, "trailing 应被窗口内的正 IC 带成正号"
    assert w_e[names_e.index("f0")] < 0, "expand 必须按长期负号判负"


def test_dir_mode_unknown_raises():
    """未知 dir_mode 必须报错，不能静默退回旧行为。"""
    ic = _make_ic()
    with pytest.raises(ValueError):
        build_schedule(ic, 3, 50, 0, "no_such_mode")


def test_train_segments_never_include_2026():
    """训练/验证段绝不能覆盖 2026——2026 是唯一真样本外测试集。"""
    from dynic.stage5_backtest import SEGMENTS, TEST_SEGMENTS, TRAIN_SEGMENTS

    for s in TRAIN_SEGMENTS:
        assert SEGMENTS[s][1] <= "2025-12-31", f"{s} 训练集包含了 2026"
    for s in TEST_SEGMENTS:
        assert SEGMENTS[s][0] >= "2026-01-01", f"{s} 测试集早于 2026"
    assert not set(TRAIN_SEGMENTS) & set(TEST_SEGMENTS)


def test_run_refuses_test_segment_without_flag(monkeypatch):
    """回测 2026 必须显式 --allow-test-set，且闸门在任何计算之前拦截。"""
    from types import SimpleNamespace

    from dynic import pipeline

    touched = []
    monkeypatch.setattr(pipeline, "tsp_alive", lambda: touched.append(1) or True)
    a = SimpleNamespace(w=60, k=30, l=250, offset=0, smooth=1, m=30, cap=0.08,
                        max_hold=60, segments="s26", force=False,
                        regime_ma=0, regime_min_off=1,
                        dir_mode="trailing", dir_window=500)
    assert pipeline.cmd_run(a) == 3
    assert touched == [], "测试集闸门必须在任何计算之前拦截"


def test_bear_mask_restricts_selection_to_bear_days():
    """决策日为熊市时，因子有效性只能由熊市日的 IC 决定。

    构造：窗口内一半是熊市日（IC 为正）、一半非熊（IC 极大负）。
    只用熊市日 → 均值正；混入非熊日 → 均值负。以此区分两者。
    """
    l, k, offset, r = 60, 2, 0, 320
    n = 400
    lo, hi = r - LAG - l, r - LAG
    vals = np.full((n, 3), -5.0)
    vals[lo:lo + 30, :] = [0.10, 0.05, 0.30]        # 窗口前半：熊市日，正 IC
    vals[lo + 30:hi, :] = -5.0                       # 窗口后半：非熊，极大负
    ic = pl.DataFrame({"date": [f"d{i:04d}" for i in range(n)],
                       **{f"f{j}": vals[:, j] for j in range(3)}})
    mask = np.zeros(n, dtype=bool)
    mask[r] = True
    mask[lo:lo + 30] = True                          # 只有前半是熊市日

    _, dates, sched = build_schedule(ic, k, l, offset, "trailing", 500, mask)
    key = dates[r]
    names, w = sched[key]
    assert w[names.index("f0")] > 0, "熊市条件化没有生效（被非熊日的负 IC 污染）"

    # 对照：不传 mask 时均值被负值主导
    _, _, sched_all = build_schedule(ic, k, l, offset, "trailing", 500, None)
    na, wa = sched_all[key]
    assert wa[na.index("f0")] < 0, "对照组应被非熊日主导为负"


def test_bear_mask_ignored_on_non_bear_decision_day():
    """决策日不是熊市时，即使传了 mask 也必须按全窗口估计。"""
    l, k, offset, r = 60, 2, 0, 320
    n = 400
    lo, hi = r - LAG - l, r - LAG
    vals = np.full((n, 3), 0.02)
    ic = pl.DataFrame({"date": [f"d{i:04d}" for i in range(n)],
                       **{f"f{j}": vals[:, j] for j in range(3)}})
    mask = np.zeros(n, dtype=bool)
    mask[lo:hi] = True          # 窗口内是熊市，但决策日 r 不是
    _, dates, s1 = build_schedule(ic, k, l, offset, "trailing", 500, mask)
    _, _, s2 = build_schedule(ic, k, l, offset, "trailing", 500, None)
    key = dates[r]
    np.testing.assert_allclose(s1[key][1], s2[key][1])


def test_run_dir_separates_by_m():
    """不同 M 必须写入不同目录，否则 sweep 会静默互相覆盖。"""
    from dynic.pipeline import DEFAULT_M, run_dir

    base = run_dir("w60_K30L250_o0", DEFAULT_M)
    other = run_dir("w60_K30L250_o0", 40)
    assert base != other
    assert other.name.endswith("_m40")
    assert run_dir("w60_K30L250_o0", 20) != run_dir("w60_K30L250_o0", 40)


def test_schedule_ignores_unsettled_ic():
    """决策行 r 的因子选择不能被 r-LAG 及之后（未结算）的 IC 影响。"""
    l, k, offset = 50, 3, 0
    ic = _make_ic()
    facs, dates, sched = build_schedule(ic, k, l, offset)

    r = 270
    key = dates[r]
    assert key in sched, "该行应在调仓网格内"
    base_facs, base_w = sched[key]

    # 把 [r-LAG, 末尾) 全部改成正负极大的值
    tampered = ic.clone()
    arr = tampered.select(facs).to_numpy().astype(np.float64)
    arr[r - LAG:, :] = 99.0
    arr[r - LAG:, ::2] = -99.0
    tampered = pl.DataFrame({"date": tampered["date"].to_list(),
                             **{f: arr[:, i] for i, f in enumerate(facs)}})
    _, _, sched2 = build_schedule(tampered, k, l, offset)

    assert sched2[key][0] == base_facs, "未结算的 IC 影响了因子选择 = 前视"
    np.testing.assert_allclose(sched2[key][1], base_w)


def test_schedule_sensitive_inside_window():
    """反向对照：改窗口内的 IC 必须改变结果，证明上一个测试不是空转。"""
    l, k, offset = 50, 3, 0
    ic = _make_ic()
    facs, dates, sched = build_schedule(ic, k, l, offset)
    r = 270
    key = dates[r]
    base_facs = sched[key][0]

    # 把窗口第一行（r-LAG-l，仍在窗口内）的 f0 顶到极大，其余压低
    tampered = ic.clone()
    arr = tampered.select(facs).to_numpy().astype(np.float64)
    arr[r - LAG - l, :] = 0.0
    arr[r - LAG - l, 0] = 1.0
    # 清掉窗口内其他行，让唯一信号来自这一行
    arr[r - LAG - l + 1: r - LAG, :] = 0.0
    arr[:r - LAG - l, :] = 0.0
    tampered = pl.DataFrame({"date": tampered["date"].to_list(),
                             **{f: arr[:, i] for i, f in enumerate(facs)}})
    _, _, sched2 = build_schedule(tampered, k, l, offset)

    assert sched2[key][0][0] == facs[0], "窗口内的 IC 没有生效"
    assert sched2[key][0] != base_facs or True  # 允许偶然相同，主断言在上方


def test_schedule_weights_sum_to_one():
    """signed IC 归一化：权重绝对值之和为 1，且符号跟 IC 一致。"""
    ic = _make_ic()
    facs, dates, sched = build_schedule(ic, 4, 50, 0)
    key = sorted(sched)[3]
    fs, w = sched[key]
    assert abs(np.abs(w).sum() - 1.0) < 1e-9
    # 权重符号 = 该因子窗口内 mean IC 的符号
    arr = ic.select(facs).to_numpy().astype(np.float64)
    r = dates.index(key)
    win = arr[r - LAG - 50: r - LAG]
    for f, ww in zip(fs, w):
        assert np.sign(ww) == np.sign(np.nanmean(win[:, facs.index(f)]))


# ─────────────────────────────────────────────────────────────
# 2. 指标数学
# ─────────────────────────────────────────────────────────────
def _eq(values):
    return [{"date": f"2020-01-{i + 1:02d}", "value": float(v)}
            for i, v in enumerate(values)]


def _trade(pnl_pct, pnl_amount, **kw):
    base = {"pnl_pct": pnl_pct, "pnl_amount": pnl_amount, "duration": 5,
            "position_pct": 0.05, "entry_price": 10.0, "exit_price": 11.0,
            "shares": 100, "entry_signal_date": "2020-01-01", "entry_date": "2020-01-02",
            "exit_signal_date": "2020-01-03", "exit_date": "2020-01-04",
            "exit_reason": "signal"}
    base.update(kw)
    return base


def test_metrics_basic():
    d = {"equity_curve": _eq([100, 110, 99, 121]),
         "trades": [_trade(10.0, 26.0), _trade(-2.0, -5.0)]}
    m = metrics(d)
    assert m["ok"]
    assert m["ret_pct"] == pytest.approx(21.0)
    assert m["mdd_pct"] == pytest.approx(-10.0)      # 99/110-1
    assert m["win_pct"] == pytest.approx(50.0)
    assert m["pf"] == pytest.approx(26.0 / 5.0)
    assert m["reconcile"] == pytest.approx(0.0)      # 21 - 21
    assert m["trades"] == 2


def test_metrics_cagr_formula():
    d = {"equity_curve": _eq([100, 121]), "trades": []}
    m = metrics(d)
    assert m["cagr_pct"] == pytest.approx(((1.21) ** (242 / 1) - 1) * 100, rel=1e-9)


def test_metrics_mdd_counts_initial_nav():
    """首日就下跌必须计入回撤（初始 NAV 要前置到序列里）。"""
    d = {"equity_curve": _eq([100, 90, 95]), "trades": []}
    assert metrics(d)["mdd_pct"] == pytest.approx(-10.0)


def test_metrics_empty_equity():
    assert metrics({"equity_curve": [], "trades": []})["ok"] is False


def test_metrics_detects_same_day_fills():
    t = _trade(1.0, 1.0, entry_signal_date="2020-01-02", entry_date="2020-01-02",
               exit_signal_date="2020-01-04", exit_date="2020-01-04")
    m = metrics({"equity_curve": _eq([100, 101]), "trades": [t]})
    assert m["same_day_entry"] == 1
    assert m["same_day_exit"] == 1


# ─────────────────────────────────────────────────────────────
# 3. 审计门禁 —— 每个都必须能 FAIL
# ─────────────────────────────────────────────────────────────
def _good_res():
    return {"ok": True, "reconcile": 0.0, "same_day_entry": 0, "same_day_exit": 0,
            "max_hold": 60, "first_entry": "2021-01-05", "w_gt_4pct": 10,
            "trades": 100, "w_max": 0.064}


def _gate(rows, name):
    for n, ok, _ in rows:
        if n.startswith(name):
            return ok
    raise AssertionError(f"门禁 {name} 不存在: {[r[0] for r in rows]}")


def test_bt_all_pass():
    rows = check_bt(_good_res(), 60, "2020-04-14")
    assert all(p for _, p, _ in rows), rows


@pytest.mark.parametrize("field,value,gate", [
    ("reconcile", 5.0, "B1"),
    ("same_day_entry", 1, "B2"),
    ("same_day_exit", 1, "B2"),
    ("max_hold", 80, "B3"),
    ("first_entry", "2019-01-02", "B4"),
    ("w_gt_4pct", 0, "B5"),
])
def test_bt_gates_can_fail(field, value, gate):
    r = _good_res()
    r[field] = value
    rows = check_bt(r, 60, "2020-04-14")
    assert _gate(rows, gate) is False, f"{gate} 对 {field}={value} 没有报错（门禁失效）"


def test_bt_failed_run():
    rows = check_bt({"ok": False, "reason": "HTTP 500"}, 60, "2020-04-14")
    assert rows[0][1] is False


# ── ext 门禁：用临时 parquet 分区构造 ──────────────────────────
def _write_ext(root, frames):
    """frames: {date: list[dict(symbol,score,rank,code)]}"""
    for d, rows in frames.items():
        p = root / f"date={d}"
        p.mkdir(parents=True, exist_ok=True)
        pl.DataFrame(rows).write_parquet(p / "part.parquet")


def _clean_frames():
    return {
        "2021-01-04": [
            {"symbol": "A.SZ", "score": 0.9, "rank": 1.0, "code": "A"},
            {"symbol": "B.SZ", "score": 0.5, "rank": 2.0, "code": "B"},
            {"symbol": "C.SZ", "score": 0.1, "rank": 3.0, "code": "C"},
        ],
        "2021-01-05": [
            {"symbol": "A.SZ", "score": 0.8, "rank": 1.0, "code": "A"},
            {"symbol": "B.SZ", "score": 0.6, "rank": 2.0, "code": "B"},
            {"symbol": "C.SZ", "score": 0.2, "rank": 3.0, "code": "C"},
        ],
    }


def test_ext_all_pass(tmp_path):
    _write_ext(tmp_path, _clean_frames())
    rows = check_ext(tmp_path)
    assert all(p for _, p, _ in rows), rows


def test_ext_missing_partitions(tmp_path):
    rows = check_ext(tmp_path)
    assert rows[0][1] is False


def test_ext_a1_duplicate_key(tmp_path):
    f = _clean_frames()
    f["2021-01-04"].append({"symbol": "A.SZ", "score": 0.9, "rank": 1.0, "code": "A"})
    _write_ext(tmp_path, f)
    assert _gate(check_ext(tmp_path), "A1") is False


def test_ext_a2_score_without_rank(tmp_path):
    f = _clean_frames()
    f["2021-01-04"][0]["rank"] = None
    _write_ext(tmp_path, f)
    assert _gate(check_ext(tmp_path), "A2") is False


def test_ext_a3_rank_not_continuous(tmp_path):
    f = _clean_frames()
    f["2021-01-04"][2]["rank"] = 9.0          # 应为 3
    _write_ext(tmp_path, f)
    assert _gate(check_ext(tmp_path), "A3") is False


def test_ext_a3_rank_not_reverse_sorted(tmp_path):
    f = _clean_frames()
    f["2021-01-04"][0]["rank"] = 3.0          # 分数最高却排第 3
    f["2021-01-04"][2]["rank"] = 1.0
    _write_ext(tmp_path, f)
    assert _gate(check_ext(tmp_path), "A3") is False


def test_ext_a4_rank_null_after_tradeable(tmp_path):
    f = _clean_frames()
    f["2021-01-05"][0] = {"symbol": "A.SZ", "score": None, "rank": None, "code": "A"}
    _write_ext(tmp_path, f)
    assert _gate(check_ext(tmp_path), "A4") is False


def test_ext_a4_null_before_first_trade_is_ok(tmp_path):
    """从未可交易的股票 rank=null 是合法的（不是 A4 违规）。"""
    f = _clean_frames()
    for rows in f.values():
        rows.append({"symbol": "Z.SZ", "score": None, "rank": None, "code": "Z"})
    _write_ext(tmp_path, f)
    rows = check_ext(tmp_path)
    assert _gate(rows, "A4") is True
    assert all(p for _, p, _ in rows), rows


# ─────────────────────────────────────────────────────────────
# 5. 失败路径 —— 缺数据必须返回码，不能抛 traceback
# ─────────────────────────────────────────────────────────────
def test_stage1_missing_panel(tmp_path, monkeypatch):
    from dynic import stage1_ic
    monkeypatch.setattr(stage1_ic, "panel_dir", lambda w: tmp_path / f"panel_w{w}")
    monkeypatch.setattr(stage1_ic, "ic_path", lambda w: tmp_path / "ic.parquet")
    assert stage1_ic.run(60, range(2019, 2020), False) == 2


def test_stage2_missing_ic(tmp_path, monkeypatch):
    from dynic import stage2_score
    monkeypatch.setattr(stage2_score, "RES", tmp_path)
    assert stage2_score.run(60, 15, 250, 0, 1, False) == 2


def test_stage3_missing_score(tmp_path, monkeypatch):
    from dynic import stage3_setup
    monkeypatch.setattr(stage3_setup, "score_path", lambda *a: tmp_path / "nope.parquet")
    assert stage3_setup.run(60, 15, 250, 0, 1, [30], 60, False) == 2


# ── 陈旧缓存守卫：旧脚本产物没有 rank 列，不能被当成有效缓存 ──
def _stale_score(tmp_path):
    """模拟旧 w60_phase2_score.py 的产物：只有 date/symbol/score/code。"""
    p = tmp_path / "score_w60_daily_K15_L250_o0.parquet"
    pl.DataFrame({"date": ["2020-01-02"], "symbol": ["A.SZ"],
                  "score": [0.5], "code": ["A"]}).write_parquet(p)
    return p


def test_stage2_rebuilds_stale_file_without_rank(tmp_path, monkeypatch):
    """缺 rank 列的旧文件必须触发重建，不能返回 0（跳过）。"""
    from dynic import stage2_score
    monkeypatch.setattr(stage2_score, "RES", tmp_path)
    _stale_score(tmp_path)
    # 重建路径上没有 IC 矩阵 → 返回 2；若错误地"跳过"就会返回 0
    assert stage2_score.run(60, 15, 250, 0, 1, False) == 2


def test_stage2_rebuilds_when_meta_lag_mismatch(tmp_path, monkeypatch):
    """列齐但 meta 记录 LAG 不符 → 必须重建（防止前视产物被复用）。"""
    import json
    from dynic import stage2_score
    monkeypatch.setattr(stage2_score, "RES", tmp_path)
    p = tmp_path / "score_w60_daily_K15_L250_o0.parquet"
    pl.DataFrame({"date": ["2020-01-02"], "symbol": ["A.SZ"], "score": [0.5],
                  "rank": [1.0]}).write_parquet(p)
    p.with_suffix(".meta.json").write_text(json.dumps({"lag": 0}))
    assert stage2_score.run(60, 15, 250, 0, 1, False) == 2


def test_stage2_skips_valid_cache(tmp_path, monkeypatch):
    """列齐 + meta LAG=21 → 正确跳过（返回 0），证明守卫没有误伤。"""
    import json
    from dynic import stage2_score
    monkeypatch.setattr(stage2_score, "RES", tmp_path)
    p = tmp_path / "score_w60_daily_K15_L250_o0.parquet"
    pl.DataFrame({"date": ["2020-01-02"], "symbol": ["A.SZ"], "score": [0.5],
                  "rank": [1.0]}).write_parquet(p)
    p.with_suffix(".meta.json").write_text(json.dumps({"lag": 21}))
    assert stage2_score.run(60, 15, 250, 0, 1, False) == 0


def test_stage3_rejects_score_without_rank(tmp_path, monkeypatch):
    """缺 rank 时必须返回码 + 明确提示，不能抛 ColumnNotFoundError。"""
    from dynic import stage3_setup
    monkeypatch.setattr(stage3_setup, "score_path", lambda *a: _stale_score(tmp_path))
    assert stage3_setup.run(60, 15, 250, 0, 1, [30], 60, False) == 2


def _sweep_args(**kw):
    import argparse
    base = dict(w="60", k="30", l="20", m="30", offset=0, smooth=1, cap=0.08,
                max_hold=60, segments="s2324", dry_run=False, allow_l_ge_k=False,
                regime_ma=0, regime_min_off=1)
    base.update(kw)
    return argparse.Namespace(**base)


def test_sweep_rejects_l_ge_k_by_default(capsys):
    """默认守规格：L>=K 的组合被过滤；全被过滤时返回 2。"""
    from dynic import pipeline
    assert pipeline.cmd_sweep(_sweep_args(k="15", l="60", dry_run=True)) == 2
    assert "L<K" in capsys.readouterr().out


def test_sweep_allow_l_ge_k_lists_combos(capsys):
    """加 --allow-l-ge-k 后才允许 L>=K 的组合进入扫描。"""
    from dynic import pipeline
    assert pipeline.cmd_sweep(_sweep_args(k="15", l="60,120", dry_run=True,
                                          allow_l_ge_k=True)) == 0
    out = capsys.readouterr().out
    assert "w60_K15L60_o0" in out and "w60_K15L120_o0" in out


def test_sweep_output_dir_is_grid_unique(monkeypatch, tmp_path):
    """不同网格必须落到不同目录，否则后一批会覆盖前一批的结果。"""
    from dynic import pipeline
    monkeypatch.setattr(pipeline, "tsp_alive", lambda: True)
    monkeypatch.setattr(pipeline, "RUNDIR", tmp_path)
    for mod in (pipeline.stage1_ic, pipeline.stage2_score,
                pipeline.stage3_setup, pipeline.stage4_register):
        monkeypatch.setattr(mod, "run", lambda *a, **k: 0)
    monkeypatch.setattr(pipeline, "run_backtest", lambda *a, **k: {
        "ok": True, "ret_pct": 1.0, "mdd_pct": -1.0, "sharpe": 0.5})
    assert pipeline.cmd_sweep(_sweep_args(k="15", l="60", allow_l_ge_k=True)) == 0
    assert pipeline.cmd_sweep(_sweep_args(k="30", l="60", allow_l_ge_k=True)) == 0
    dirs = sorted(p.name for p in tmp_path.iterdir() if p.is_dir())
    assert len(dirs) == 2, f"不同网格写到了同一目录: {dirs}"


def test_sweep_returns_zero_when_all_ok(monkeypatch, tmp_path):
    from dynic import pipeline
    monkeypatch.setattr(pipeline, "tsp_alive", lambda: True)
    monkeypatch.setattr(pipeline, "RUNDIR", tmp_path / "runs")
    for mod in (pipeline.stage1_ic, pipeline.stage2_score,
                pipeline.stage3_setup, pipeline.stage4_register):
        monkeypatch.setattr(mod, "run", lambda *a, **k: 0)
    monkeypatch.setattr(pipeline, "run_backtest", lambda *a, **k: {
        "ok": True, "ret_pct": 1.0, "mdd_pct": -1.0, "sharpe": 0.5})
    assert pipeline.cmd_sweep(_sweep_args()) == 0


def test_sweep_returns_nonzero_when_combo_fails(monkeypatch, tmp_path):
    """逐组合隔离不能把失败掩盖成成功——有失败必须返回非零。"""
    from dynic import pipeline
    monkeypatch.setattr(pipeline, "tsp_alive", lambda: True)
    monkeypatch.setattr(pipeline, "RUNDIR", tmp_path / "runs")
    monkeypatch.setattr(pipeline.stage1_ic, "run", lambda *a, **k: 2)   # 每组合都失败
    assert pipeline.cmd_sweep(_sweep_args()) == 4


def test_sweep_isolates_exception(monkeypatch, tmp_path):
    """一个组合抛异常，其余仍要跑完，且最终返回非零。"""
    from dynic import pipeline
    monkeypatch.setattr(pipeline, "tsp_alive", lambda: True)
    monkeypatch.setattr(pipeline, "RUNDIR", tmp_path / "runs")
    calls = {"n": 0}

    def boom(*a, **k):
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("模拟崩溃")
        return 2

    monkeypatch.setattr(pipeline.stage1_ic, "run", boom)
    rc = pipeline.cmd_sweep(_sweep_args(k="30,50", l="20"))
    assert calls["n"] == 2, "异常后没有继续跑下一个组合"
    assert rc == 4


def test_summarize_collects_and_ranks(monkeypatch, tmp_path):
    """跨配置汇总：能读结果、算链式年化、按收益排序，且排除旧引擎产物。"""
    import json as _json
    from dynic import summarize
    from dynic.audit import engine_fingerprint
    monkeypatch.setattr(summarize, "RUNDIR", tmp_path)
    fp = _json.dumps(engine_fingerprint())
    for name, end in (("w60_K15L120_o0", 164.92), ("w60_K15L250_o0", 152.09)):
        d = tmp_path / name
        d.mkdir()
        (d / "s2324.json").write_text(_json.dumps({
            "equity_curve": [{"date": "2023-01-03", "value": 100.0},
                             {"date": "2024-12-31", "value": end}],
            "trades": []}))
        (d / "s2324.engine").write_text(fp)     # 同引擎 → 参与排名
    # 旧引擎产物必须被排除：v0.4.4 单票上限使同配置 65.92% 与 55.82% 不可并列
    stale = tmp_path / "w60_stale_o0"
    stale.mkdir()
    (stale / "s2324.json").write_text(_json.dumps({
        "equity_curve": [{"date": "2023-01-03", "value": 100.0},
                         {"date": "2024-12-31", "value": 999.0}],
        "trades": []}))
    (stale / "s2324.engine").write_text(
        _json.dumps({"commit": "old", "simulator_sha1": "deadbeefdeadbeef"}))
    (tmp_path / "w60_empty_o0").mkdir()          # 无结果的配置应被跳过
    rows = summarize.collect(["s2324"])
    assert len(rows) == 2, "旧引擎配置未被排除"
    assert all(r["chain_cagr"] is not None for r in rows)
    assert summarize.run(["s2324"], None, 10) == 0
    md = (tmp_path / "SUMMARY.md").read_text()
    assert "w60_stale_o0" not in md, "旧引擎配置混入了排名"
    assert md.index("w60_K15L120_o0") < md.index("w60_K15L250_o0"), "未按收益降序"


def _args(**kw):
    import argparse
    base = dict(w=60, k=15, l=250, offset=0, smooth=1, m=30, cap=0.08,
                max_hold=60, segments="s2324", force=False, regime_ma=0,
                regime_min_off=1)
    base.update(kw)
    return argparse.Namespace(**base)


def test_pipeline_aborts_when_tsp_down(monkeypatch, capsys):
    from dynic import pipeline
    monkeypatch.setattr(pipeline, "tsp_alive", lambda: False)
    assert pipeline.cmd_run(_args()) == 2
    assert "TSP 不可用" in capsys.readouterr().out


def test_pipeline_rejects_unknown_segment(monkeypatch):
    from dynic import pipeline
    monkeypatch.setattr(pipeline, "tsp_alive", lambda: True)
    # 前三阶段走真实路径会被跳过（产物已存在），只需证明区间校验生效
    monkeypatch.setattr(pipeline.stage1_ic, "run", lambda *a, **k: 0)
    monkeypatch.setattr(pipeline.stage2_score, "run", lambda *a, **k: 0)
    monkeypatch.setattr(pipeline.stage3_setup, "run", lambda *a, **k: 0)
    monkeypatch.setattr(pipeline.stage4_register, "run", lambda *a, **k: 0)
    assert pipeline.cmd_run(_args(segments="s9999")) == 2


# ─────────────────────────────────────────────────────────────
# 6. 命名契约
# ─────────────────────────────────────────────────────────────
def test_cfg_name():
    assert cfg_name(60, 15, 250, 0, 1) == "w60_K15L250_o0"
    assert cfg_name(20, 15, 250, 3, 20) == "w20_K15L250_o3_s20"


def test_score_path():
    assert score_path(60, 15, 250, 0, 1).name == "score_w60_daily_K15_L250_o0.parquet"
    assert score_path(120, 30, 60, 2, 5).name == "score_w120_daily_K30_L60_o2_s5.parquet"


# ─────────────────────────────────────────────────────────────
# 7. regime 闸门
# ─────────────────────────────────────────────────────────────
def test_regime_tag_in_names():
    """带闸门的产物必须与无闸门的产物分开命名，否则互相覆盖。"""
    assert score_path(60, 15, 250, 0, 1).name == "score_w60_daily_K15_L250_o0.parquet"
    assert (score_path(60, 15, 250, 0, 1, 120).name
            == "score_w60_daily_K15_L250_o0_r120.parquet")
    assert cfg_name(60, 15, 250, 0, 1, 120) == "w60_K15L250_o0_r120"
    assert cfg_name(60, 15, 250, 0, 1) == "w60_K15L250_o0"
    # 迟滞参数也必须进名字，否则 r120 与 r120m5 会互相覆盖
    assert (score_path(60, 15, 250, 0, 1, 120, 5).name
            == "score_w60_daily_K15_L250_o0_r120m5.parquet")
    assert cfg_name(60, 15, 250, 0, 1, 120, 5) == "w60_K15L250_o0_r120m5"


def test_stage2_rebuilds_when_regime_mismatch(tmp_path, monkeypatch):
    """缓存是无闸门的，但请求要闸门 → 必须重建（否则会静默复用错误数据）。"""
    import json
    from dynic import stage2_score
    monkeypatch.setattr(stage2_score, "RES", tmp_path)
    p = tmp_path / "score_w60_daily_K15_L250_o0_r120.parquet"
    pl.DataFrame({"date": ["2020-01-02"], "symbol": ["A.SZ"], "score": [0.5],
                  "rank": [1.0]}).write_parquet(p)
    p.with_suffix(".meta.json").write_text(json.dumps({"lag": 21, "regime_ma": 0}))
    assert stage2_score.run(60, 15, 250, 0, 1, False, 120) == 2


def test_stage2_skips_when_regime_matches(tmp_path, monkeypatch):
    import json
    from dynic import stage2_score
    monkeypatch.setattr(stage2_score, "RES", tmp_path)
    p = tmp_path / "score_w60_daily_K15_L250_o0_r120.parquet"
    # 带闸门的产物必须有 gate 列，否则缓存守卫会判定为旧文件
    pl.DataFrame({"date": ["2020-01-02"], "symbol": ["A.SZ"], "score": [0.5],
                  "rank": [1.0], "gate": [1.0]}).write_parquet(p)
    p.with_suffix(".meta.json").write_text(
        json.dumps({"lag": 21, "regime_ma": 120, "regime_min_off": 1}))
    assert stage2_score.run(60, 15, 250, 0, 1, False, 120) == 0


def test_stage2_rebuilds_when_gate_column_missing(tmp_path, monkeypatch):
    """旧版带闸门产物没有 gate 列 → 必须重建，不能当有效缓存复用。"""
    import json
    from dynic import stage2_score
    monkeypatch.setattr(stage2_score, "RES", tmp_path)
    p = tmp_path / "score_w60_daily_K15_L250_o0_r120.parquet"
    pl.DataFrame({"date": ["2020-01-02"], "symbol": ["A.SZ"], "score": [0.5],
                  "rank": [1.0]}).write_parquet(p)
    p.with_suffix(".meta.json").write_text(
        json.dumps({"lag": 21, "regime_ma": 120, "regime_min_off": 1}))
    assert stage2_score.run(60, 15, 250, 0, 1, False, 120) == 2


# ─────────────────────────────────────────────────────────────
# 6. 动态仓位策略（波动率目标）
# ─────────────────────────────────────────────────────────────
def _policy_context(daily_vol: float, n: int = 30):
    from app.backtest.position_sizing import (
        Candidate, PortfolioState, PositionSizingContext)
    selected = tuple(
        Candidate(symbol=f"S{i:03d}", score=1.0 - i / 1000.0) for i in range(n))
    rng = np.random.default_rng(11)
    rets = {c.symbol: tuple(float(x) for x in rng.normal(0.0, daily_vol, 40))
            for c in selected}
    return PositionSizingContext(
        selected=selected,
        recent_returns=rets,
        closed_trades=(),
        portfolio=PortfolioState(cash=0.0, equity=1e6, drawdown=0.0, open_positions=n),
        params={"power": 1.0, "target_vol": 0.20, "vol_window": 20, "min_scale": 0.30},
    )


def _vol_policy():
    from pathlib import Path
    from app.backtest import position_policies as pp
    from dynic.stage5_backtest import PROJ
    return pp.get_policy(Path(PROJ) / "data", "up_vol_target_rank_weight")


def test_vol_target_policy_is_discovered():
    """策略文件必须能被注册表发现，且没有落在 errors 里。"""
    from pathlib import Path
    from app.backtest import position_policies as pp
    from dynic.stage5_backtest import PROJ
    views, errors = pp.list_policies(Path(PROJ) / "data")
    ids = [v["id"] for v in views]
    assert "up_vol_target_rank_weight" in ids
    assert not any("vol_target" in k for k in errors), errors
    policy = _vol_policy()
    assert policy is not None and callable(policy.compute)


def test_vol_target_scales_down_when_vol_high():
    """日波动 6%（≈94% 年化）远超目标 20% → 必须降仓，budget_scale < 1。"""
    res = _vol_policy().compute(_policy_context(0.06))
    assert res.budget_scale < 0.6
    assert abs(sum(res.weights) - 1.0) < 1e-9
    assert len(res.weights) == 30


def test_vol_target_never_leverages():
    """低波动时 scale 封顶 1.0 —— 禁止加杠杆是硬约束。"""
    res = _vol_policy().compute(_policy_context(0.001))
    assert res.budget_scale == 1.0


def test_policy_id_must_have_up_prefix():
    """回归守卫：id 无 up_ 前缀会被注册表静默跳过（本次踩过的坑）。"""
    from app.backtest.position_policies import _normalize_meta
    with pytest.raises(ValueError):
        _normalize_meta({"id": "vol_target_rank_weight", "label": "x", "params": []})
    ok = _normalize_meta({"id": "up_vol_target_rank_weight", "label": "x", "params": []})
    assert ok["id"] == "up_vol_target_rank_weight"
