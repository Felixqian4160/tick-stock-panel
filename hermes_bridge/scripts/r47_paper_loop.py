#!/usr/bin/env python
"""R47 — 闭环模拟交易：驱动 TSP paper 引擎做一次完整的「预测→买入→监测→卖出」。

## 为什么是这个形态（实测依据，不是设计偏好）

1. `backend/app/custom/paper_execution/service.py:260` 明确写「日线数据未更新到当日，
   **不回放历史信号**」→ TSP 的 paper execution 是**只向前推进**的。
2. `paper.create_order()` 里 `created_at = _now_iso()`（真实时钟），API 无法回填时间戳。
3. 因此「历史某天的 paper 闭环」只能用 TSP 自己的引擎函数逐日驱动：
   `paper.create_order`（下单）+ `paper.settle_day(day)`（撮合/除权/定版净值）。
   **台账仍写 TSP 自己的 `data/paper/accounts/<id>/`，不自建账本。**

## 必须披露的口径事实（不得当成「已通过」）

- `created_at` 记录的是**回放执行时刻**，不是模拟决策时刻；真实决策时刻单独记在
  `decision_ledger` 里。两者不同这件事本身写进产物，不隐藏。
- T+1 可用量由 `paper._available_of` 按**真实今天**计算，回放时恒为「全部可卖」
  → **本轮未验证 T+1 约束**（列入覆盖局限）。
- 撮合价 = 引擎语义：`next_open` 用当日 `raw_open`。决策只用决策日及之前数据
  （时间锁强制），成交用次一交易日开盘价 → 因果正确。

## 时间不可逆的双向证明

- 正向：合法数据（≤ 决策时刻）全部放行，拒绝数必须为 **0**。
- 反向：构造越界数据（决策日 +1 天）喂给时间锁，**必须被拒**并落日志。
  只有两个方向都成立，「零拒绝」才构成证据。

用法：
  ../backend/.venv/bin/python scripts/r47_paper_loop.py --account acc_r47loop
输出：hermes_bridge/out/r47_paper_loop.json + out/r47_decision_ledger.jsonl
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parents[1]
REPO = HERE.parent
OUT = HERE / "out"
CST = timezone(timedelta(hours=8))

sys.path.insert(0, str(REPO / "backend"))
from app.strategy import paper  # noqa: E402

DATA = REPO / "data"


# ───────────────────────── 时间锁 ─────────────────────────
@dataclass
class TimeLock:
    """决策时刻闸门：任何 ts > decision_time 的输入被拒并落日志。"""

    decision_time: datetime
    log: Path = OUT / "r47_timelock_rejects.jsonl"
    n_ok: int = 0
    n_reject: int = 0
    rejects: list[dict] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.decision_time.tzinfo is None:
            raise ValueError("decision_time 必须带时区")

    def check(self, ts: datetime, *, source: str, detail: str = "") -> bool:
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=CST)
        if ts <= self.decision_time:
            self.n_ok += 1
            return True
        self.n_reject += 1
        rec = {"decision_time": self.decision_time.isoformat(),
               "rejected_ts": ts.isoformat(), "source": source, "detail": detail}
        self.rejects.append(rec)
        self.log.parent.mkdir(parents=True, exist_ok=True)
        with self.log.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        return False

    def report(self) -> dict:
        return {"decision_time": self.decision_time.isoformat(),
                "n_accepted": self.n_ok, "n_rejected": self.n_reject,
                "rejects": self.rejects[:20]}


def load_grid() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    return (np.load(OUT / "_cache_dates.npy").astype(str),
            np.load(OUT / "_cache_symbols.npy").astype(str),
            np.load(OUT / "_score_icw_w20_u0.npy"))


def score_asof(dates, syms, score, asof: str, top_n: int) -> tuple[str, list[dict]]:
    """只用 asof 及之前的数据（调用方已过时间锁）。"""
    idx = np.flatnonzero(dates <= asof)
    if idx.size == 0:
        raise ValueError(f"{asof} 之前无数据")
    t = int(idx[-1])
    row = score[t]
    ok = np.flatnonzero(np.isfinite(row))
    if ok.size == 0:
        raise ValueError(f"{dates[t]} 无有效分数")
    order = ok[np.argsort(-row[ok])][:top_n]
    return str(dates[t]), [{"symbol": str(syms[i]), "score": float(row[i])}
                           for i in order]


def real_price(symbol: str, asof: str) -> tuple[str, float] | None:
    """取 asof 当日真实成交价（未复权 close），只用 ≤ asof 的行情。"""
    bars = paper.read_daily_bar(DATA, symbol, "stock", asof)
    if bars is None:
        return None
    px = bars.get("close")
    if px is None or not (px > 0):
        return None
    return asof, float(px)


def git_sha() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=REPO,
                              capture_output=True, text=True, timeout=10).stdout.strip()
    except Exception:  # noqa: BLE001
        return "unknown"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--account", default="acc_r47loop")
    ap.add_argument("--decision-date", default="2025-12-24", help="决策日（收盘后决策）")
    ap.add_argument("--buy-date", default="2025-12-25", help="买入成交日（next_open）")
    ap.add_argument("--sell-date", default="2026-01-22", help="卖出决策日")
    ap.add_argument("--top-n", type=int, default=10)
    ap.add_argument("--cash", type=float, default=1_000_000.0)
    ap.add_argument("--submit", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--out-file", default="r47_paper_loop.json",
                    help="输出 JSON 文件名（不加路径；避免覆盖既有证据用）")
    ap.add_argument("--reject-log", default="r47_timelock_rejects.jsonl",
                    help="时间锁拒绝日志文件名（不加路径）")
    args = ap.parse_args()
    if not (args.submit or args.dry_run):
        ap.error("必须显式指定 --dry-run 或 --submit")

    # 账户（幂等）
    acc = paper.get_account(DATA, args.account)
    if acc is None:
        if args.dry_run:
            print(f"[dry-run] 账户 {args.account} 不存在，将创建")
            acc = {"id": args.account, "cash": args.cash, "status": "active",
                   "commission_pct": 0.00025, "stamp_tax_pct": 0.001,
                   "slippage_bps": 5.0}
        else:
            acc = paper.create_account(DATA, args.cash, account_id=args.account,
                                       name="R47 closed-loop")
            print(f"已创建账户 {acc['id']}")
    print(f"账户 {acc['id']} 现金 {acc['cash']:.2f}")

    dates, syms, score = load_grid()

    # ── 决策 1：买入信号 ──
    decision_time = datetime.fromisoformat(f"{args.decision_date}T15:30:00").replace(tzinfo=CST)
    lock = TimeLock(decision_time=decision_time, log=OUT / args.reject_log)
    data_asof, picks = score_asof(dates, syms, score, args.decision_date, args.top_n)
    lock.check(datetime.fromisoformat(f"{data_asof}T15:00:00").replace(tzinfo=CST),
               source="score_matrix", detail=f"data_asof={data_asof}")

    # ── 反向证明：越界数据必须被拒 ──
    # 注意 check() 的返回语义是「是否放行」：True=放行，False=拒绝。
    # 反向控制要求越界数据被拒 → check() 必须返回 False。
    nxt = (datetime.fromisoformat(f"{args.decision_date}T15:00:00")
           + timedelta(days=1)).replace(tzinfo=CST)
    neg_accepted = lock.check(nxt, source="NEGATIVE_CONTROL",
                              detail="决策日+1天，必须被拒")
    if neg_accepted:
        print("FATAL: 时间锁未拦住越界数据，机制失效")
        return 3
    print(f"反向控制通过：越界 {nxt.date()} 已被拒（累计拒绝 {lock.n_reject}）")

    # 下单价（决策日收盘价，仅用于数量估算；成交价由引擎按次日 raw_open 决定）
    budget = float(acc["cash"]) * 0.98
    per = budget / max(1, len(picks))
    orders_spec = []
    for p in picks:
        got = real_price(p["symbol"], data_asof)
        if got is None:
            print(f"  跳过 {p['symbol']}：无行情")
            continue
        _, px = got
        qty = int(per / px // paper.LOT_SIZE) * paper.LOT_SIZE
        if qty <= 0:
            print(f"  跳过 {p['symbol']}：{per:.0f} 买不起 1 手（{px}）")
            continue
        orders_spec.append({"symbol": p["symbol"], "side": "buy", "qty": qty,
                            "ref_price": px, "score": p["score"],
                            "order_type": "next_open"})
    print(f"买入计划 {len(orders_spec)} 笔（等权 {per:.0f}/只）")

    submitted, fills_buy = [], []
    if args.submit:
        for o in orders_spec:
            order, err = paper.create_order(
                DATA, o["symbol"], "buy", account_id=args.account, qty=o["qty"],
                order_type="next_open", ref_price=o["ref_price"], source="r47_loop")
            if err:
                print(f"  下单失败 {o['symbol']}: {err}")
                o["error"] = err
            else:
                o["order_id"] = order["id"]
                print(f"  下单 {o['symbol']} {o['qty']}股 id={order['id']}")
            submitted.append(o)
        # 逐日推进到买入成交日
        d = datetime.fromisoformat(args.buy_date).date()
        s = paper.settle_day(DATA, d.isoformat(), account_id=args.account)
        print(f"结算 {d}: filled={s['filled']} expired={s['expired']} nav={s['nav']}")
        fills_buy = [f for f in paper.load_fills(DATA, args.account)
                     if f.get("date") == d.isoformat()]

    # ── 监测：从买入日到卖出决策日，逐交易日推进净值 ──
    mon_start = datetime.fromisoformat(args.buy_date).date()
    mon_end = datetime.fromisoformat(args.sell_date).date()
    nav_path = []
    if args.submit:
        d = mon_start
        while d <= mon_end:
            s = paper.settle_day(DATA, d.isoformat(), account_id=args.account)
            nav_path.append({"date": d.isoformat(), "filled": s["filled"],
                             "nav": s["nav"]})
            d += timedelta(days=1)

    # ── 决策 2：卖出 ──
    sell_lock = TimeLock(decision_time=datetime.fromisoformat(
        f"{args.sell_date}T15:30:00").replace(tzinfo=CST), log=OUT / args.reject_log)
    held = {s: p for s, p in paper.load_positions(DATA, args.account).items()
            if p.get("qty", 0) > 0} if args.submit else {}
    sell_spec, fills_sell = [], []
    sell_neg = {"out_of_bounds_ts": None, "accepted": None, "rejected": None}
    if args.submit and held:
        # 卖出决策也必须过时间锁：卖出依赖卖出决策日收盘（昨日）行情
        sell_data_ts = datetime.fromisoformat(
            f"{args.sell_date}T15:00:00").replace(tzinfo=CST)
        first_sym = next(iter(held))
        sell_lock.check(sell_data_ts, source="sell_data",
                        detail=f"卖出决策读取 {args.sell_date} 收盘行情 {first_sym}")
        # 反向控制：卖出决策日+1 的数据必须被拒
        sell_nxt_ts = (datetime.fromisoformat(f"{args.sell_date}T15:00:00")
                       + timedelta(days=1)).replace(tzinfo=CST)
        sell_neg_accepted = sell_lock.check(
            sell_nxt_ts, source="NEGATIVE_CONTROL_SELL",
            detail="卖出决策日+1天，必须被拒")
        sell_neg = {"out_of_bounds_ts": sell_nxt_ts.isoformat(),
                    "accepted": sell_neg_accepted,
                    "rejected": not sell_neg_accepted}
        if sell_neg_accepted:
            print("FATAL: 卖出时间锁未拦住越界数据")
            return 3
        for s_, pos in held.items():
            qty = int(pos["qty"])
            order, err = paper.create_order(DATA, s_, "sell", account_id=args.account,
                                            qty=qty, order_type="next_open",
                                            source="r47_loop")
            sell_spec.append({"symbol": s_, "qty": qty,
                              "order_id": (order or {}).get("id"), "error": err})
        nxt_sell = (datetime.fromisoformat(args.sell_date) + timedelta(days=1)).date()
        s = paper.settle_day(DATA, nxt_sell.isoformat(), account_id=args.account)
        print(f"卖出结算 {nxt_sell}: filled={s['filled']} nav={s['nav']}")
        fills_sell = [f for f in paper.load_fills(DATA, args.account)
                      if f.get("date") == nxt_sell.isoformat()]

    # ── 汇总 ──
    payload = {
        "round": "R47",
        "account": args.account,
        "mode": "submit" if args.submit else "dry_run",
        "git_sha": git_sha(),
        "engine": "app.strategy.paper (TSP 自身 paper 引擎，非自建账本)",
        "timeline": {"decision_date": args.decision_date,
                     "data_asof": data_asof,
                     "buy_fill_date": args.buy_date,
                     "monitor": [mon_start.isoformat(), mon_end.isoformat()],
                     "sell_decision_date": args.sell_date},
        "params": {"top_n": args.top_n, "budget_frac": 0.98,
                   "lot": paper.LOT_SIZE, "order_type": "next_open"},
        "picks": picks,
        "buy_plan": orders_spec,
        "submitted_buy": submitted,
        "buy_fills": fills_buy,
        "monitor_nav": nav_path,
        "sell_orders": sell_spec,
        "sell_fills": fills_sell,
        "timelock_decision1": lock.report(),
        "timelock_decision2": sell_lock.report(),
        "timelock_decision2_negative_control": sell_neg,
        "negative_control": {"out_of_bounds_ts": nxt.isoformat(),
                             "accepted": neg_accepted,
                             "rejected": not neg_accepted},
        "caveats": [
            "created_at 是回放执行时刻，非模拟决策时刻（TSP 只前向推进）",
            "T+1 可用量按真实今天计算 → 本轮未验证 T+1 约束",
            "成交价为引擎 next_open 语义 = 成交日 raw_open",
            "涨跌停排队 / 停牌顺延 / 分红送转在本区间未触发 → 未验证",
            "单次模拟结果只用于执行链路与时间不可逆验证，不得用于任何收益目标达成声明",
            "整手容量：per = cash×0.98/len(picks) 事后计算，买不起 1 手的标的被跳过且不重分配预算",
        ],
        # 同口径回测参照值（供判据读产物而非硬编码；来源见 R47 报告 §2.1）
        "backtest_reference": {
            "pct": 0.1498,
            "source": "R47 同口径回测（2025-12-25→2026-01-23，u150/w20 ICW top25 口径）",
            "note": "仅用于解释 paper 与回测的暴露差；不是收益目标证据",
        },
    }
    if args.submit:
        payload["positions_after"] = {s: {"qty": p.get("qty")}
                                      for s, p in paper.load_positions(DATA, args.account).items()
                                      if p.get("qty", 0) > 0}
        payload["account_after"] = paper.get_account(DATA, args.account)
        payload["nav_series"] = paper.load_nav(DATA, args.account)
        payload["rounds"] = paper.round_trips(DATA, args.account)

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / args.out_file).write_text(
        json.dumps(payload, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print(f"时间锁：接受 {lock.n_ok} / 拒绝 {lock.n_reject}（含 1 条反向控制）")
    print(f"卖出时间锁：接受 {sell_lock.n_ok} / 拒绝 {sell_lock.n_reject}")
    print(f"WROTE out/{args.out_file}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
