"""B1/B2/B3：库内启用信号的 5-offset 无偏回测 → 筛选 → 候选子集。

数据来源（只读）：`data/factor_values/YYYY.parquet`（TSP 面板产物，含全部所需指标）。
信号列由本工程按信号定义向量化求值；**不调用任何会写盘的 TSP 接口**（详见 ASSUMPTIONS.md）。

口径（ASSUMPTIONS.md CONFLICT-2/3）：
  - offset = 调仓网格相位，`bar_index % 5 == offset` 才允许开新 cohort；5 相位取均值
  - IS  = 2020-01-01 ~ 2024-12-31；OOS = 2025-01-01 ~ 2026-12-16
  - 成本：fees 0.0002 + slippage 5bps，往返各一次；close_t 撮合；单 cohort 最多 20 只

运行（backend venv，需 polars/numpy）:
    ../backend/.venv/bin/python scripts/backtest_signals.py [--max-symbols N]
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import polars as pl

BRIDGE = Path(__file__).resolve().parents[1]
PROJECT = BRIDGE.parent
sys.path.insert(0, str(BRIDGE))

from bridge.runner import load_pool  # noqa: E402
from bridge.signals import SignalDef, classify, parse_signals  # noqa: E402
from bridge.tsp_client import TspClient  # noqa: E402

OUT = BRIDGE / "out"
YEARS = range(2020, 2027)
IS_START, IS_END = "2020-01-01", "2024-12-31"
OOS_START, OOS_END = "2025-01-01", "2026-12-16"
HOLD, MAX_POS = 20, 20
FEES, SLIP = 0.0002, 0.0005
COST_RATE = (FEES + SLIP) * 2          # 往返
OFFSETS = (0, 1, 2, 3, 4)

CMP = {
    ">": lambda a, b: a > b,
    "<": lambda a, b: a < b,
    ">=": lambda a, b: a >= b,
    "<=": lambda a, b: a <= b,
    "==": lambda a, b: a == b,
    "!=": lambda a, b: a != b,
}


class MissingFieldError(Exception):
    """信号条件引用了面板里没有的字段（例如 ext_*），无法求值。"""


def _field_name(v) -> str:
    s = str(v)
    return s[len("field:"):] if s.startswith("field:") else s


def _is_num(v) -> bool:
    if isinstance(v, (int, float)):
        return True
    try:
        float(str(v))
        return True
    except ValueError:
        return False


def _side(v, days: int, columns: set[str]):
    if isinstance(v, (int, float)) or _is_num(v):
        return pl.lit(float(v))
    name = _field_name(v)
    if name not in columns:
        raise MissingFieldError(name)
    return pl.col(name).shift(days).over("symbol")


def signal_expr(defn: SignalDef, columns: set[str]) -> pl.Expr:
    if not defn.conditions:
        raise MissingFieldError("no-conditions")
    parts = []
    for c in defn.conditions:
        op = CMP.get(str(c.get("op") or ""))
        if op is None:
            raise MissingFieldError(f"unsupported-op:{c.get('op')}")
        left = _side(c.get("left"), int(c.get("leftDays") or 0), columns)
        right = _side(c.get("right"), int(c.get("rightDays") or 0), columns)
        parts.append(op(left, right))
    return pl.all_horizontal(parts).fill_null(False)


def load_panel(pool: list[str], needed: set[str]) -> tuple[pl.DataFrame, list[str]]:
    frames, missing_years = [], []
    for y in YEARS:
        p = PROJECT / "data" / "factor_values" / f"{y}.parquet"
        if not p.is_file():
            missing_years.append(str(y))
            continue
        avail = set(pl.read_parquet_schema(p).keys())
        use = ["symbol", "date"] + [c for c in needed if c in avail]
        frames.append(pl.read_parquet(p, columns=use))
    df = pl.concat(frames, how="diagonal_relaxed")
    df = df.filter(pl.col("symbol").is_in(pool))
    df = df.with_columns(pl.col("date").cast(pl.String).alias("date"))
    return df.sort(["symbol", "date"]), missing_years


def simulate(
    ret: np.ndarray, hit: np.ndarray, offset: int, hold: int = HOLD, max_pos: int = MAX_POS,
    tranche: int = 5,
) -> tuple[np.ndarray, int]:
    """cohort 平均法：相位网格日建仓，等权持有 hold 日，组合日收益 = 活跃 cohort 均值。

    tranche=5（默认）→ 每 5 日建一个 cohort，最多 4 个重叠（等价 1/4 资金滚动调仓）。
    tranche=hold → 全仓一次性调仓（标准 rebal-period 口径）。
    """
    n_days = ret.shape[0]
    ret_sum = np.zeros(n_days)
    cnt_arr = np.zeros(n_days)
    trades = 0
    for t in range(0, n_days - 1):
        if (t - offset) % tranche != 0:
            continue
        members = np.flatnonzero(hit[t])
        if members.size == 0:
            continue
        if members.size > max_pos:
            members = members[:max_pos]
        end = min(t + 1 + hold, n_days)
        block = ret[t + 1:end][:, members]
        if block.size == 0:
            continue
        # 显式算均值，避免 np.nanmean 对全 NaN 切片告警；无数据的标的按 0 收益处理
        cnt = np.sum(~np.isnan(block), axis=1)
        sums = np.nansum(block, axis=1)
        m = np.where(cnt > 0, sums / np.maximum(cnt, 1), 0.0)
        m[0] -= COST_RATE
        ret_sum[t + 1:end] += m
        cnt_arr[t + 1:end] += 1
        trades += 1
    port = np.where(cnt_arr > 0, ret_sum / np.maximum(cnt_arr, 1), 0.0)
    return port, trades


def metrics(port: np.ndarray, dates: np.ndarray, start: str, end: str) -> dict:
    mask = (dates >= start) & (dates <= end)
    p = port[mask]
    if p.size < 20:
        return {"cagr": np.nan, "mdd": np.nan, "sharpe": np.nan}
    nav = np.concatenate([[1.0], np.cumprod(1.0 + p)])   # 前置初始净值，避免首日亏损被吞
    peak = np.maximum.accumulate(nav)
    mdd = float(np.min(nav / peak - 1.0))
    years = p.size / 252.0
    final = nav[-1]
    cagr = float(final ** (1 / years) - 1) if years > 0 and final > 0 else np.nan
    sd = float(np.std(p, ddof=1))
    sharpe = float(np.mean(p) / sd * np.sqrt(252)) if sd > 0 else np.nan
    return {"cagr": cagr, "mdd": mdd, "sharpe": sharpe}


def apply_exposure(port: np.ndarray, w: np.ndarray) -> np.ndarray:
    """把暴露度序列作用到策略日收益（A：允许现金）。

    因果约定：`w[t]` 由 t 日收盘信息决定，作用于 t+1 日收益（`port[t+1]`）。
    `w ≡ 1` 时输出与输入逐位相同（回归容差 0 误差）。
    """
    out = np.zeros_like(port)
    if port.size > 1 and w.size == port.size:
        out[1:] = port[1:] * w[:-1]
    return out


def _mean(vals: list[float]) -> float | None:
    arr = [v for v in vals if v == v]      # 去 NaN
    return float(np.mean(arr)) if arr else None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-symbols", type=int, default=0)
    ap.add_argument("--hold", type=int, default=HOLD)
    ap.add_argument("--max-pos", type=int, default=MAX_POS)
    a = ap.parse_args()

    OUT.mkdir(parents=True, exist_ok=True)
    pool = load_pool()
    if a.max_symbols:
        pool = pool[: a.max_symbols]

    defs = [d for d in parse_signals(TspClient().signals()) if d.enabled]
    print(f"[B1] 启用信号 {len(defs)} 个 | 股票池 {len(pool)} 只", flush=True)

    needed: set[str] = {"close"}
    for d in defs:
        for c in d.conditions:
            for side in ("left", "right"):
                v = c.get(side)
                if v is not None and not _is_num(v):
                    needed.add(_field_name(v))

    df, missing_years = load_panel(pool, needed)
    print(f"[B1] 面板 {df.height} 行 × {df.width} 列 | "
          f"{df['symbol'].n_unique()} 标的 | {df['date'].min()} ~ {df['date'].max()}", flush=True)
    if missing_years:
        print(f"[warn] 缺年份: {missing_years}")

    # 建索引矩阵
    dates = np.array(sorted(df["date"].unique().to_list()))
    symbols = sorted(df["symbol"].unique().to_list())
    d_map = {d: i for i, d in enumerate(dates)}
    s_map = {s: i for i, s in enumerate(symbols)}
    d_idx = np.array([d_map[d] for d in df["date"].to_list()])
    s_idx = np.array([s_map[s] for s in df["symbol"].to_list()])
    close = np.full((dates.size, len(symbols)), np.nan)
    close[d_idx, s_idx] = df["close"].to_numpy().astype(float)
    ret = np.full_like(close, np.nan)
    ret[1:] = close[1:] / close[:-1] - 1.0

    cols = set(df.columns)
    rows: list[dict] = []
    for i, d in enumerate(defs, 1):
        side, status = classify(d)
        row: dict = {
            "signal_id": d.id, "name": d.name, "kind": d.kind,
            "side": side, "status": status,
            "hold": a.hold, "max_pos": a.max_pos, "offset_count": len(OFFSETS),
            "evaluable": True, "reason": "",
        }
        try:
            expr = signal_expr(d, cols)
        except MissingFieldError as e:
            row.update({"evaluable": False, "reason": f"字段缺失/不支持: {e}"})
            rows.append(row)
            continue

        hit_col = df.select(expr.alias("hit"))["hit"].to_numpy()
        hit = np.zeros((dates.size, len(symbols)), dtype=bool)
        hit[d_idx, s_idx] = hit_col.astype(bool)

        # 语义：买入信号 → 命中即建仓（entry）；卖出信号 → 命中即**规避**
        # （exit overlay：在未命中的标的里建仓，衡量该信号的风险规避价值）。
        # 无方向信号只作参考，不参与筛选。
        if side == "buy":
            use_hit, test_mode = hit, "entry"
        elif side == "sell":
            use_hit, test_mode = ~hit, "exit_overlay"
        else:
            use_hit, test_mode = hit, "reference"
        row["test_mode"] = test_mode

        is_c, is_m, is_s, is_t, oos_c, oos_m, oos_s, oos_t = [], [], [], [], [], [], [], []
        for k in OFFSETS:
            port, trades = simulate(ret, use_hit, k, a.hold, a.max_pos)
            mi = metrics(port, dates, IS_START, IS_END)
            mo = metrics(port, dates, OOS_START, OOS_END)
            mf = metrics(port, dates, IS_START, OOS_END)
            is_c.append(mi["cagr"])
            is_m.append(mi["mdd"])
            is_s.append(mi["sharpe"])
            oos_c.append(mo["cagr"])
            oos_m.append(mo["mdd"])
            oos_s.append(mo["sharpe"])
            is_t.append(trades)
            oos_t.append(trades)
            row[f"is_sharpe_o{k}"] = None if mi["sharpe"] != mi["sharpe"] else round(mi["sharpe"], 4)
            row[f"oos_sharpe_o{k}"] = None if mo["sharpe"] != mo["sharpe"] else round(mo["sharpe"], 4)
            row[f"mdd_o{k}"] = None if mf["mdd"] != mf["mdd"] else round(mf["mdd"], 4)
            row[f"cagr_o{k}"] = None if mf["cagr"] != mf["cagr"] else round(mf["cagr"], 4)

        full_mdd = _mean([row[f"mdd_o{k}"] if row[f"mdd_o{k}"] is not None else np.nan
                          for k in OFFSETS])
        row.update({
            "CAGR": _mean([row[f"cagr_o{k}"] if row[f"cagr_o{k}"] is not None else np.nan
                           for k in OFFSETS]),
            "MDD": full_mdd,
            "Sharpe": _mean(is_s),
            "trades": _mean([float(t) for t in is_t]),
            "sample_out": _mean(oos_s),
            "is_cagr": _mean(is_c), "is_mdd": _mean(is_m),
            "oos_cagr": _mean(oos_c), "oos_mdd": _mean(oos_m),
            "oos_sharpe_min": _mean([min([v for v in oos_s if v == v])]) if any(
                v == v for v in oos_s) else None,
            "offsets": "0,1,2,3,4",
        })
        rows.append(row)
        if i % 20 == 0 or i == len(defs):
            print(f"  {i}/{len(defs)} 完成", flush=True)

    # ── 写 CSV ──
    cols_order = [
        "signal_id", "name", "kind", "side", "status", "test_mode",
        "evaluable", "reason",
        "CAGR", "MDD", "Sharpe", "trades", "sample_out", "offsets", "offset_count",
        "is_cagr", "is_mdd", "oos_cagr", "oos_mdd", "oos_sharpe_min", "hold", "max_pos",
    ] + [f"{p}_o{k}" for k in OFFSETS for p in ("is_sharpe", "oos_sharpe", "mdd", "cagr")]
    csv = OUT / "signal_backtest.csv"
    pl.DataFrame(rows).select([c for c in cols_order if c in rows[0]]).write_csv(csv)
    print(f"[B1] 写入 {csv} ({len(rows)} 行)")

    # ── B2：筛选 ──
    cand, top = [], []
    for r in rows:
        if not r.get("evaluable") or r.get("MDD") is None or r.get("sample_out") is None:
            continue
        if r.get("side") not in ("buy", "sell"):
            continue                       # 无方向信号（占位/纯量能）不参与筛选
        mdd, so = r["MDD"], r["sample_out"]
        ok = (abs(mdd) <= 0.15) and (so > 1.0)
        mdd_over = max(0.0, abs(mdd) - 0.15)
        sharpe_short = max(0.0, 1.0 - so)
        gap = mdd_over / 0.15 + sharpe_short
        item = {"signal_id": r["signal_id"], "side": r.get("side"),
                "MDD": round(mdd, 4), "sample_out": round(so, 4),
                "Sharpe": r["Sharpe"], "CAGR": r["CAGR"],
                "mdd_over_pp": round(mdd_over * 100, 2),
                "sharpe_short": round(sharpe_short, 3),
                "gap": round(gap, 4), "meets": ok}
        (cand if ok else top).append(item)
    top10 = sorted(top, key=lambda x: x["gap"])[:10]

    un_ev = [r for r in rows if not r.get("evaluable")]
    validated = {
        "generated_at": datetime.now(UTC).astimezone().isoformat(),
        "criteria": {"MDD_abs_max": 0.15, "sample_out_sharpe_min": 1.0},
        "universe": {"symbols": len(symbols),
                     "signals_total": len(rows),
                     "signals_evaluable": sum(1 for r in rows if r.get("evaluable")),
                     "signals_unevaluable": len(un_ev)},
        "coverage": {
            "note": "不可评估 = 信号条件引用的字段不在 factor_values 面板中"
                    "（多为已不存在的 ext_* 研究表产物），已如实计入 CSV 的 evaluable/reason 列",
            "unevaluable_signals": [r["signal_id"] for r in un_ev],
        },
        "windows": {"is": [IS_START, IS_END], "oos": [OOS_START, OOS_END]},
        "hold": a.hold, "max_pos": a.max_pos, "offsets": list(OFFSETS),
        "solution_found": bool(cand),
        "candidates": cand,
        "top10_closest": top10,
        "conclusion": (
            f"有 {len(cand)} 个信号同时满足 MDD<=15% 且样本外 Sharpe>1"
            if cand else
            "MDD<=15% 无解：无任何信号同时满足 MDD<=15% 与样本外 Sharpe>1；"
            "最接近的 top10 见 top10_closest（gap = MDD 超出比例 + Sharpe 不足比例）"
        ),
    }
    vp = OUT / "validated_signals.json"
    vp.write_text(json.dumps(validated, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[B2] 候选 {len(cand)} 个 | {validated['conclusion']}")
    print(f"[B3] 写入 {vp}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())