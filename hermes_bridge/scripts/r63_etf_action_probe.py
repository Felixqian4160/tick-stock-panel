#!/usr/bin/env python3
"""R63 — ETF 除权/分红实测（TSP paper execution，真调引擎）。

背景：R57 的 E11 证明了「本地只有 adj_factor_etf、没有 etf_actions 明细」时引擎
**fail-closed**（抛 ValueError「只有复权因子…」）。这是「不猜、不静默」的正确行为，
但它是**未验证**而不是**通过** —— 所以 ㉕ 的未验证清单里一直留着「ETF 红利/除权实测」。

本轮补上：用**引擎自己收录的真实公告参数**（`app.services.etf_distributions._NOTICES`
里 159934.SZ / 2025-09-19 → ex_date 2025-09-22、quantity_ratio 0.948126035、
fraction_policy ceil、cninfo 公告 URL）写入隔离探针的 `ext_data/etf_actions`，
再让 paper execution 走一遍持仓跨除权日，检查 corp_action 台账是否按公告调整。

不造数据：公告值全部取自 `_NOTICES`，本地 ETF 行情/除权因子取自生产 data/。
探针 data_dir 只软链生产数据（除 paper/、ext_data/ 外），不写生产。

用法：../backend/.venv/bin/python scripts/r63_etf_action_probe.py --run
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from pathlib import Path

import polars as pl

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parent
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

PROBE = HERE / "out" / "r63_probe_data"
os.environ.setdefault("TICK_DATA_DIR", str(PROBE))

from app.services.etf_distributions import _CASH_NOTICES, _NOTICES  # noqa: E402
from app.strategy import paper  # noqa: E402

OUT_JSON = "r63_etf_action_probe.json"
SYMBOL = "159934.SZ"
STAMP = "2025-09-19"          # _NOTICES 的键：公告登记日
EX_DATE = "2025-09-22"        # 除权日（引擎 adj_factor_etf 里同一日）
BUY_DAY = "2025-09-18"
QTY = 1000

# ── 现金分红案例（159901.SZ）─────────────────────────────────────────
# 来源：引擎 _CASH_NOTICES[("159901.SZ","2025-11-17")] → (record 2025-11-14,
#       payment 2025-11-19, cninfo 公告 URL)，由代码现取不手抄。
# 金额：eastmoney 分红送配表 159901.SZ 2025-11-17「每10份派现金0.8500元」→ 0.085/份
CASH_SYMBOL = "159901.SZ"
CASH_EX_DATE = "2025-11-17"
CASH_DIVIDEND = 0.085
CASH_BUY_DAY = "2025-11-14"
CASH_QTY = 1000
_cash = _CASH_NOTICES[(CASH_SYMBOL, CASH_EX_DATE)]
CASH_RECORD_DATE, CASH_PAYMENT_DATE, CASH_NOTICE = _cash[0], _cash[1], _cash[2]


def prepare_data() -> None:
    """隔离 data_dir：除 paper/、ext_data/ 外全部软链生产数据。"""
    if PROBE.exists():
        shutil.rmtree(PROBE)
    PROBE.mkdir(parents=True)
    src = ROOT / "data"
    for p in src.iterdir():
        if p.name in ("paper", "ext_data"):
            continue
        (PROBE / p.name).symlink_to(p)
    # ext_data：目录本体自建，子项逐个软链（etf_actions 由本探针写入）
    ext = PROBE / "ext_data"
    ext.mkdir()
    for p in (src / "ext_data").iterdir():
        if p.name == "etf_actions":
            continue
        (ext / p.name).symlink_to(p)
    (ext / "etf_actions").mkdir()


def write_actions() -> dict:
    """把真实公告写成 etf_actions/part.parquet（引擎 read_local 的格式）。

    两行：份额折算（159934.SZ，来自 _NOTICES）+ 现金分红（159901.SZ，来自
    _CASH_NOTICES + eastmoney 分红送配表）。
    """
    effective, ratio, policy, url = _NOTICES[(SYMBOL, STAMP)]
    row = {
        "symbol": SYMBOL,
        "ex_date": EX_DATE,
        "record_date": STAMP,
        "quantity_ratio": ratio,
        "fraction_policy": policy,
        "notice": url,
    }
    df = pl.DataFrame({
        "symbol": [SYMBOL, CASH_SYMBOL],
        "ex_date": [EX_DATE, CASH_EX_DATE],
        "record_date": [STAMP, CASH_RECORD_DATE],
        "quantity_ratio": [float(ratio), None],
        "fraction_policy": [policy, None],
        "notice": [url, CASH_NOTICE],
        "dividend": [None, CASH_DIVIDEND],
        "payment_date": [None, CASH_PAYMENT_DATE],
    })
    path = PROBE / "ext_data" / "etf_actions" / "part.parquet"
    df.write_parquet(path)
    return {
        "split": {**row, "notice_effective_from": effective},
        "cash": {
            "symbol": CASH_SYMBOL, "ex_date": CASH_EX_DATE,
            "record_date": CASH_RECORD_DATE, "dividend": CASH_DIVIDEND,
            "payment_date": CASH_PAYMENT_DATE, "notice": CASH_NOTICE,
        },
        "parquet": str(path),
    }


def probe_with_actions() -> dict:
    """持仓跨除权日 → corp_action 应按公告的 ceil 折算。"""
    acc = "acc_r63a"
    paper.create_account(PROBE, 1_000_000.0, account_id=acc, name="R63 with actions")
    o, err = paper.create_order(PROBE, SYMBOL, "buy", account_id=acc, qty=QTY,
                                order_type="next_open", ref_price=7.829, source="r63_probe")
    if o is None:
        return {"id": "R63a", "name": "ETF 除权（带 etf_actions 明细）",
                "observed": {"order_error": err}, "pass": False}
    paper.settle_day(PROBE, BUY_DAY, acc)
    p0 = dict(paper.load_positions(PROBE, acc).get(SYMBOL, {}))
    try:
        paper.settle_day(PROBE, EX_DATE, acc)
        exc = None
    except Exception as e:  # noqa: BLE001
        exc = f"{type(e).__name__}: {e}"
    p1 = dict(paper.load_positions(PROBE, acc).get(SYMBOL, {}))
    fills = paper.load_fills(PROBE, acc)
    ca = [f for f in fills if f.get("kind") == "corp_action" and f.get("symbol") == SYMBOL]
    factor = ca[0].get("factor") if ca else None
    exp_qty = None
    exp_cost = None
    if p0.get("qty") and factor:
        import math
        exp_qty = math.ceil(p0["qty"] * factor)
        # 引擎口径：总成本守恒（qty_after × cost_after = qty_before × cost_before），
        # 不是 cost/factor —— 折算后份额变少、每股成本按 总成本/新份额 上升。
        # 实测 1000×7.838/949 = 8.25922（而 cost/factor = 8.26683 是错的期望）。
        exp_cost = p0["qty"] * p0["avg_cost"] / exp_qty if exp_qty else None
    ok = (exc is None and bool(ca)
          and p1.get("qty") == exp_qty
          and exp_cost is not None
          and abs(p1.get("avg_cost", 0) - exp_cost) < 1e-4)
    return {"id": "R63a", "name": "ETF 除权（带 etf_actions 明细 → corp_action）",
            "expected": "qty=ceil(qty×ratio), avg_cost=总成本守恒(qty0×cost0/qty1)",
            "observed": {"before": {"qty": p0.get("qty"), "avg_cost": p0.get("avg_cost")},
                         "after": {"qty": p1.get("qty"), "avg_cost": p1.get("avg_cost")},
                         "expected_qty": exp_qty, "corp_action": ca[:1],
                         "exception": exc},
            "pass": ok}


def probe_without_actions() -> dict:
    """对照：把 etf_actions 挪走后，同一路径必须 fail-closed（不静默猜）。"""
    path = PROBE / "ext_data" / "etf_actions" / "part.parquet"
    keep = PROBE / "ext_data" / "etf_actions" / "part.parquet.bak"
    path.rename(keep)
    try:
        acc = "acc_r63b"
        paper.create_account(PROBE, 1_000_000.0, account_id=acc, name="R63 no actions")
        o, err = paper.create_order(PROBE, SYMBOL, "buy", account_id=acc, qty=QTY,
                                    order_type="next_open", ref_price=7.829, source="r63_probe")
        paper.settle_day(PROBE, BUY_DAY, acc)
        msg = None
        try:
            paper.settle_day(PROBE, EX_DATE, acc)
        except ValueError as e:
            msg = str(e)
        ok = msg is not None and "etf_actions" in msg
        return {"id": "R63b", "name": "对照：无 etf_actions → fail-closed（ValueError）",
                "expected": "ValueError 含 etf_actions",
                "observed": {"order_created": o is not None, "order_error": err,
                             "value_error": msg},
                "pass": ok}
    finally:
        keep.rename(path)


def probe_cash_dividend() -> dict:
    """R63c 现金分红：159901.SZ 2025-11-17 除息 0.085/份，登记日 11-14，发放日 11-19。

    买入 2025-11-14（next_open 在 11-14 开盘成交）→ 除息日 11-17 应产生
    corp_action（dividend_per_unit=0.085、payment_date=2025-11-19）→
    发放日 11-19 结算后现金应 + qty×0.085 且出现 dividend_payment 台账行。
    """
    acc = "acc_r63c"
    paper.create_account(PROBE, 1_000_000.0, account_id=acc, name="R63 cash dividend")
    o, err = paper.create_order(PROBE, CASH_SYMBOL, "buy", account_id=acc, qty=CASH_QTY,
                                order_type="next_open", ref_price=3.561, source="r63_probe")
    if o is None:
        return {"id": "R63c", "name": "ETF 现金分红", "observed": {"order_error": err},
                "pass": False}
    paper.settle_day(PROBE, CASH_BUY_DAY, acc)
    cash_before = float((paper.get_account(PROBE, acc) or {}).get("cash") or 0)
    exc = None
    try:
        paper.settle_day(PROBE, CASH_EX_DATE, acc)
    except Exception as e:  # noqa: BLE001
        exc = f"{type(e).__name__}: {e}"
    fills = paper.load_fills(PROBE, acc)
    ca = [f for f in fills if f.get("kind") == "corp_action" and f.get("symbol") == CASH_SYMBOL]
    paper.settle_day(PROBE, CASH_PAYMENT_DATE, acc)
    fills2 = paper.load_fills(PROBE, acc)
    dp = [f for f in fills2 if f.get("kind") == "dividend_payment"
          and f.get("symbol") == CASH_SYMBOL]
    cash_after = float((paper.get_account(PROBE, acc) or {}).get("cash") or 0)
    exp_cash = CASH_QTY * CASH_DIVIDEND
    ok = (exc is None and bool(ca) and bool(dp)
          and abs(cash_after - cash_before - exp_cash) < 0.01)
    return {"id": "R63c", "name": "ETF 现金分红（除息登记 → 发放日现金到账）",
            "expected": f"cash += {CASH_QTY}×{CASH_DIVIDEND} = {exp_cash:.2f}",
            "observed": {"before_cash": cash_before, "after_cash": cash_after,
                         "cash_delta": round(cash_after - cash_before, 2),
                         "expected_delta": exp_cash, "corp_action": ca[:1],
                         "dividend_payment": dp[:1], "exception": exc},
            "pass": ok}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", action="store_true")
    args = ap.parse_args()
    if not args.run:
        ap.error("必须显式 --run")

    prepare_data()
    actions = write_actions()
    res = []
    for fn in (probe_with_actions, probe_cash_dividend, probe_without_actions):
        try:
            res.append(fn())
        except Exception as e:  # noqa: BLE001
            res.append({"id": fn.__name__, "name": fn.__name__, "pass": False,
                        "error": f"{type(e).__name__}: {e}"})
    payload = {
        "probe_data": str(PROBE),
        "engine": "TSP paper execution (app.strategy.paper)",
        "source": "app.services.etf_distributions._NOTICES（真实公告参数，非合成）",
        "actions_written": actions,
        "results": res,
        "n_pass": sum(1 for r in res if r.get("pass")),
        "n_total": len(res),
        "caveat": ("公告参数取自引擎 _NOTICES 表（ex_date/ratio/fraction_policy/公告URL），"
                   "行情与除权因子取自生产 data/；探针 data_dir 独立，不写生产。"),
    }
    out = HERE / "out" / OUT_JSON
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False, indent=2)[:1200])
    print(f"写入 out/{OUT_JSON}；通过 {payload['n_pass']}/{payload['n_total']}")
    return 0 if payload["n_pass"] == payload["n_total"] else 1


if __name__ == "__main__":
    sys.exit(main())
