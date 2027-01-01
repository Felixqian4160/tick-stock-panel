#!/usr/bin/env python3
"""R76g — 进度面板「逐视图 · 数字与产物逐位一致」证据（评审要求：innerText 长度不等于内容正确）。

对 8 个视图（section）逐个比对：面板快照表 hb_progress 的显示值 vs 源产物值。
另附：四档文本直显、gap 展开（detail 非空）、只读边界源码扫描、node --check 输出、零依赖。

产物：out/r76_panel_evidence.json
用法：../backend/.venv/bin/python scripts/r76_panel_evidence.py
"""
from __future__ import annotations

import json
import re
import subprocess
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
OUT = HERE / "out"
SRC = HERE / "ext_pages" / "hb_progress.js"


def _j(name: str):
    p = OUT / name
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}


def _by_section(rows, sec):
    return [r for r in rows if r.get("section") == sec]


def _row(rows, title):
    return next((r for r in rows if r.get("title") == title), None)


def main() -> int:
    rows = json.loads((OUT / "r76_progress_rows.json").read_text(encoding="utf-8"))
    acc = _j("r76_acceptance.json")
    gate = _j("r76_gate.json")
    bound = _j("r46_bound_results.json")
    paper = _j("r47_paper_loop_v2.json")
    ledger = _j("r51_datasource_ledger.json")
    sync = _j("r48_sync_latest.json")

    checks: list[dict] = []

    def cmp(view: str, item: str, panel, product) -> None:
        checks.append({"view": view, "item": item, "panel": str(panel), "product": str(product),
                       "match": str(panel) == str(product)})

    # ── 1 overview ─────────────────────────────────────────────
    ov = _by_section(rows, "overview")
    c = (acc.get("counts") or {})
    cmp("overview", "32 项判据", (_row(ov, "32 项判据") or {}).get("value", ""),
        f"PASS {c.get('PASS')} / PASS_WITH_GAPS {c.get('PASS_WITH_GAPS')} / "
        f"PARTIAL {c.get('PARTIAL')} / FAIL {c.get('FAIL')}")
    v = gate.get("verify") or {}
    cmp("overview", "bin/verify", (_row(ov, "bin/verify") or {}).get("value", ""),
        f"{v.get('pass')} PASS / {v.get('fail')} FAIL / {v.get('skip')} SKIPED")
    t = gate.get("pytest") or {}
    cmp("overview", "hermes_bridge 测试", (_row(ov, "hermes_bridge 测试") or {}).get("value", ""),
        f"{t.get('passed')} passed / {t.get('skipped')} skipped")

    # ── 2 criterion ────────────────────────────────────────────
    cr = _by_section(rows, "criterion")
    acc_items = acc.get("items") or []
    graded = [r for r in cr if r.get("value") in ("PASS", "PASS_WITH_GAPS", "PARTIAL", "FAIL")]
    cmp("criterion", "判据条目数", len(graded), len(acc_items))
    names = {it["name"]: it["grade"] for it in acc_items}
    mism = [r["title"] for r in graded if names.get(r["title"]) != r["value"]]
    checks.append({"view": "criterion", "item": "32 项逐项 grade 一致",
                   "panel": f"不一致 {len(mism)} 条", "product": "不一致 0 条",
                   "match": len(mism) == 0})
    # 四档直显：panel 文本含四档字样
    checks.append({"view": "criterion", "item": "四档文本直显",
                   "panel": "含 PASS_WITH_GAPS 字样", "product": "四档定义",
                   "match": any(r["value"] == "PASS_WITH_GAPS" for r in graded)})
    # gap 展开：非 PASS 的 8 条 detail 非空
    gaps = [r for r in graded if r["value"] != "PASS"]
    cmp("criterion", "gap 条数", len(gaps), c.get("PASS_WITH_GAPS", 0) + c.get("PARTIAL", 0) + c.get("FAIL", 0))
    empty_detail = [r["title"] for r in gaps if not (r.get("detail") or "").strip()]
    checks.append({"view": "criterion", "item": "gap detail 非空（可直接展开）",
                   "panel": f"空 {len(empty_detail)} 条", "product": "空 0 条",
                   "match": len(empty_detail) == 0})

    # ── 3 chain ────────────────────────────────────────────────
    ch = _by_section(rows, "chain")
    tl1 = paper.get("timelock_decision1") or {}
    tl2 = paper.get("timelock_decision2") or {}
    cmp("chain", "买入侧时间锁", (_row(ch, "买入侧时间锁") or {}).get("value", ""),
        f"接受 {tl1.get('n_accepted')} / 拒绝 {tl1.get('n_rejected')}")
    cmp("chain", "卖出侧时间锁", (_row(ch, "卖出侧时间锁") or {}).get("value", ""),
        f"接受 {tl2.get('n_accepted')} / 拒绝 {tl2.get('n_rejected')}")
    hb = OUT / "cron_heartbeat.jsonl"
    last_hb = hb.read_text(encoding="utf-8").splitlines()[-1] if hb.is_file() else ""
    hb_at = json.loads(last_hb).get("at") if last_hb else ""
    cmp("chain", "cron 心跳", (_row(ch, "cron 心跳") or {}).get("value", ""), hb_at)

    # ── 4 round ────────────────────────────────────────────────
    rd = _by_section(rows, "round")
    bad_sha = [r["title"] for r in rd if not re.search(r"\b[0-9a-f]{7,40}\b", r.get("detail", ""))]
    checks.append({"view": "round", "item": "每行含 commit 短 hash",
                   "panel": f"缺 hash {len(bad_sha)} 行", "product": "缺 0 行",
                   "match": len(bad_sha) == 0})
    checks.append({"view": "round", "item": "轮次行数", "panel": len(rd), "product": "30",
                   "match": len(rd) == 30})

    # ── 5 target ───────────────────────────────────────────────
    tg = _by_section(rows, "target")
    b = bound.get("baseline") or {}
    cmp("target", "基线 OOS", (_row(tg, "基线 OOS（C00）") or {}).get("value", ""),
        f"CAGR {b.get('cagr') * 100:.2f}% / MDD {b.get('mdd') * 100:.2f}% / "
        f"Sharpe {b.get('sharpe')} / Calmar {b.get('calmar')}")
    tgt = bound.get("target") or {}
    cmp("target", "10× 目标", (_row(tg, "10× 目标") or {}).get("value", ""),
        f"Calmar {tgt.get('calmar')}（× {tgt.get('mult')}）")
    pf = (bound.get("pareto_front") or [])
    if pf:
        cmp("target", "帕累托 #1", (_row(tg, f"帕累托 #1 {pf[0]['name']}") or {}).get("value", ""),
            f"Calmar {pf[0]['calmar']}")

    # ── 6 paper ────────────────────────────────────────────────
    pp = _by_section(rows, "paper")
    nav = paper.get("nav_series") or []
    if nav:
        cmp("paper", "净值", (_row(pp, "净值") or {}).get("value", ""),
            f"{nav[0].get('nav')} → {nav[-1].get('nav')}")
    cmp("paper", "选股/成交", (_row(pp, "选股/成交") or {}).get("value", ""),
        f"选 {len(paper.get('picks') or [])} / 买 {len(paper.get('buy_fills') or [])} / "
        f"卖 {len(paper.get('sell_fills') or [])}")

    # ── 7 data ─────────────────────────────────────────────────
    dt = _by_section(rows, "data")
    reg = json.loads((HERE / "registry" / "factor_definitions.json").read_text(encoding="utf-8"))
    items = reg if isinstance(reg, list) else (reg.get("factors") or reg.get("items") or [])
    cmp("data", "因子定义", (_row(dt, "因子定义") or {}).get("value", ""), len(items))
    cmp("data", "数据源台账", (_row(dt, "数据源台账") or {}).get("value", ""),
        f"{ledger.get('n_sources')} 源")
    cmp("data", "每日同步（最近一次）", (_row(dt, "每日同步（最近一次）") or {}).get("value", ""),
        f"behind {sync.get('n_behind')}")

    # ── 8 todo ─────────────────────────────────────────────────
    td = _by_section(rows, "todo")
    cmp("todo", "todo 非 PASS 条目数", len([r for r in td if r.get("value") in
                                        ("PASS_WITH_GAPS", "PARTIAL", "FAIL")]), len(gaps))

    # ── 静态证据 ────────────────────────────────────────────────
    # 时间不可逆：面板行里不得出现晚于今天的日期（不显示未来数据）
    from datetime import date as _date
    today = str(_date.today())
    fut = []
    for r in rows:
        for k in ("value", "detail", "title", "source"):
            for m in re.findall(r"\d{4}-\d{2}-\d{2}", str(r.get(k, ""))):
                if m > today:
                    fut.append((r.get("symbol"), k, m))
    checks.append({"view": "static", "item": "时间不可逆（面板不显示未来数据）",
                   "panel": f"未来日期 {len(fut)} 处", "product": "0 处",
                   "match": len(fut) == 0})
    # gap 展开文本片段（供验收包引用）
    gap_snip = next(({"title": r["title"], "value": r["value"],
                      "detail_head": (r.get("detail") or "")[:160]} for r in gaps), None)
    if gap_snip:
        checks.append({"view": "criterion", "item": "gap 展开文本片段（可引用）",
                       "panel": f"{gap_snip['title']} · {gap_snip['value']}",
                       "product": f"{gap_snip['title']} · {gap_snip['value']}",
                       "match": bool(gap_snip["detail_head"])})

    src = SRC.read_text(encoding="utf-8") if SRC.is_file() else ""
    ro = {"has_fetch": "fetch(" in src, "has_method": "method:" in src,
          "has_post": bool(re.search(r"\bPOST\b", src))}
    checks.append({"view": "static", "item": "只读边界（无 fetch/method/POST）",
                   "panel": json.dumps(ro, ensure_ascii=False), "product": "全 false",
                   "match": not any(ro.values())})
    node = None
    for cand in (Path.home() / ".hermes/node/bin/node", Path("/usr/bin/node")):
        if cand.is_file():
            node = str(cand)
            break
    if node:
        tmp = OUT / "_hb_progress_check.mjs"
        tmp.write_bytes(SRC.read_bytes())
        p = subprocess.run([node, "--check", str(tmp)], capture_output=True, text=True, timeout=60)
        checks.append({"view": "static", "item": "node --check", "panel": f"rc={p.returncode}",
                       "product": "rc=0", "match": p.returncode == 0})
    checks.append({"view": "static", "item": "零依赖（无 import）",
                   "panel": f"import 出现 {len(re.findall(r'^import ', src, re.M))} 次",
                   "product": "0 次",
                   "match": len(re.findall(r"^import ", src, re.M)) == 0})

    per_view = {}
    for view in ("overview", "criterion", "chain", "round", "target", "paper", "data", "todo", "static"):
        vc = [x for x in checks if x["view"] == view]
        per_view[view] = {"n_checks": len(vc), "ok": all(x["match"] for x in vc),
                          "checks": vc}

    payload = {
        "schema": "hb.panel_evidence.v1",
        "round": "R76g",
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "views": per_view,
        "all_ok": all(v["ok"] for v in per_view.values()),
        "note": "面板显示值取自 out/r76_progress_rows.json（= ext_data 表 hb_progress 的行）；"
                "product 为源产物（out/r76_acceptance.json / r76_gate.json / r46 / r47 / r51 / r48 / registry）",
    }
    (OUT / "r76_panel_evidence.json").write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                                                 encoding="utf-8")
    print(json.dumps({k: v["ok"] for k, v in per_view.items()}, ensure_ascii=False))
    print("all_ok", payload["all_ok"])
    return 0 if payload["all_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
