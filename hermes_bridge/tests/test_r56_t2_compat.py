"""R56：T2 时间方向守卫的升级兼容层（v0.5.3 搬包后遗失的本地补丁）。

不变量：
  1. 12 个「完全后向」的因子必须能通过 T2 守卫编译（否则 rebuild 面板少 12 列）；
  2. 守卫本身不能放水：shift(-1)/center=True/backward_fill 等仍必须被 E215 拒。
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
BACKEND = HERE.parent / "backend"

pytest.importorskip("polars")

if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

# 12 个曾被 E215 拒注册的因子（2026-12-28 前在 data/user_data/custom_factors 里搜不到）
BLOCKED_IDS = [
    "uf_acad_p_season", "uf_alpha101_084", "uf_alpha_custom_kurt_filter",
    "uf_gith_kurt21_returns", "uf_gith_pvcorr_21", "uf_talib_beta",
    "uf_talib_correl", "uf_talib_covar", "uf_talib_linearreg_angle",
    "uf_mid_a052_tsrv", "uf_mid_quan_bp_corr", "uf_mid_quan_hfpv_corr",
]

BAD_SOURCES = [
    'ctx.col("close").shift(-1)',
    'ctx.col("close").rolling_mean(3, center=True)',
    'ctx.col("close").fill_null(strategy="backward")',
]


def test_compat_install_is_idempotent_and_restores_names():
    import app.factors  # noqa: F401  触发 compat
    from tivelo_backtest.research import py_expr as p

    assert "rolling_corr" in p._WINDOW_METHODS
    assert "rolling_kurtosis" in p._WINDOW_METHODS
    assert "rolling_rank" in p._WINDOW_METHODS
    assert "month" in p._ROW_METHODS
    assert "arctan" in p._ROW_METHODS
    # 再装一次不报错
    from app.factors.t2_compat import install

    install()


def test_twelve_blocked_factors_compile_after_compat():
    import json

    import app.factors  # noqa: F401
    from app.factors.py_expr import compile_python_expression

    d = HERE.parent / "data" / "user_data" / "custom_factors"
    for fid in BLOCKED_IDS:
        p = d / f"{fid}.json"
        if not p.is_file():
            pytest.skip(f"缺定义 {fid}")
        src = json.loads(p.read_text(encoding="utf-8")).get("formula", "")
        r = compile_python_expression(src)
        assert r.ok, f"{fid}: {[e.code + ':' + e.message for e in r.errors]}"


@pytest.mark.parametrize("src", BAD_SOURCES)
def test_guard_still_rejects_future_observations(src):
    import app.factors  # noqa: F401
    from app.factors.py_expr import compile_python_expression

    r = compile_python_expression(src)
    assert not r.ok
    assert "E215" in {e.code for e in r.errors}
