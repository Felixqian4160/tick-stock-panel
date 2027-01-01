"""R35：估值数据路线（Tushare daily_basic）的合成语义与结果结构不变量。

为什么要有这组测试：
  1. `blend()` 的宇宙一致性——首版实现在 baseline score 为 NaN 处回退取估值腿，
     把宇宙从每日 ~41 只扩到 ~1249 只；指纹是 H01(50/50) 与 H02(25/75)
     给出**逐位相同**的 OOS 指标（权重没生效）。
  2. 预注册结构必须可机器核对：10 条假设、N=10、结果全部 < 10× 达标线。
  3. 估值字段方向：低估值（高 EP/BP/SP）= 高分，符号写反会静默变成「买最贵」。

纯逻辑测试（合成小数据），不碰 data/，秒级完成。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parents[1]
SCRIPTS = HERE / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from r35_valuation_lab import blend, nanmean_stack, restrict  # noqa: E402


def test_blend_weights_must_matter():
    """权重必须生效：50/50 与 25/75 的结果不能逐位相同。

    反例（修复前）：R35 首版 H01 与 H02 的 OOS 指标完全同值（−2.06%/−5.90%/−0.349），
    因为 blend 在 a 为 NaN 时回退取 b，使 wa 在多数格子上不起作用。
    """
    a = np.array([[0.9, 0.8, 0.7, 0.6, 0.5]])
    b = np.array([[0.1, 0.2, 0.3, 0.4, 0.5]])
    assert not np.allclose(blend(a, b, 0.5), blend(a, b, 0.75))


def test_blend_does_not_expand_universe():
    """a 为 NaN（不在 baseline 宇宙）→ 结果 NaN，不被 b 扩宇宙。"""
    a = np.array([[1.0, 2.0, np.nan, np.nan]])
    b = np.array([[0.5, np.nan, 9.0, 3.0]])
    out = blend(a, b, 0.5)
    assert np.isnan(out[0, 2]) and np.isnan(out[0, 3])
    assert np.isfinite(out[0, 0]) and np.isfinite(out[0, 1])


def test_restrict_keeps_only_universe():
    s = np.array([[1.0, 2.0, 3.0]])
    u = np.array([[True, False, True]])
    out = restrict(s, u)
    assert out[0, 0] == 1.0 and np.isnan(out[0, 1]) and out[0, 2] == 3.0


def test_nanmean_stack_skips_nan_and_all_nan_is_nan():
    x = np.array([[1.0, np.nan, np.nan]])
    y = np.array([[3.0, 5.0, np.nan]])
    out = nanmean_stack([x, y])
    assert out[0, 0] == pytest.approx(2.0)
    assert out[0, 1] == pytest.approx(5.0)
    assert np.isnan(out[0, 2])


def test_ep_sign_is_low_valuation_high_score():
    """EP = 1/pe_ttm：PE 越小 EP 越大 → 低估值得高分（方向不可反）。"""
    pe = np.array([[5.0, 50.0]])
    ep = np.where(np.isfinite(pe) & (pe > 0), 1.0 / np.maximum(pe, 1e-9), np.nan)
    assert ep[0, 0] > ep[0, 1]


def test_r35_results_shape_and_target_not_met():
    p = HERE / "out" / "r35_valuation_results.json"
    if not p.is_file():
        pytest.skip("r35 结果未跑（out/r35_valuation_results.json 不存在）")
    d = json.loads(p.read_text(encoding="utf-8"))
    assert d["n_trials"] == 10
    assert len(d["results"]) == 10
    assert d["baseline"]["oos"]["calmar"] == pytest.approx(1.3297, abs=2e-3)
    assert max(r["oos"]["calmar"] for r in d["results"]) < 13.30
    for r in d["results"]:
        dsr = r["dsr"]["dsr"] if isinstance(r["dsr"], dict) else r["dsr"]
        assert dsr < 0.95
    # 首版 bug 的指纹：H01 与 H02 不得再逐位同值
    by = {r["name"]: r for r in d["results"]}
    assert by["H01_val_50"]["oos"]["cagr"] != pytest.approx(
        by["H02_val_25"]["oos"]["cagr"], abs=1e-12)


def test_r35_prereg_sections_frozen_structure():
    t = (HERE / "PREREG_VALUATION_R35.md").read_text(encoding="utf-8")
    for sec in ("## 2. 冻结的测量口径", "## 3. 预注册假设",
                "## 4. 判定规则", "## 8. 结果", "## 9. 数字自更正"):
        assert sec in t
    for i in range(1, 11):
        assert f"H{i:02d}" in t
