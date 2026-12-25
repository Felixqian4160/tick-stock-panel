"""回归测试：`uf_acad_v_bm` 必须是真正的账面市值比（I25）。

事故（2026-12-25）：
  该因子声明为「学术 v_bm: 账面市值比」，但 v1 的公式是 `pb_latest / close`。
  而 `pb_latest = 收盘价 / 每股净资产`（backend/app/backtest/fundamentals.py 的
  `{"column": "bps", "price_ratio": True}`），所以

      pb_latest / close = (close/bps) / close = 1 / bps

  即「每股净资产的倒数」，量纲 1/元，**不是**无量纲的账面市值比。
  真 B/M = bps / close = 1 / pb_latest。两者差 close² 倍：
  高价股的 1/bps 会被系统性压低，跨股票不可比 —— 若拿去做横截面投票会引入价格偏差。

  实测（2026 年 188,081 行）：旧值与 pb_latest/close 差 0.0；隐含 bps 中位 8.69 元/股。

不变量 I25：
  `uf_acad_v_bm` ≡ `1 / pb_latest`（最大绝对差 0），且无量纲。
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

pytest.importorskip("polars")
import polars as pl  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
DEF = REPO / "data" / "user_data" / "custom_factors" / "uf_acad_v_bm.json"
PANEL_DIR = REPO / "data" / "factor_values"


def _defn() -> dict:
    return json.loads(DEF.read_text(encoding="utf-8"))


def test_definition_is_reciprocal_of_pb_not_pb_over_close():
    """定义必须是 pb_latest 的倒数，不能再是 pb_latest/close。"""
    d = _defn()
    f = d["formula"]
    assert "pb_latest" in f
    # 不能出现除以 close（那正是 1/bps 的错误形态）
    assert "/ ctx.col(\"close\")" not in f and "/ctx.col(\"close\")" not in f, (
        f"公式仍是 pb_latest/close = 1/bps（量纲 1/元，非 B/M）: {f}"
    )
    # 必须体现「取倒数」语义
    assert f.strip().startswith("(1.0 /") or "1.0 /" in f or "1/" in f.replace(" ", ""), f
    assert d.get("version", 1) >= 2, "修正后 version 应 >= 2（缓存键含 version）"


def test_definition_declares_dimensionless():
    d = _defn()
    assert "无量纲" in d["description"] or "无量纲" in d.get("units", ""), (
        "账面市值比必须声明为无量纲；旧描述把它当成 1/bps 会误导下游"
    )


def test_panel_values_equal_inverse_pb():
    """面板值必须逐位等于 1/pb_latest（同一年抽样，最大绝对差 0）。"""
    p = PANEL_DIR / "2026.parquet"
    if not p.exists():
        pytest.skip("无 2026 面板")
    d = pl.read_parquet(p, columns=["symbol", "date", "pb_latest", "uf_acad_v_bm"]).drop_nulls()
    if d.height == 0:
        pytest.skip("2026 面板该列全空")
    mx = d.select(
        (pl.col("uf_acad_v_bm") - 1.0 / pl.col("pb_latest")).abs().max()
    ).item()
    assert mx is not None and mx < 1e-9, f"uf_acad_v_bm 与 1/pb_latest 最大绝对差 {mx}，应为 0"


def test_panel_values_are_dimensionless_scale():
    """量纲自检：B/M 的中位数应落在 (0, 2) 量级，而不是 1/bps 的 0.1 量级。"""
    p = PANEL_DIR / "2026.parquet"
    if not p.exists():
        pytest.skip("无 2026 面板")
    s = pl.read_parquet(p, columns=["uf_acad_v_bm"])["uf_acad_v_bm"].drop_nulls()
    if s.len() == 0:
        pytest.skip("该列全空")
    med = float(s.median())
    # A 股 PB 中位约 2.4 → B/M 中位约 0.42；1/bps 会落在 0.1 附近
    assert 0.2 < med < 1.0, (
        f"uf_acad_v_bm 中位 {med}，超出账面市值比合理区间 (0.2,1.0)；"
        "若约 0.1 说明还是 1/bps 的旧口径"
    )
