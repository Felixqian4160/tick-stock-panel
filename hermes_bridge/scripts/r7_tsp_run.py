"""R7 TSP 复现 ②③：把「宇宙 + 打分 + 双闸门暴露」落地为 TSP 原生策略并回测。

落地方案（逐组件对照模拟器）：
  1. 打分      —— 复用模拟器复合分矩阵（out/_score_icw_w20.npy → ext_data/hb_r7_score）。
                  TSP 侧 SCORING = {"ext_hb_r7_score_score": 1.0}（min-max 单调变换，
                  排序与模拟器分位 rank 一致）。→ 与模拟器**同一打分**，非近似。
  2. 宇宙      —— filter_history：float_shares×close 截面 rank 取前 150（传入 symbols=1337
                  面板清单，故等价「面板内最小市值 150 ∩ 813 池」）。
  3. 双闸门    —— filter_history 内用**帧内 close/ma20 现算** breadth20 与 mom60
                  （与模拟器同公式、同因果滞后），按 min 阶梯得 gate ∈ {0, 0.3, 1.0}，
                  再按候选数 round(gate×max_positions) 截断候选 ——
                  因引擎单票金额 = equity×max_exposure/max_positions，候选数 N
                  ⇒ 实际暴露 ≈ N/max_positions，与模拟器 w[t] 等价。
  4. 逆波动    —— **TSP 原生不支持**：v0.4.4 引擎把单票金额钳在 equity/max_positions
                  （simulator.py:2536 target_position_value），权重接口无法突破 → 记为 GAP，
                  本复现用等权（=消融 b2 形态），报告如实标注。
  5. 相位分散  —— TSP 为事件驱动 + MAX_HOLD_DAYS=20 的滚动换仓（每 20 日一个 cohort
                  自然错开），等价于「相位分散」形态，而非固定 20 日网格。

用法: ../backend/.venv/bin/python scripts/r7_tsp_run.py [--start 2025-01-01]
"""
from __future__ import annotations

import argparse
import json
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

BRIDGE = Path(__file__).resolve().parents[1]
OUT = BRIDGE / "out"
BASE = "http://127.0.0.1:3018"
SID = "custom_hb_r7_full"

STRATEGY_CODE = '''"""hermes_bridge R7：小市值宇宙 + 复合分 + 双闸门暴露（TSP 原生复现）。

打分列 ext_hb_r7_score_score 由 hermes_bridge 直写 ext_data（与模拟器同一矩阵）。
宇宙 = float_shares×close 截面最小 150（调用方传入 1337 面板清单）。
双闸门 = min(宽度20阶梯, 市场动量60阶梯)，用候选数 round(gate*max_positions) 表达暴露。
"""
import polars as pl

SCORING = {"ext_hb_r7_score_score": 1.0}

META = {
    "id": "custom_hb_r7_full",
    "name": "hermes_bridge R7 (score+universe+dual gate)",
    "description": "小市值宇宙 + ICW 复合分 + 双闸门暴露（候选数表达），逆波动不支持故等权",
    "tags": ["hermes_bridge", "r7"],
    "asset_types": ["stock"],
    "timeframes": ["1d"],
    "basic_filter": {"min_price": 0.0},
    # 关键：引擎用 META["scoring"] 计算 entry_score（不是模块级 SCORING 常量）；
    # 上轮漏写导致所有 entry_score=0、排序退化为代码序，必须显式写入。
    "scoring": {"ext_hb_r7_score_score": 1.0},
    "order_by": "score",
    "descending": True,
}

ENTRY_SIGNALS = []
EXIT_SIGNALS = []
MAX_HOLD_DAYS = 20
STOP_LOSS = None
TAKE_PROFIT = None
TRAILING_STOP = None
EXIT_ON_REGIME = []

REQUIRED_FEATURES = ["close", "ma20", "ext_hb_r7_score_score"]

MAX_POS = 50
B_HI, B_LO = 0.65, 0.20
M_HI, M_LO = 0.0, -0.10
L1 = 0.30

RULES = """
1. 宇宙: 由打分列定义 —— ext_hb_r7_score_score 非空即属于「面板内最小市值 150 ∩ 813 池」，
   该口径已在打分矩阵构建时按 PIT log_float_mv 落定（TSP 侧不再二次推导，避免口径漂移）。
2. 打分: ext_hb_r7_score_score（|IC| 加权 top-25 分位 rank 合成）。
3. 暴露: gate = min(breadth20 阶梯, mom60 阶梯)，候选数 = round(gate×50)。
4. 换手: MAX_HOLD_DAYS=20，引擎滚动补仓。
"""


def filter_history(df: pl.DataFrame, params: dict) -> pl.DataFrame:
    if df.is_empty() or "date" not in df.columns:
        return df
    need = {"close", "ma20", "ext_hb_r7_score_score"}
    missing = need - set(df.columns)
    if missing:
        raise ValueError(f"filter_history 缺少必需列: {sorted(missing)}")

    # ── 市场状态（用全帧 1337 只算，与模拟器 breadth 口径一致）──
    mkt = (
        df.with_columns((pl.col("close") / pl.col("close").shift(1).over("symbol") - 1).alias("_r"))
        .group_by("date")
        .agg(
            (pl.col("close") > pl.col("ma20")).mean().alias("br"),
            pl.col("_r").mean().alias("r"),
        )
        .sort("date")
        .with_columns(
            pl.col("br").rolling_mean(20, min_samples=5).shift(1).alias("b20"),
            (1.0 + pl.col("r").fill_null(0.0)).cum_prod().alias("_nav"),
        )
        .with_columns((pl.col("_nav").shift(1) / pl.col("_nav").shift(61) - 1).alias("mom"))
        .with_columns(
            pl.when(pl.col("b20") > B_HI).then(1.0)
            .when(pl.col("b20") > B_LO).then(L1).otherwise(0.0).alias("gb"),
            pl.when(pl.col("mom") > M_HI).then(1.0)
            .when(pl.col("mom") > M_LO).then(L1).otherwise(0.0).alias("gm"),
        )
        .with_columns(pl.min_horizontal("gb", "gm").alias("gate"))
        .with_columns((pl.col("gate") * MAX_POS).round(0).cast(pl.Int32).alias("n_keep"))
    )

    # ── 候选 = 有打分的标的（宇宙已在打分矩阵里落定）──
    d = df.filter(pl.col("ext_hb_r7_score_score").is_not_null())

    # ── 双闸门：按 gate 截断候选数（引擎单票金额 = equity/max_positions ⇒ 暴露 ≈ n/50）──
    d = d.join(mkt.select("date", "n_keep"), on="date", how="left")
    d = d.with_columns(
        pl.col("ext_hb_r7_score_score").rank(method="ordinal", descending=True)
        .over("date").alias("_sr")
    )
    return d.filter(pl.col("_sr") <= pl.col("n_keep")).drop("_sr", "n_keep")
'''


def call(path: str, body: dict | None = None, timeout: int = 1800):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method="POST" if data else "GET",
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def log(rec: dict) -> None:
    p = OUT / "subagent" / "calls.jsonl"
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2025-01-01")
    ap.add_argument("--end", default="2026-12-11")
    a = ap.parse_args()

    (OUT / "r7_tsp_strategy.py").write_text(STRATEGY_CODE, encoding="utf-8")

    # 1) 保存策略（TSP 自己写盘）
    body_save = {"code": STRATEGY_CODE, "strategy_id": SID, "target_source": "custom",
                 "mode": "update", "name": "hermes_bridge R7 full",
                 "description": "R7 原生复现：宇宙+复合分+双闸门"}
    try:
        saved = call("/api/strategies/code/save", body_save)
    except urllib.error.HTTPError as e:
        detail = e.read().decode()[:600]
        if e.code in (400, 404):                # 不存在 → 改 create
            body_save["mode"] = "create"
            saved = call("/api/strategies/code/save", body_save)
        else:
            print("[save] http", e.code, detail)
            return 2
    print("[save]", json.dumps(saved, ensure_ascii=False)[:200])
    log({"ts": datetime.now(UTC).astimezone().isoformat(), "subagent": "main",
         "task": "r7_tsp_save", "strategy_id": SID, "result": "ok"})

    try:
        print("[reload]", json.dumps(call("/api/strategies/reload", {}), ensure_ascii=False)[:300])
    except urllib.error.HTTPError as e:
        print("[reload] http", e.code, e.read()[:400])

    # 2) 回测（symbols 锁到 1337 面板，保证宇宙口径可比）
    import numpy as np
    syms = [str(x) for x in np.load(OUT / "_cache_symbols.npy")]
    body = {
        "strategy_id": SID, "start": a.start, "end": a.end, "symbols": syms,
        "fees_pct": 0.0002, "slippage_bps": 5.0,
        "max_positions": 50, "initial_capital": 1_000_000.0,
        "asset_type": "stock", "mode": "position", "holding_days": 20,
        "matching": "open_t+1",
    }
    try:
        res = call("/api/backtest/strategy/run", body, timeout=2400)
    except urllib.error.HTTPError as e:
        detail = e.read().decode()[:800]
        print("[backtest] http", e.code, detail)
        log({"ts": datetime.now(UTC).astimezone().isoformat(), "subagent": "main",
             "task": "r7_tsp_backtest", "exit_code": e.code, "error": detail})
        return 3

    out = {"generated_at": datetime.now(UTC).astimezone().isoformat(),
           "source": "TSP 原生引擎 /api/backtest/strategy/run",
           "request": {k: v for k, v in body.items() if k != "symbols"},
           "n_symbols": len(syms), "response_keys": sorted(res.keys()), "response": res}
    (OUT / "r7_tsp_backtest.json").write_text(json.dumps(out, ensure_ascii=False, indent=2,
                                                         default=float), encoding="utf-8")
    log({"ts": out["generated_at"], "subagent": "main", "task": "r7_tsp_backtest",
         "strategy_id": SID, "exit_code": 0, "artifact": "out/r7_tsp_backtest.json"})

    stats = res.get("stats") or {}
    print("[keys]", sorted(res.keys()))
    print("[stats]", json.dumps(stats, ensure_ascii=False, default=float)[:900])
    trades = res.get("trades") or []
    print(f"[trades] {len(trades)} 笔 | distinct {len({t.get('symbol') for t in trades})}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
