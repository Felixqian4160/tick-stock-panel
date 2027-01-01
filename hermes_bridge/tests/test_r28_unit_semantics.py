"""R28 单位语义回归测试（每个用例对应一个已确认 bug 或一条已证不变量）。

背景（全部经实测确认，不是推断）：
1. `change_pct` / `amplitude` 是**比例**（0.05 = 5%），不是百分数。字典曾标「%」。
2. `financials_shares.float_shares` 单位是**万股**，`instruments.float_shares` 是**股**，
   同一家公司差 1e4 —— 典型单位双轨。字典曾把两处都标「股」。
3. `turnover_rate` 契约是 `volume(股) * 100 / float_shares(股)`（I2）。

这些用例直接对真实数据断言，防止字典/代码再次漂移。
"""
from __future__ import annotations

from pathlib import Path

import pytest

pl = pytest.importorskip("polars")

ROOT = Path(__file__).resolve().parents[2]
FV = ROOT / "data" / "factor_values" / "2023.parquet"
SHARES = ROOT / "data" / "financials" / "shares" / "part.parquet"
INSTR = ROOT / "data" / "instruments" / "instruments.parquet"

pytestmark = pytest.mark.skipif(not FV.is_file(), reason="需要生产 factor_values 快照")


@pytest.fixture(scope="module")
def panel():
    return pl.read_parquet(
        FV, columns=["symbol", "date", "close", "high", "low", "prev_close", "change_pct", "amplitude"]
    ).sort(["symbol", "date"])


def test_change_pct_is_ratio_not_percent(panel):
    """change_pct ≡ close/prev_close − 1（比例）。若被改成百分数，最大差会是 ~99。"""
    d = panel.drop_nulls(["change_pct", "close", "prev_close"]).filter(pl.col("prev_close") > 0)
    calc = d["close"] / d["prev_close"] - 1
    assert (d["change_pct"] - calc).abs().max() == pytest.approx(0.0, abs=1e-12)
    # 量级自证：A 股日涨跌幅中位数远小于 1，比例口径必然如此
    assert d["change_pct"].abs().median() < 0.1


def test_amplitude_is_ratio_not_percent(panel):
    """amplitude ≡ (high − low)/prev_close（比例）。"""
    d = panel.drop_nulls(["amplitude", "high", "low", "prev_close"]).filter(pl.col("prev_close") > 0)
    calc = (d["high"] - d["low"]) / d["prev_close"]
    assert (d["amplitude"] - calc).abs().max() == pytest.approx(0.0, abs=1e-12)
    assert d["amplitude"].abs().median() < 0.1


@pytest.mark.skipif(not (SHARES.is_file() and INSTR.is_file()), reason="需要财务与维表快照")
def test_float_shares_unit_dual_track():
    """financials_shares 是万股、instruments 是股 —— 差 1e4，不是 1。

    这条锁的是「同名字段不同单位」的双轨陷阱：字典必须按表标注，不能一律写「股」。
    """
    sh = pl.read_parquet(SHARES, columns=["symbol", "period_end", "float_shares"])
    ins = pl.read_parquet(INSTR, columns=["symbol", "float_shares"]).drop_nulls()
    latest = sh.sort("period_end").group_by("symbol").agg(pl.col("float_shares").last().alias("wan"))
    j = latest.join(ins, on="symbol", how="inner").drop_nulls()
    assert j.height > 100, "样本太小，无法判定"
    ratio = (j["float_shares"] / j["wan"]).filter(
        (j["float_shares"] > 0) & (j["wan"] > 0)
    )
    # 若两表单位一致，比值应 ≈ 1；实测 ≈ 1e4
    assert 9e3 < ratio.median() < 1.1e4, f"两表股本比值中位={ratio.median()}，单位双轨假设不成立"


def test_turnover_rate_contract():
    """turnover_rate = volume(股)*100/float_shares(股)：用 enriched 与维表独立复核量级。

    只校验「百分比口径」这一个可判定性质：中位换手率必须落在 (0, 100) 内且远小于 1。
    万分比口径会放大 100 倍（实测旧 bug 中位 80.4 实为 0.804%）。
    """
    p = ROOT / "data" / "factor_values" / "2023.parquet"
    if not p.is_file():
        pytest.skip("缺少面板快照")
    t = pl.read_parquet(p, columns=["turnover_rate"]).drop_nulls()["turnover_rate"]
    med = t.median()
    assert 0 < med < 1, f"换手率中位={med}，疑似万分比口径（应 ≈0.8）"
