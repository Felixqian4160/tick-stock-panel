#!/usr/bin/env python3
"""R57 执行层约束实测（TSP paper execution，逐条真调引擎，不是回放推断）。

探针（每条都真调 paper.create_order / paper.settle_day，记录订单状态与拒绝理由）：
  E1 整手          qty=150            → 下单期拒绝「数量必须是 100 的整数倍」
  E2 买不起 1 手    amount 折算 0 股   → 下单期拒绝「金额不足以买一手」
  E3 资金不足       qty×价 > 现金      → 下单期拒绝「可用资金不足」
  E4 T+1          当日买入当日卖       → 成交期过期「可卖数量不足: 可卖 0」；次日卖 → 成交
  E5 涨停买入      一字涨停日 next_open 买 → 涨停拒单
  E6 跌停卖出      一字跌停日 next_open 卖 → 跌停拒单
  E7 停牌顺延      停牌日结算 → postponed+1；连续 >3 日 → expired；复牌日 → 成交
  E8 除权送转      持仓跨除权日 → corp_action 台账，数量/成本按 ex_factor 调整（NAV 不变）

数据来源：真实 kline_daily / adj_factor（2025-10..12 的样本），不造数据。
用法：../backend/.venv/bin/python scripts/r57_exec_constraints.py --run
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parent
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

PROBE = HERE / "out" / "r57_probe_data"
os.environ.setdefault("TICK_DATA_DIR", str(PROBE))

from app.strategy import paper  # noqa: E402

OUT_JSON = "r57_exec_constraints.json"


def prepare_data() -> None:
    """独立探针 data_dir：除 paper/ 外全部软链到生产数据（账户写在本目录，不碰生产）。"""
    if PROBE.exists():
        shutil.rmtree(PROBE)
    PROBE.mkdir(parents=True)
    src = ROOT / "data"
    for p in src.iterdir():
        if p.name == "paper":
            continue
        (PROBE / p.name).symlink_to(p)


def new_acc(aid: str, cash: float = 1_000_000.0) -> dict:
    return paper.create_account(PROBE, cash, account_id=aid, name=f"R57 {aid}")


def place(acc: str, symbol: str, side: str, qty: int | None = 100, *,
          amount: float | None = None, ref_price: float | None = None) -> dict:
    order, err = paper.create_order(
        PROBE, symbol, side, account_id=acc, qty=qty, amount=amount,
        order_type="next_open", ref_price=ref_price, source="r57_probe",
    )
    return {"order": order, "error": err}


def status_of(acc: str, oid: str) -> dict:
    o = paper.get_order(PROBE, oid, acc) or {}
    return {k: o.get(k) for k in ("status", "reason", "postponed", "filled_at", "fill_price", "qty")}


def probe_e1() -> dict:
    new_acc("acc_e1")
    r = place("acc_e1", "000001.SZ", "buy", qty=150, ref_price=11.0)
    ok = r["order"] is None and "整数倍" in (r["error"] or "")
    return {"id": "E1", "name": "整手（非 100 整数倍拒单）", "expected": "拒绝·整数倍",
            "observed": r, "pass": ok}


def probe_e2() -> dict:
    new_acc("acc_e2")
    r = place("acc_e2", "000001.SZ", "buy", qty=None, amount=50.0, ref_price=2000.0)
    ok = r["order"] is None and "买一手" in (r["error"] or "")
    return {"id": "E2", "name": "买不起 1 手（amount 折算 0 股拒单）", "expected": "拒绝·买不起一手",
            "observed": r, "pass": ok}


def probe_e3() -> dict:
    new_acc("acc_e3", cash=10_000.0)
    r = place("acc_e3", "000001.SZ", "buy", qty=1000, ref_price=50.0)
    ok = r["order"] is None and "资金不足" in (r["error"] or "")
    return {"id": "E3", "name": "资金不足（下单期拒单）", "expected": "拒绝·资金不足",
            "observed": r, "pass": ok}


def probe_e4() -> dict:
    """T+1：D 日买入 → D 日卖拒 → D+1 日卖成。"""
    new_acc("acc_e4")
    d0, d1 = "2025-12-25", "2025-12-26"
    b = place("acc_e4", "000001.SZ", "buy", qty=100, ref_price=11.0)
    if not b["order"]:
        return {"id": "E4", "name": "T+1", "observed": b, "pass": False}
    s0 = paper.settle_day(PROBE, d0, "acc_e4")
    buy_status = status_of("acc_e4", b["order"]["id"])

    sl = place("acc_e4", "000001.SZ", "sell", qty=100, ref_price=11.0)
    if not sl["order"]:
        return {"id": "E4", "name": "T+1", "observed": {"buy": buy_status, "sell_err": sl["error"]},
                "pass": False}
    paper.settle_day(PROBE, d0, "acc_e4")          # 同日结算：可卖 0 → 过期
    same_day = status_of("acc_e4", sl["order"]["id"])

    sl2 = place("acc_e4", "000001.SZ", "sell", qty=100, ref_price=11.0)
    paper.settle_day(PROBE, d1, "acc_e4")          # 次日：可卖 100 → 成交
    next_day = status_of("acc_e4", sl2["order"]["id"]) if sl2["order"] else {"error": sl2["error"]}

    ok = (buy_status["status"] == "filled"
          and same_day["status"] == "expired"
          and "可卖数量不足" in (same_day["reason"] or "")
          and next_day.get("status") == "filled")
    return {"id": "E4", "name": "T+1（同日买入当日卖被拒，次日卖成交）", "expected": "D 卖拒绝 / D+1 成交",
            "observed": {"buy": buy_status, "sell_same_day": same_day, "sell_next_day": next_day,
                         "settle_d0": s0},
            "pass": ok}


def probe_e5() -> dict:
    """涨停买入拒单：000017.SZ 2025-11-21 一字涨停（open=close=9.23, 前收 8.39 → 涨停 9.23）。"""
    new_acc("acc_e5")
    r = place("acc_e5", "000017.SZ", "buy", qty=100, ref_price=9.23)
    if not r["order"]:
        return {"id": "E5", "name": "涨停买入拒单", "observed": r, "pass": False}
    sm = paper.settle_day(PROBE, "2025-11-21", "acc_e5")
    st = status_of("acc_e5", r["order"]["id"])
    ok = st["status"] == "expired" and "涨停" in (st["reason"] or "")
    return {"id": "E5", "name": "涨停买入拒单（一字板 next_open）", "expected": "涨停拒单",
            "observed": {"status": st, "settle": sm}, "pass": ok}


def probe_e6() -> dict:
    """跌停卖出拒单：000632.SZ 2025-11-19 一字跌停（open=close=7.09, 前收 7.88 → 跌停 7.09）。"""
    new_acc("acc_e6")
    b = place("acc_e6", "000632.SZ", "buy", qty=100, ref_price=7.9)
    paper.settle_day(PROBE, "2025-11-18", "acc_e6")
    bset = status_of("acc_e6", b["order"]["id"]) if b["order"] else {"err": b["error"]}
    s = place("acc_e6", "000632.SZ", "sell", qty=100, ref_price=7.9)
    if not s["order"]:
        return {"id": "E6", "name": "跌停卖出拒单", "observed": {"buy": bset, "sell_err": s["error"]},
                "pass": False}
    paper.settle_day(PROBE, "2025-11-19", "acc_e6")
    st = status_of("acc_e6", s["order"]["id"])
    ok = bset.get("status") == "filled" and st["status"] == "expired" and "跌停" in (st["reason"] or "")
    return {"id": "E6", "name": "跌停卖出拒单（一字跌停 next_open）", "expected": "跌停拒单",
            "observed": {"buy": bset, "sell": st}, "pass": ok}


def probe_e7() -> dict:
    """停牌顺延：000586.SZ 2025-11-12..18 无行情（5 个交易日），2025-11-19 复牌。"""
    new_acc("acc_e7")
    r = place("acc_e7", "000586.SZ", "buy", qty=100, ref_price=14.3)
    trail = []
    for d in ["2025-11-12", "2025-11-13", "2025-11-14", "2025-11-17", "2025-11-18", "2025-11-19"]:
        p = paper.settle_day(PROBE, d, "acc_e7")
        trail.append({"day": d, "filled": p["filled"], "expired": p["expired"],
                      "status": status_of("acc_e7", r["order"]["id"])})
    first_nonpending = next((t for t in trail if t["status"]["status"] != "pending"), None)
    ok = (first_nonpending is not None and first_nonpending["status"]["status"] == "expired"
          and "无行情" in (first_nonpending["status"]["reason"] or "")
          and first_nonpending["day"] in ("2025-11-17", "2025-11-18"))

    # 复牌日成交：11-18 挂（停牌日）→ 11-19 复牌成交
    new_acc("acc_e7b")
    r2 = place("acc_e7b", "000586.SZ", "buy", qty=100, ref_price=14.0)
    paper.settle_day(PROBE, "2025-11-18", "acc_e7b")
    mid = status_of("acc_e7b", r2["order"]["id"]) if r2["order"] else {}
    paper.settle_day(PROBE, "2025-11-19", "acc_e7b")
    fin = status_of("acc_e7b", r2["order"]["id"]) if r2["order"] else {}
    ok = ok and fin.get("status") == "filled"
    return {"id": "E7", "name": "停牌顺延（>3 日过期 / 复牌成交）", "expected": "顺延→过期；复牌成交",
            "observed": {"trail": trail, "resume": {"mid": mid, "final": fin}}, "pass": ok}


def probe_e8() -> dict:
    """除权送转：300443.SZ 2025-11-03 ex_factor=1.003437；持仓跨日 → corp_action。"""
    new_acc("acc_e8")
    b = place("acc_e8", "300443.SZ", "buy", qty=200, ref_price=29.0)
    paper.settle_day(PROBE, "2025-10-30", "acc_e8")
    p0 = dict(paper.load_positions(PROBE, "acc_e8").get("300443.SZ", {}))
    print_e8 = {
        "qty_before": p0.get("qty"), "avg_cost_before": p0.get("avg_cost"),
    }
    sm = paper.settle_day(PROBE, "2025-11-03", "acc_e8")
    p1 = dict(paper.load_positions(PROBE, "acc_e8").get("300443.SZ", {}))
    ca = [f for f in paper.load_fills(PROBE, "acc_e8")
          if f.get("kind") == "corp_action" and f.get("symbol") == "300443.SZ"]
    factor = ca[0]["factor"] if ca else None
    ok = (bool(ca) and p1.get("qty") is not None and p0.get("qty") is not None
          and abs(p1["qty"] - p0["qty"] * (factor or 0)) < 1e-6
          and abs(p1["avg_cost"] - p0["avg_cost"] / (factor or 1)) < 1e-4)
    return {"id": "E8", "name": "除权送转（corp_action 数量/成本调整）", "expected": "qty×factor, cost/factor",
            "observed": {"before": print_e8, "after": {"qty": p1.get("qty"), "avg_cost": p1.get("avg_cost")},
                         "corp_action": ca[:1], "summary": {"corp_actions": sm.get("corp_actions")}},
            "pass": ok}


def probe_e9() -> dict:
    """涨跌停排队分支：queue_limit_orders=True → 涨停拒单转 next_open 顺延，次日成交。"""
    paper.create_account(PROBE, 1_000_000.0, account_id="acc_e9", name="R57 acc_e9",
                         queue_limit_orders=True)
    r = place("acc_e9", "000017.SZ", "buy", qty=100, ref_price=9.23)
    if not r["order"]:
        return {"id": "E9", "name": "涨跌停排队分支（queue_limit_orders）", "observed": r, "pass": False}
    paper.settle_day(PROBE, "2025-11-21", "acc_e9")
    o1 = paper.get_order(PROBE, r["order"]["id"], "acc_e9") or {}
    mid = {k: o1.get(k) for k in ("status", "order_type", "postponed", "reason")}
    paper.settle_day(PROBE, "2025-11-24", "acc_e9")
    o2 = paper.get_order(PROBE, r["order"]["id"], "acc_e9") or {}
    fin = {k: o2.get(k) for k in ("status", "order_type", "postponed", "fill_price", "reason")}
    ok = (mid["status"] == "pending" and mid["order_type"] == "next_open"
          and mid["postponed"] == 1 and "排队" in (mid["reason"] or "")
          and fin["status"] == "filled")
    return {"id": "E9", "name": "涨跌停排队分支（queue_limit_orders=True）",
            "expected": "排队 next_open → 次日成交",
            "observed": {"after_limit_day": mid, "next_day": fin}, "pass": ok}


def _frozen_clock(iso_dt: str):
    """把 paper 模块的时钟钉在指定历史时点（只给探针用；退出即恢复原函数）。"""
    import contextlib
    from datetime import datetime as _dt

    from app.market_time import CN_TZ

    @contextlib.contextmanager
    def ctx():
        fixed = _dt.fromisoformat(iso_dt).replace(tzinfo=CN_TZ)
        orig_now, orig_today = paper.cn_now, paper.cn_today
        paper.cn_now = lambda: fixed
        paper.cn_today = lambda: fixed.date()
        try:
            yield fixed
        finally:
            paper.cn_now, paper.cn_today = orig_now, orig_today

    return ctx()


def _buy_for_limit_probe(acc: str) -> dict:
    """在 2025-11-17 买入 000001.SZ（次日限价卖单要用到的持仓）。"""
    new_acc(acc)
    b = place(acc, "000001.SZ", "buy", qty=100, ref_price=11.7)
    paper.settle_day(PROBE, "2025-11-17", acc)
    return status_of(acc, b["order"]["id"]) if b["order"] else {"err": b["error"]}


def probe_e10() -> dict:
    """限价卖单（order_type=limit）：穿越 → 成交；未穿越 → 过期。

    000001.SZ 2025-11-18: open 11.65 / high 11.69 / close 11.59。
    时钟注入（10:00 = 盘中补挂，不看 high/open；09:00 = 开盘前挂，看 open/high）。
    """
    got = {}
    # a) 10:00 挂 limit=11.58（close 11.59 > 11.58）→ 成交
    got["buy_a"] = _buy_for_limit_probe("acc_e10a")
    with _frozen_clock("2025-11-18T10:00:00"):
        oa, ea = paper.create_order(PROBE, "000001.SZ", "sell", account_id="acc_e10a", qty=100,
                                    order_type="limit", limit_price=11.58,
                                    close_if_unfilled=False, source="r57_probe")
        if oa is None:
            return {"id": "E10", "name": "限价卖单", "observed": {"err": ea}, "pass": False}
        paper.settle_day(PROBE, "2025-11-18", "acc_e10a")
        sa = status_of("acc_e10a", oa["id"])

    # b) 10:00 挂 limit=11.80（close 11.59 < 11.80）→ 过期（未穿过限价）
    got["buy_b"] = _buy_for_limit_probe("acc_e10b")
    with _frozen_clock("2025-11-18T10:00:00"):
        ob, eb = paper.create_order(PROBE, "000001.SZ", "sell", account_id="acc_e10b", qty=100,
                                    order_type="limit", limit_price=11.80,
                                    close_if_unfilled=False, source="r57_probe")
        if ob is None:
            return {"id": "E10", "name": "限价卖单", "observed": {"err": eb}, "pass": False}
        paper.settle_day(PROBE, "2025-11-18", "acc_e10b")
        sb = status_of("acc_e10b", ob["id"])

    # c) 09:00（开盘前）挂 limit=11.60 → 看 open/high：open 11.65 > 11.60 → 按 open 成交
    got["buy_c"] = _buy_for_limit_probe("acc_e10c")
    with _frozen_clock("2025-11-18T09:00:00"):
        oc, ec = paper.create_order(PROBE, "000001.SZ", "sell", account_id="acc_e10c", qty=100,
                                    order_type="limit", limit_price=11.60,
                                    close_if_unfilled=False, source="r57_probe")
        if oc is None:
            return {"id": "E10", "name": "限价卖单", "observed": {"err": ec}, "pass": False}
        paper.settle_day(PROBE, "2025-11-18", "acc_e10c")
        sc = status_of("acc_e10c", oc["id"])

    ok = (sa["status"] == "filled" and abs((sa["fill_price"] or 0) - 11.58 * (1 - 0.0005)) < 1e-3
          and sb["status"] == "expired" and "限价" in (sb["reason"] or "")
          and sc["status"] == "filled" and abs((sc["fill_price"] or 0) - 11.65 * (1 - 0.0005)) < 1e-3)
    return {"id": "E10", "name": "限价卖单（盘中挂成交 / 未穿越过期 / 开盘前挂按 open 成交）",
            "expected": "a=fill@limit b=expired c=fill@open",
            "observed": {"a_intraday_crossed": sa, "b_not_crossed": sb,
                         "c_preopen_open_crossed": sc, "buys": got},
            "pass": ok}


def probe_e11() -> dict:
    """ETF 除权：本地只有 adj_factor_etf（无 etf_actions 明细）→ 引擎 fail-closed（ValueError）。

    159934.SZ 2025-09-22 是份额折算除权日（ex_factor 0.948126）。生产 data 里没有
    etf_actions 明细、etf_access.actions 默认 False → opening_actions 抛
    ValueError「只有复权因子，请同步分红与折算或补充 etf_actions」。
    这是引擎「不猜、不静默」的正确行为，不是执行层约束通过；ETF 红利/除权仍未验证。
    """
    new_acc("acc_e11")
    b = place("acc_e11", "159934.SZ", "buy", qty=1000, ref_price=7.9)
    paper.settle_day(PROBE, "2025-09-18", "acc_e11")
    bought = status_of("acc_e11", b["order"]["id"]) if b["order"] else {"err": b["error"]}
    err = None
    try:
        paper.settle_day(PROBE, "2025-09-22", "acc_e11")
    except ValueError as exc:
        err = str(exc)
    ok = (bought.get("status") == "filled" and err is not None and "etf_actions" in err)
    return {"id": "E11", "name": "ETF 除权缺明细 → fail-closed（ValueError，不静默猜）",
            "expected": "ValueError 含 etf_actions",
            "observed": {"buy": bought, "value_error": err}, "pass": ok}


def probe_e12() -> dict:
    """盘中即时单（order_type=market）：evaluate_intraday 有快照 → 成交；无快照 → 顺延。

    时钟钉在 2025-11-18 10:00（000001.SZ 前收 11.67；快照价 11.60）。
    """
    from app.market_time import CN_TZ

    with _frozen_clock("2025-11-18T10:00:00") as fixed:
        ms = int(fixed.timestamp() * 1000)
        # a) 有快照 → 成交
        new_acc("acc_e12a")
        oa, ea = paper.create_order(PROBE, "000001.SZ", "buy", account_id="acc_e12a", qty=100,
                                    order_type="market", ref_price=11.6,
                                    valid_before_ms=ms + 60_000, source="r57_probe")
        if oa is None:
            return {"id": "E12", "name": "盘中即时单", "observed": {"err": ea}, "pass": False}
        ev_a = paper.evaluate_intraday(PROBE, {"000001.SZ": 11.6}, "acc_e12a",
                                       quote_times={"000001.SZ": ms})
        sa = status_of("acc_e12a", oa["id"])

        # b) 无快照 → 顺延（仍 pending）
        new_acc("acc_e12b")
        ob, eb = paper.create_order(PROBE, "000001.SZ", "buy", account_id="acc_e12b", qty=100,
                                    order_type="market", ref_price=11.6,
                                    valid_before_ms=ms + 60_000, source="r57_probe")
        if ob is None:
            return {"id": "E12", "name": "盘中即时单", "observed": {"err": eb}, "pass": False}
        ev_b = paper.evaluate_intraday(PROBE, {}, "acc_e12b", quote_times={})
        sb = status_of("acc_e12b", ob["id"])

    ok = (sa["status"] == "filled" and len(ev_a) == 1
          and sb["status"] == "pending" and ev_b == [])
    return {"id": "E12", "name": "盘中即时单（有快照成交 / 无快照顺延）",
            "expected": "a=fill b=pending",
            "observed": {"a_with_snapshot": {"status": sa, "events": len(ev_a)},
                         "b_no_snapshot": {"status": sb, "events": len(ev_b)}},
            "pass": ok}


def probe_e13_gap() -> dict:
    """已知缺口（反例，不计入 pass）：ST 股 5% 涨跌停未识别。

    000609.SZ 2025-11-04 一字涨停（open=close=7.99，前收 7.61，+4.99%）。
    引擎 limit_pct() 对非 300/688 一律 10% → 涨停价算成 8.37 → 7.99 的买单被判可成交。
    这条不是「约束通过」，是把缺口钉成可复现证据（gap 单列，不参与 n_pass）。
    """
    new_acc("acc_e13")
    r = place("acc_e13", "000609.SZ", "buy", qty=100, ref_price=7.99)
    if not r["order"]:
        return {"id": "E13", "gap": True, "name": "ST 5% 涨跌停未识别",
                "observed": {"order_error": r["error"]}}
    sm = paper.settle_day(PROBE, "2025-11-04", "acc_e13")
    st = status_of("acc_e13", r["order"]["id"])
    up_engine = paper.limit_prices(7.61, "000609.SZ", "stock")[0]
    return {"id": "E13", "gap": True, "name": "ST 5% 涨跌停未识别（已知缺口·反例）",
            "observed": {"status": st, "engine_limit_up": up_engine,
                         "engine_limit_pct": paper.limit_pct("000609.SZ", "stock"),
                         "actual_price": 7.99, "settle_filled": sm.get("filled")}}


def probe_e14() -> dict:
    """限价卖单 close_if_unfilled=True：未穿越限价 → 按当日收盘价成交（不再过期）。"""
    bought = _buy_for_limit_probe("acc_e14")
    with _frozen_clock("2025-11-18T10:00:00"):
        o, e = paper.create_order(PROBE, "000001.SZ", "sell", account_id="acc_e14", qty=100,
                                  order_type="limit", limit_price=11.80,
                                  close_if_unfilled=True, source="r57_probe")
        if o is None:
            return {"id": "E14", "name": "限价卖单 close_if_unfilled", "observed": {"err": e},
                    "pass": False}
        paper.settle_day(PROBE, "2025-11-18", "acc_e14")
        st = status_of("acc_e14", o["id"])
    ok = (bought.get("status") == "filled" and st["status"] == "filled"
          and abs((st["fill_price"] or 0) - 11.59 * (1 - 0.0005)) < 1e-3)
    return {"id": "E14", "name": "限价卖单 close_if_unfilled=True（未穿越 → 收盘价成交）",
            "expected": "fill @ close 11.59×0.9995",
            "observed": {"buy": bought, "status": st}, "pass": ok}


PROBES = [probe_e1, probe_e2, probe_e3, probe_e4, probe_e5, probe_e6, probe_e7, probe_e8, probe_e9,
          probe_e10, probe_e11, probe_e12, probe_e13_gap, probe_e14]

_VOLATILE = ("ts", "filled_at", "created_at", "seq", "queued_at")


def sanitize(obj):
    """去掉时钟类字段（产物须确定性：连跑两次 sha256 应一致）。"""
    if isinstance(obj, dict):
        return {k: sanitize(v) for k, v in obj.items() if k not in _VOLATILE}
    if isinstance(obj, list):
        return [sanitize(x) for x in obj]
    return obj


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", action="store_true")
    args = ap.parse_args()
    if not args.run:
        ap.error("必须显式 --run")
    prepare_data()
    results = []
    for fn in PROBES:
        name = fn.__name__
        try:
            r = fn()
        except Exception as exc:  # noqa: BLE001
            r = {"id": name, "name": name, "pass": False, "error": f"{type(exc).__name__}: {exc}"}
        print(json.dumps({"id": r.get("id"), "pass": r.get("pass"),
                          "observed": r.get("observed") if r.get("pass") else r.get("observed")},
                         ensure_ascii=False)[:400])
        results.append(r)
    n_gap = sum(1 for r in results if r.get("gap"))
    n_fail = sum(1 for r in results if not r.get("gap") and not r.get("pass"))
    payload = {
        "probe_data": str(PROBE),
        "engine": "TSP paper execution (app.strategy.paper)",
        "results": sanitize(results),
        "n_pass": sum(1 for r in results if r.get("pass")),
        "n_total": len(results),
        "n_gaps": n_gap,
        "n_fail": n_fail,
    }
    out = HERE / "out" / OUT_JSON
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"写入 out/{OUT_JSON}；通过 {payload['n_pass']}/{payload['n_total']}"
          f"；缺口条目 {payload['n_gaps']}；失败 {n_fail}")
    return 0 if n_fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())