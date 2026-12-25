"""R22 纯暴露分解的回归测试。

最要紧的一条是 `test_fwd_return_uses_future_price` —— 它锁死 alphapurify
`PureExposures` 做错的方向（那边用 price.shift(1) 得到「昨日→今日」的反向收益）。
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import polars as pl
import pytest

pytest.importorskip("polars")

HERE = Path(__file__).resolve().parents[1]
for p in (HERE, HERE / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

r22 = pytest.importorskip("r22_pure_exposure")


def _toy(n_sym: int = 60, n_date: int = 40, seed: int = 7) -> pl.DataFrame:
    """合成截面面板：factor/style 与 fwd_ret 有已知关系。"""
    rng = np.random.default_rng(seed)
    rows = []
    for _i, d in enumerate(range(n_date)):
        style = rng.normal(size=n_sym)
        noise = rng.normal(size=n_sym) * 0.02
        ret = 0.01 * style + noise
        fac = rng.normal(size=n_sym)
        for j in range(n_sym):
            rows.append({
                "date": d, "symbol": f"S{j:03d}",
                "factor": fac[j], "style": style[j], "fwd_ret": ret[j],
            })
    return pl.DataFrame(rows)


# ── 方向：这是本模块存在的理由 ──────────────────────────────────────────

def test_fwd_return_uses_future_price():
    """fwd_ret[t] 必须用 close[t+h]，不能像 alphapurify 那样用 close[t-1]。"""
    df = pl.DataFrame({
        "symbol": ["A"] * 4,
        "date": list(range(4)),
        "close": [10.0, 11.0, 12.0, 13.0],
    })
    out = r22.add_forward_return(df, 1).sort("date")
    r = out["fwd_ret"].to_list()
    assert abs(r[0] - (11.0 / 10.0 - 1.0)) < 1e-12      # 前向
    assert abs(r[1] - (12.0 / 11.0 - 1.0)) < 1e-12
    assert abs(r[2] - (13.0 / 12.0 - 1.0)) < 1e-12
    assert r[3] is None                                  # 末日无未来价
    # 反证：若方向搞反会得到负值
    assert r[1] > 0


def test_fwd_return_horizon_2():
    df = pl.DataFrame({
        "symbol": ["A"] * 4, "date": list(range(4)),
        "close": [10.0, 11.0, 12.0, 13.0],
    })
    out = r22.add_forward_return(df, 2).sort("date")
    assert abs(out["fwd_ret"][0] - (12.0 / 10.0 - 1.0)) < 1e-12


def test_fwd_return_respects_symbol_boundary():
    """跨 symbol 不能串：A 的末日不应接到 B 的首日。"""
    df = pl.DataFrame({
        "symbol": ["A", "A", "B", "B"], "date": [0, 1, 0, 1],
        "close": [10.0, 11.0, 100.0, 200.0],
    })
    out = r22.add_forward_return(df, 1).sort(["symbol", "date"])
    assert abs(out["fwd_ret"][0] - 0.1) < 1e-12
    assert out["fwd_ret"][1] is None
    assert abs(out["fwd_ret"][2] - 1.0) < 1e-12


# ── 清洗 ────────────────────────────────────────────────────────────────

def test_mad_winsorize_clips_outlier():
    df = pl.DataFrame({
        "date": [0] * 11,
        "factor": [1.0, 2, 3, 4, 5, 6, 7, 8, 9, 10, 1000.0],
    })
    out = r22.mad_winsorize(df, "factor", n=3.0)
    assert out["factor"].max() < 1000.0, "极端值必须被夹住"
    # 中位数附近的值不动
    assert out["factor"][5] == 6.0


def test_xs_zscore_constant_section_is_null():
    df = pl.DataFrame({"date": [0, 0, 0], "factor": [5.0, 5.0, 5.0]})
    out = r22.xs_zscore(df, "factor")
    assert out["factor"].null_count() == 3, "零方差截面应为 null，不能填 0"


def test_xs_zscore_normalizes_per_date():
    df = pl.DataFrame({"date": [0, 0, 0, 1, 1, 1],
                       "factor": [1.0, 2, 3, 10.0, 20, 30]})
    out = r22.xs_zscore(df, "factor").sort("date")
    for d in (0, 1):
        v = out.filter(pl.col("date") == d)["factor"].to_numpy()
        assert abs(v.mean()) < 1e-12
        # polars .std() 用样本标准差 ddof=1，与 numpy 默认 ddof=0 不同
        assert abs(v.std(ddof=1) - 1.0) < 1e-9


# ── 分解 ────────────────────────────────────────────────────────────────

def test_decomposition_closes():
    """port_ret 必须等于 alpha + Σ exposure·beta（否则分解不自洽）。"""
    df = _toy()
    res = r22.pure_exposure(df, "factor", ["style"])
    s = res["summary"]
    assert s["n_dates"] > 0
    assert s["max_recon_gap"] < 1e-9


def test_factor_equal_to_style_yields_near_zero_alpha():
    """因子就是风格本身时，alpha 应该接近 0 —— 用来识别「风格复刻」。"""
    rng = np.random.default_rng(3)
    rows = []
    for d in range(40):
        style = rng.normal(size=80)
        ret = 0.01 * style + rng.normal(size=80) * 0.005
        for j in range(80):
            rows.append({"date": d, "symbol": f"S{j}", "factor": float(style[j]),
                         "style": float(style[j]), "fwd_ret": float(ret[j])})
    s = r22.pure_exposure(pl.DataFrame(rows), "factor", ["style"])["summary"]
    # 因子就是风格本身 → 收益必须几乎全部由风格贡献解释，残差贡献接近 0
    assert s["style_share"] > 0.9, f"风格应解释绝大部分收益: {s['style_share']}"
    assert abs(s["resid_share"]) < 0.1, f"不应残留个股 alpha: {s['resid_share']}"


def test_tamper_last_date_does_not_change_earlier():
    """因果：改动最后一天的因子值，不应影响之前任何一天的分解结果。"""
    df = _toy()
    base = r22.pure_exposure(df, "factor", ["style"])["per_date"]

    last = df["date"].max()
    tampered = df.with_columns(
        pl.when(pl.col("date") == last).then(pl.col("factor") * 100)
        .otherwise(pl.col("factor")).alias("factor")
    )
    after = r22.pure_exposure(tampered, "factor", ["style"])["per_date"]

    b = base.filter(pl.col("date") < last).select(["date", "portfolio_ret", "alpha_contrib"])
    a = after.filter(pl.col("date") < last).select(["date", "portfolio_ret", "alpha_contrib"])
    assert b.equals(a), "改动末日不得影响历史截面结果"


def test_tradable_mask_filters_suspension_and_limit_up():
    df = pl.DataFrame({
        "volume": [1000.0, 0.0, 1000.0],
        "consecutive_limit_ups": [0, 0, 2],
    })
    out = df.filter(r22.tradable_mask(df))
    assert out.height == 1, "停牌与涨停都应被剔除"


def test_resolve_styles_expands_presets():
    assert r22.resolve_styles("size,vol") == ["log_float_mv", "annual_vol_20d"]
    assert r22.resolve_styles("log_float_mv") == ["log_float_mv"]
    # 去重
    assert r22.resolve_styles("size,log_float_mv") == ["log_float_mv"]


def test_arithmetic_shares_add_up():
    """几何累计不可加，算术和必须精确等于 组合 = alpha + 风格 + 残差。"""
    s = r22.pure_exposure(_toy(), "factor", ["style"])["summary"]
    total = s["alpha_sum"] + s["style_sum"] + s["resid_sum"]
    assert abs(s["portfolio_sum"] - total) < 1e-12, "算术分解必须闭合"
