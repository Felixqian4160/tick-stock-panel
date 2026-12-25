#!/usr/bin/env python3
"""每日选股操作清单 — 动态因子池（K12年度滚动）排名（实操模式）

用法:
  python3 daily_picks.py                  # 最新交易日排名+风控
  python3 daily_picks.py 2026-11-19       # 指定日期
  python3 daily_picks.py --top 60         # 前 N 名 (默认 60)
  python3 daily_picks.py --csv out.csv    # 保存 CSV

机制:
  1. run_preset   → 动态因子池(K12)打分排名 (score 降序, 排名靠前优先买入)
  2. screener/run → 同一批股票的涨停/连板/换手/涨跌 ext 风控列
  3. 合并 → 输出: 排名/代码/收盘/分数/涨停/换手/涨跌 (含风控标记)

操作模式: 不设持仓上限; 按排名顺序买入; 涨停(买不进)与低流动性单独标记。
"""
import argparse, json, sys, urllib.request
from datetime import date
from pathlib import Path

API = "http://127.0.0.1:3018"
STRATEGY = "custom_factor_score_dynamic_k12"
EXT_COLS = "consecutive_limit_ups,consecutive_limit_downs,turnover_rate,change_pct"


def _post(path: str, payload: dict, timeout: int = 300) -> dict:
    req = urllib.request.Request(
        API + path, data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"}, method="POST")
    return json.loads(urllib.request.urlopen(req, timeout=timeout).read())


def run_preset(as_of: str | None, top: int) -> dict:
    body = {"strategy_id": STRATEGY, "limit": top}
    if as_of:
        body["as_of"] = as_of
    return _post("/api/screener/run_preset", body)


def fetch_risk(symbols: list[str], as_of: str | None) -> dict[str, dict]:
    """取涨停/换手/涨跌 ext 列 (按 50 只一批, 避免超长 IN)"""
    out: dict[str, dict] = {}
    for i in range(0, len(symbols), 50):
        chunk = symbols[i:i + 50]
        body = {
            "conditions": [f"symbol IN ({','.join(repr(s) for s in chunk)})"],
            "ext_columns": EXT_COLS,
            "limit": 100,
        }
        if as_of:
            body["as_of"] = as_of
        d = _post("/api/screener/run", body, timeout=120)
        for row in d.get("rows", []):
            out[row["symbol"]] = row
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="动态因子池(K12) 每日选股排名+风控")
    ap.add_argument("as_of", nargs="?", default=None, help="交易日 YYYY-MM-DD (默认最新)")
    ap.add_argument("--top", type=int, default=60, help="输出前 N 名 (默认 60)")
    ap.add_argument("--csv", type=str, default=None, help="保存 CSV 路径")
    args = ap.parse_args()

    # --csv 支持日期模板: %Y-%m-%d / %Y%m%d 等 (systemd timer 传递字面模板)
    if args.csv and ("%" in args.csv):
        args.csv = args.csv.replace("%Y", str(date.today().year).zfill(4)) \
                             .replace("%m", str(date.today().month).zfill(2)) \
                             .replace("%d", str(date.today().day).zfill(2))

    resp = run_preset(args.as_of, args.top)
    rows = resp.get("rows", [])
    as_of = resp.get("as_of", "?")
    if not rows:
        print(f"无结果 (as_of={as_of})")
        return 1

    syms = [r["symbol"] for r in rows]
    risk = fetch_risk(syms, args.as_of)

    print(f"\n=== 动态因子池(K12) 选股排名 {as_of} ({len(rows)} 只, 按分数降序) ===")
    print(f"{'排名':<4}{'代码':<12}{'收盘':>7}{'分数':>8}{'涨停':>4}{'换手':>7}{'涨跌':>7}  风控")
    lines = ["rank,symbol,close,score,limit_up,turnover_pct,change_pct,risk"]
    n_limitup = 0
    for i, row in enumerate(rows, 1):
        sym = row["symbol"]
        close = row.get("close", 0.0)
        score = row.get("score", 0.0)
        rk = risk.get(sym, {})
        lu = int(rk.get("consecutive_limit_ups") or 0)
        ld = int(rk.get("consecutive_limit_downs") or 0)
        turn = float(rk.get("turnover_rate") or 0.0)
        chg = float(rk.get("change_pct") or 0.0) * 100
        marks = []
        if lu >= 1:
            marks.append("⚠️涨停")
            n_limitup += 1
        if ld >= 1:
            marks.append("⚠️跌停")
        if (row.get("amount") or 0) < 5e7:
            marks.append("低流动<5kw")
        if not marks:
            marks.append("✓")
        flag = "L" if lu >= 1 else ""
        print(f"{i:<4}{sym:<12}{close:>7.2f}{score:>8.2f}{lu:>4}{turn:>6.1f}%{chg:>+6.1f}%  {','.join(marks)}")
        lines.append(f"{i},{sym},{close:.2f},{score:.2f},{flag},{turn:.2f},{chg:.2f},{'|'.join(marks)}")

    print(f"\n上榜 {len(rows)} 只, 其中涨停 {n_limitup} 只 (建议跳过)")
    if args.csv:
        Path(args.csv).write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"✅ CSV 已保存: {args.csv}")
    return 0


if __name__ == "__main__":
    sys.exit(main())