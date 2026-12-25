"""第五轮回归测试：加权模拟器、双闸门、降险规则与指标口径（合成数据，秒级）。"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

np = pytest.importorskip("numpy", reason="数值测试需 numpy：由 backend venv 运行（bin/verify 用 $BPY）")

BRIDGE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BRIDGE / "scripts"))


def _synthetic(seed: int = 0, ny: int = 400, ns: int = 120):
    rng = np.random.default_rng(seed)
    ret = rng.normal(0.0005, 0.02, (ny, ns))
    ret[0] = np.nan
    score = rng.normal(0, 1, (ny, ns))
    return ret, score


def test_simulate_weighted_equal_matches_reference():
    """等权模式下，加权模拟器与参考实现（cohort 平均）差异必须极小。"""
    from backtest_signals import simulate
    from r5_exposure import holdings_from_score
    from r5_weights import simulate_weighted, stock_vol

    ret, score = _synthetic(1)
    vol = stock_vol(ret, 20)
    got = simulate_weighted(ret, score, 0, 20, 30, vol, "equal", 0.0)
    hit = holdings_from_score(score, 0, 30)
    ref, _ = simulate(ret, hit, 0, 20, 10 ** 9, tranche=20)
    assert got.shape == ref.shape
    assert np.max(np.abs(got - ref)) < 5e-3
    assert np.corrcoef(got, ref)[0, 1] > 0.999


def test_simulate_weighted_weights_sum_to_one():
    """逆波动加权必须归一化：单 cohort 组合收益不得超出成分收益的凸组合。"""
    from r5_weights import simulate_weighted, stock_vol

    ret, score = _synthetic(2)
    vol = stock_vol(ret, 20)
    for mode in ("equal", "invvol"):
        port = simulate_weighted(ret, score, 0, 20, 20, vol, mode, 0.0)
        assert np.isfinite(port).all()
        assert np.max(np.abs(port)) < 0.5      # 不会因为权重未归一而放大


def test_gate_dual_is_min_of_two_ladders():
    """双闸门 = 两个阶梯的逐日最小值；任一闸门关闭时暴露必须为 0。"""
    from r5_confirm import gate_dual

    b = np.array([0.9, 0.5, 0.1, 0.9, 0.9])
    m = np.array([0.1, 0.1, 0.1, -0.05, -0.2])
    w = gate_dual(b, m, 0.3)
    assert w[0] == pytest.approx(1.0)          # 两闸门都放行
    assert w[1] == pytest.approx(0.3)          # 宽度中档
    assert w[2] == pytest.approx(0.0)          # 宽度低档
    assert w[3] == pytest.approx(0.3)          # 动量中档
    assert w[4] == pytest.approx(0.0)          # 动量低档（硬止损）


def test_exposure_scaling_keeps_calmar_flat():
    """常数暴露缩放是纯风险标量：Calmar 基本不变（用于证明 C/D 档不可由缩放达成）。"""
    from backtest_signals import apply_exposure, metrics

    rng = np.random.default_rng(3)
    p = rng.normal(0.0006, 0.012, 500)
    p[0] = 0.0
    dates = np.array([f"2025-{1 + i // 21:02d}-{1 + i % 21:02d}" for i in range(500)])
    out = []
    for c in (0.25, 0.5, 1.0):
        m = metrics(apply_exposure(p, np.full(500, c)), dates, "2025-01-01", "2025-12-31")
        out.append(m["cagr"] / abs(m["mdd"]))
    assert max(out) - min(out) < 0.02


def test_metrics_includes_initial_nav():
    """MDD 计算必须把初始净值 1.0 前置，否则首日亏损被吞。"""
    from backtest_signals import metrics

    p = np.r_[-0.10, np.zeros(40)]
    dates = np.array([f"2025-01-{d:02d}" for d in range(1, 42)])
    m = metrics(p, dates, "2025-01-01", "2025-02-11")
    assert m["mdd"] == pytest.approx(-0.10, abs=1e-9)


def test_result_r5_contract():
    """定稿产物必须含 IS/OOS、5 相位、两套对照与档位判定。"""
    import json

    p = BRIDGE / "out" / "result_r5.json"
    if not p.is_file():
        pytest.skip("out/result_r5.json 尚未生成（需先跑 scripts/r5_confirm.py）")
    d = json.loads(p.read_text(encoding="utf-8"))
    tags = {r["tag"] for r in d["table"]}
    assert {"strategy", "a_equal_pool"} <= tags
    assert any(t.startswith("b_") for t in tags)
    assert len(d["table"][0]["per_offset_oos"]) == 5
    assert d["strategy_tier"] in {"A", "B", "C", "D", "-"}
    for k in ("is_cagr", "oos_cagr", "oos_mdd", "oos_sharpe", "oos_calmar"):
        assert d["table"][0][k] is not None
    assert "beats_a_calmar" in d and "beats_b_calmar" in d


def _load_tsp_strategy():
    """加载 out/r5_tsp_strategy.py（TSP 策略源码）为模块。"""
    import importlib.util

    pytest.importorskip("polars")
    p = BRIDGE / "out" / "r5_tsp_strategy.py"
    if not p.is_file():
        pytest.skip("out/r5_tsp_strategy.py 尚未生成")
    spec = importlib.util.spec_from_file_location("r5_tsp_strategy", p)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_filter_history_raises_on_missing_columns():
    """缺市值列必须抛异常，不能静默放行。

    背景：TSP 回测帧不含 log_float_mv，早期版本「缺列就原样返回」导致宇宙退化为
    全市场（首笔成交 000001.SZ），跑出一个看似真实的假结果。缺列必须显性失败。
    """
    mod = _load_tsp_strategy()
    pl = pytest.importorskip("polars")
    df = pl.DataFrame({"date": ["2025-01-02"], "close": [10.0]})  # 无 float_shares
    with pytest.raises(ValueError, match="float_shares"):
        mod.filter_history(df, {})


def test_filter_history_keeps_150_smallest():
    """宇宙过滤必须真的生效：只保留当日市值最小的 150 只。"""
    mod = _load_tsp_strategy()
    pl = pytest.importorskip("polars")
    n = 400
    df = pl.DataFrame({
        "date": ["2025-01-02"] * n,
        "close": [10.0] * n,
        "float_shares": [float(i + 1) * 1e6 for i in range(n)],
    })
    out = mod.filter_history(df, {})
    assert out.height == 150
    # 保留的应是市值最小的 150 只（float_shares 1e6..150e6）
    assert out["float_shares"].max() == pytest.approx(150e6)
    assert "_mv_rank" not in out.columns and "_mv" not in out.columns


def test_tsp_universe_gate_passes():
    """TSP 交叉验证的宇宙一致性闸门必须 PASS（防止 filter_history 再次静默失效）。"""
    import json

    p = BRIDGE / "out" / "r5_tsp_universe_gate.json"
    if not p.is_file():
        pytest.skip("out/r5_tsp_universe_gate.json 尚未生成（需先跑交叉验证）")
    g = json.loads(p.read_text(encoding="utf-8"))
    assert g["universe_ok"] is True, f"宇宙一致性闸门失败: {g}"
    assert g["mv_percentile_median"] < 0.35


def test_r6_explorations_recorded():
    """R6 三轮探索（基本面 / 两腿 / 持有期）的产物与结论必须留档且自洽。"""
    import json

    for name in ("r6_quality.json", "r6_legs.json", "r6_hold.json", "r6_icw.json"):
        p = BRIDGE / "out" / name
        if not p.is_file():
            pytest.skip(f"out/{name} 尚未生成（需先跑对应脚本）")
        d = json.loads(p.read_text(encoding="utf-8"))
        assert d["round"].startswith("R6")
        assert d["verdict"]                      # 必须给出明确判定
        assert d["table"]                        # 必须含完整扫描表
        # 每轮都要有「消融/基线」对照值，供双超判定
        assert any(k.startswith(("ablation", "baseline")) for k in d), f"{name} 缺基线对照"


def test_r6_legs_orthogonality_reported():
    """两腿正交性必须被实测并记录（否则「无增量」的归因不成立）。"""
    import json

    p = BRIDGE / "out" / "r6_legs.json"
    if not p.is_file():
        pytest.skip("out/r6_legs.json 尚未生成")
    d = json.loads(p.read_text(encoding="utf-8"))
    corr = d["leg_corr_median"]
    assert isinstance(corr, float) and -1.0 <= corr <= 1.0
    # 本轮结论依赖「两腿确实正交却仍无增量」，若相关性变高则该归因需重写
    assert abs(corr) < 0.5, f"两腿相关 {corr} 已不再正交，R6-2 归因需重写"


def test_r6_hold_platform_is_plateau():
    """持有期 20~40 日是平台、短持有期有害 —— 这是 R6-3 的核心结构性结论。"""
    import json

    p = BRIDGE / "out" / "r6_hold.json"
    if not p.is_file():
        pytest.skip("out/r6_hold.json 尚未生成")
    d = json.loads(p.read_text(encoding="utf-8"))
    by_hold = {r["hold"]: r["is_calmar"] for r in d["table"]}
    # 平台：20/30/40 都在 0.9 以上
    for h in (20, 30, 40):
        assert by_hold[h] > 0.9, f"hold={h} 的 IS Calmar {by_hold[h]} 已不在平台内"
    # 短持有期明确有害：10/15 显著低于 20
    for h in (10, 15):
        assert by_hold[h] < by_hold[20] - 0.2, f"hold={h} 未体现短持有期有害"


def test_r6_icw_l_is_noise_knob():
    """L（IC 回看窗口）是噪声旋钮不是 alpha 旋钮 —— R6-4 的核心结构性结论。

    若某天某个 L 的 IS Calmar 明显跃升，则「L 无增量」的归因需重写。
    """
    import json

    p = BRIDGE / "out" / "r6_icw.json"
    if not p.is_file():
        pytest.skip("out/r6_icw.json 尚未生成（需先跑 scripts/r6_icw.py）")
    d = json.loads(p.read_text(encoding="utf-8"))
    ok = [r for r in d["table"] if "error" not in r]
    assert len(ok) >= 3
    vals = [r["is_calmar"] for r in ok]
    # 平带：IS 极差必须小于 0.15（实测 0.057）
    assert max(vals) - min(vals) < 0.15, f"L 的 IS Calmar 已不是平带: {vals}"
    # 且最高者不得显著超过基线
    assert d["is_calmar"] <= d["baseline_is_calmar"] + 0.02
    assert "否决" in d["verdict"]


def test_r6_phase_blend_and_double_beat_verdict():
    """相位分散：IS Calmar 提升但双超 (b) 不成立 —— 定稿仍为 R5 冠军，必须留档这条判定。"""
    import json

    p = BRIDGE / "out" / "r6_phase.json"
    if not p.is_file():
        pytest.skip("out/r6_phase.json 尚未生成（需先跑 scripts/r6_phase.py）")
    d = json.loads(p.read_text(encoding="utf-8"))
    a, b = d["ablation_independent_is"], d["blend_is"]
    # 机制方向：相位分散压低 MDD、Calmar 上升
    assert abs(b["mdd"]) < abs(a["mdd"]), "相位分散未降低 MDD"
    assert b["calmar"] > a["calmar"], "相位分散未提高 IS Calmar"
    # 相位高度相关（0.986）→ 分散效应有限，这正是它只改善风险不改收益的原因
    assert d["phase_corr_mean"] > 0.9
    # 定稿判定必须写明双超不成立（CAGR 持平）
    f = BRIDGE / "out" / "result_r6.json"
    if f.is_file():
        r6 = json.loads(f.read_text(encoding="utf-8"))
        assert r6["beats_b_calmar"] is False, "若双超 (b) 变为成立，定稿应改判相位分散版"
        assert r6["strategy_tier"] == "A"


def test_r6_phase_loo_robustness_recorded():
    """相位分散必须做留一相位稳健性检验（否则 +0.02 属噪声）。"""
    import json

    p = BRIDGE / "out" / "r6_phase_loo.json"
    if not p.is_file():
        pytest.skip("out/r6_phase_loo.json 尚未生成（需先跑 scripts/r6_phase_loo.py）")
    d = json.loads(p.read_text(encoding="utf-8"))
    assert len(d["loo_subset_is_calmar"]) == 5, "留一相位应有 5 个子集"
    assert d["all_subsets_above_base"] is True
    # 去重持仓数必须接近 M（共享同一 score → 重叠极高），否则说明实现有误
    assert d["median_distinct_holdings"] is not None
    assert d["median_distinct_holdings"] <= 60


def test_r6_l1_b_tier_reachable_but_is_rejected():
    """B 档在 OOS 可及，但 IS Calmar 否决 —— 这条判定必须在产物里可复核。"""
    import json

    p = BRIDGE / "out" / "r6_l1.json"
    if not p.is_file():
        pytest.skip("out/r6_l1.json 尚未生成（需先跑 scripts/r6_l1.py）")
    d = json.loads(p.read_text(encoding="utf-8"))
    by_l1 = {r["l1"]: r for r in d["table"]}
    b_row = by_l1[0.6]
    # OOS 达 B 档
    assert b_row["tier"] == "B"
    assert b_row["oos_cagr"] >= 0.20 and abs(b_row["oos_mdd"]) <= 0.10
    # 但 IS Calmar 明显劣于 l1=0.3 → IS 否决
    assert b_row["is_calmar"] < by_l1[0.3]["is_calmar"] - 0.1
    # IS 回撤预算翻倍（这是 B 档的真实代价）
    assert abs(b_row["is_mdd"]) > 1.5 * abs(by_l1[0.3]["is_mdd"])


def test_quality_causal_pos_no_lookahead():
    """财务数据可用日必须严格晚于公告日：公告日当天的决策不得使用该数据。

    前视是量化研究最常见的事故来源（本例：公告日在周末 → 下一个交易日才可见）。
    """
    import numpy as np

    sys_path = str(BRIDGE / "scripts")
    import sys

    if sys_path not in sys.path:
        sys.path.insert(0, sys_path)
    pytest.importorskip("polars")
    from r6_quality import causal_pos

    dates = np.array(["2025-01-02", "2025-01-03", "2025-01-06", "2025-01-07"])
    # 公告日 2025-01-03（周五）→ 最早 2025-01-06 才可用（lag=1）
    assert causal_pos(dates, "2025-01-03", 1) == 2
    # 周末公告 2025-01-04 → searchsorted 落到 01-06(索引 2)，再 +1 → 01-07
    assert causal_pos(dates, "2025-01-04", 1) == 3
    # 公告日早于全样本 → 从第一个可用日起算
    assert causal_pos(dates, "2024-12-01", 1) == 1
    # 任何情况下都不得指向公告日之前或当天
    for rd, pos in (("2025-01-02", 1), ("2025-01-06", 3)):
        assert dates[pos] > rd
