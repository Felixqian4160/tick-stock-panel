"""TSP 字段契约 —— 全局唯一真源。

所有 provider / 指标 / 因子 / 策略只准从这里取字段名和换算系数,
不准在各自代码里再写一遍 *100 / *1000。

━━━ 契约 (canonical) ━━━
  volume        股      A股最小交易单位 100 股, 存股不存手, 避免 floor 丢精度
  amount        元
  symbol        600519.SH        代码.交易所
  code          600519           纯 6 位代码 (字符串)
  turnover_rate 百分比 (%)       5.0 表示 5%

━━━ 原始字段 (raw, 只读留档, 永不覆盖) ━━━
  vol_hand      手      源站原始成交量
  amount_kcny   千元    源站原始成交额 (Tushare 等)
  amount_wan    万元    源站原始成交额 (腾讯实时等)
  symbol_raw    源站原始代码字符串, 例如 sh600519 / sz000001 / 600519

为什么要留 raw:
  换源后单位口径会变。只留翻译后的值, 事后无法判断是源错了还是换算错了。
  保留 raw 后, 任何一天都能用 amount / (vol_hand * 100 * price) ≈ 1.0 自证。
"""

from __future__ import annotations

import polars as pl

# ── 契约字段名 ──────────────────────────────────────────────
F_SYMBOL = "symbol"
F_CODE = "code"
F_VOLUME = "volume"
F_AMOUNT = "amount"
F_TURNOVER = "turnover_rate"

# ── 原始字段名 ──────────────────────────────────────────────
R_VOL_HAND = "vol_hand"
R_AMOUNT_KCNY = "amount_kcny"
R_AMOUNT_WAN = "amount_wan"
R_SYMBOL = "symbol_raw"

# ── 换算系数: 原始单位 → 契约单位 ───────────────────────────
HAND_TO_SHARE = 100.0        # 1 手 = 100 股
KCNY_TO_YUAN = 1_000.0       # 1 千元 = 1000 元
WAN_TO_YUAN = 10_000.0       # 1 万元 = 10000 元

# ── 单位自证比率 (amount / (volume * price)) ────────────────
UNIT_RATIO_LO = 0.5
UNIT_RATIO_HI = 5.0


def hand_to_share(col: str = R_VOL_HAND) -> pl.Expr:
    """手 → 股。契约 volume 由此产生。"""
    return (pl.col(col).cast(pl.Float64, strict=False) * HAND_TO_SHARE).alias(F_VOLUME)


def kcny_to_yuan(col: str = R_AMOUNT_KCNY) -> pl.Expr:
    """千元 → 元。"""
    return (pl.col(col).cast(pl.Float64, strict=False) * KCNY_TO_YUAN).alias(F_AMOUNT)


def wan_to_yuan(col: str = R_AMOUNT_WAN) -> pl.Expr:
    """万元 → 元。"""
    return (pl.col(col).cast(pl.Float64, strict=False) * WAN_TO_YUAN).alias(F_AMOUNT)


def vwap(amount_col: str = F_AMOUNT, volume_col: str = F_VOLUME) -> pl.Expr:
    """成交均价 = 成交额(元) / 成交量(股)。

    两个列都必须是契约口径。若 volume 是手, 结果会大 100 倍 —— 用
    assert_units() 先验。
    """
    return pl.when(pl.col(volume_col) > 0).then(
        pl.col(amount_col).cast(pl.Float64, strict=False)
        / pl.col(volume_col).cast(pl.Float64, strict=False)
    ).otherwise(None)


def code_from_symbol(col: str = F_SYMBOL) -> pl.Expr:
    """600519.SH → 600519"""
    return pl.col(col).cast(pl.Utf8).str.split(".").list.first().alias(F_CODE)


def assert_units(df: pl.DataFrame, price_col: str = "close", name: str = "") -> dict:
    """校验一帧数据的 volume/amount 是否符合契约 (股/元)。

    返回 {'ok': bool, 'median': float, 'p05':..., 'p95':..., 'rows': int}
    判定基准: amount / (volume * price) 应落在 [0.5, 5]。
    """
    need = {F_VOLUME, F_AMOUNT, price_col}
    if not need.issubset(set(df.columns)):
        return {"ok": False, "reason": f"缺列 {sorted(need - set(df.columns))}"}

    d = df.select([F_VOLUME, F_AMOUNT, price_col]).filter(
        (pl.col(F_VOLUME) > 0) & (pl.col(F_AMOUNT) > 0) & (pl.col(price_col) > 0)
    )
    if d.height == 0:
        return {"ok": False, "reason": "全空"}

    r = d[F_AMOUNT] / (d[F_VOLUME] * d[price_col])
    med = float(r.quantile(0.5))
    ok = UNIT_RATIO_LO <= med <= UNIT_RATIO_HI
    return {
        "ok": ok,
        "median": round(med, 6),
        "p05": round(float(r.quantile(0.05)), 6),
        "p95": round(float(r.quantile(0.95)), 6),
        "rows": d.height,
        "name": name,
    }
