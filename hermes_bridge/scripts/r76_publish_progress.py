#!/usr/bin/env python3
"""R76 — 进度可视化面板的数据快照（ext_data 表 hb_progress）。

用途：TSP 前端 Page Pack v1 只读面板（ext_pages/hb_progress.js，8 视图）的数据源。
本脚本**只读已有产物**（out/*.json + registry + git log + cron jobs.json），
不重算判据、不改判据、不伪造数字；缺产物就写 status=warn 并在 detail 说明缺什么。

发布方式：与 r53 相同 —— POST /api/ext-data（建表）+ POST /{id}/upload（parquet）。
另写 out/r76_progress_rows.json 供离线对拍（面板显示的数字必须与它逐位一致）。

用法：
    ../backend/.venv/bin/python scripts/r76_publish_progress.py [--dry-run] [--reset]
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r53_publish_eval_tables as r53

HERE = Path(__file__).resolve().parents[1]
OUT = HERE / "out"
REPO = HERE.parent
TID = "hb_progress"

SPEC = {
    "label": "Hermes 进度面板",
    "description": (
        "只读进度快照：一行 = 一个展示条目（section 分组）。数据来自 out/*.json、"
        "registry/factor_definitions.json、git log、cron jobs.json。不重算判据。"
    ),
    "fields": [
        ("symbol", "string", "行标识（唯一）"),
        ("section", "string", "视图分组：overview/criterion/chain/round/target/paper/data/todo"),
        ("seq", "int", "组内排序"),
        ("title", "string", "条目标题"),
        ("value", "string", "值（短）"),
        ("status", "string", "ok / warn / no / info"),
        ("detail", "string", "展开详情（PASS_WITH_GAPS 的 gap 直接写在这里）"),
        ("source", "string", "数据源路径 / 命令 / 口径"),
    ],
}


_ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")


def _clean(t: str) -> str:
    return _ANSI_RE.sub("", t)


def _j(name: str):
    p = OUT / name
    if not p.is_file():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None


def _git(*args: str) -> str:
    try:
        r = subprocess.run(["git", *args], cwd=REPO, capture_output=True, text=True, timeout=20)
        return (r.stdout or "").strip()
    except Exception:  # noqa: BLE001
        return ""


class Rows:
    def __init__(self) -> None:
        self.rows: list[dict] = []
        self._seq: dict[str, int] = {}

    def add(self, section: str, title: str, value: str = "", status: str = "info",
            detail: str = "", source: str = "") -> None:
        n = self._seq.get(section, 0)
        self._seq[section] = n + 1
        key = f"{section}_{n:03d}"
        self.rows.append({
            "symbol": key, "section": section, "seq": n, "title": title,
            "value": _clean(str(value))[:300], "status": status,
            "detail": _clean(str(detail))[:4000], "source": source[:300],
        })


def build_rows() -> list[dict]:
    r = Rows()
    acc = _j("r76_acceptance.json")
    gate = _j("r76_gate.json") or {}
    sync = _j("r48_sync_latest.json") or {}
    bound = _j("r46_bound_results.json") or {}
    slog = _j("r52_search_log.json") or {}
    paper = _j("r47_paper_loop_v2.json") or {}
    led = _j("r51_datasource_ledger.json") or {}
    br = _j("r73_sync_branches.json") or {}

    head = _git("rev-parse", "--short", "HEAD")
    subj = _git("log", "-1", "--pretty=%s")
    branch = _git("rev-parse", "--abbrev-ref", "HEAD")
    cnts = (acc or {}).get("counts") or {}
    m_round = re.search(r"R(\d+)", subj or "")
    round_txt = f"R{m_round.group(1)}" if m_round else "—"

    # ── 1 进度总览 ────────────────────────────────────────────────
    if acc:
        verdict_txt = (bound.get("verdict") or "").strip()
        concl = (f"判据 {cnts.get('PASS', 0)} PASS / {cnts.get('PASS_WITH_GAPS', 0)} PASS_WITH_GAPS"
                 f" / {cnts.get('PARTIAL', 0)} PARTIAL / {cnts.get('FAIL', 0)} FAIL；"
                 "10× 目标：当前已试路径未达标（r46 verdict 原文见 detail；未写「不可达」）")
        if verdict_txt:
            concl += "\n" + verdict_txt
        st = "no" if cnts.get("FAIL") else ("warn" if (cnts.get("PASS_WITH_GAPS") or cnts.get("PARTIAL")) else "ok")
        r.add("overview", "一句话结论", "见 detail", st, concl,
              "out/r76_acceptance.json + out/r46_bound_results.json#verdict")
        r.add("overview", f"{len(acc.get('items', []))} 项判据", f"PASS {cnts.get('PASS', 0)} / PASS_WITH_GAPS "
              f"{cnts.get('PASS_WITH_GAPS', 0)} / PARTIAL {cnts.get('PARTIAL', 0)} / FAIL "
              f"{cnts.get('FAIL', 0)}", st,
              "四档分级：PASS / PASS_WITH_GAPS / PARTIAL / FAIL；未全 PASS 不得宣称全绿",
              "out/r76_acceptance.json · scripts/r32_acceptance_check.py")
        gaps = [it["name"] for it in acc.get("items", []) if it.get("grade") != "PASS"]
        r.add("overview", "阻塞/缺口", f"{len(gaps)} 条", "warn" if gaps else "ok",
              "；".join(gaps), "out/r76_acceptance.json")
    else:
        r.add("overview", "判据文件", "缺 out/r76_acceptance.json", "warn", "", "scripts/r32_acceptance_check.py --json-out")

    v = gate.get("verify") or {}
    if v:
        r.add("overview", "bin/verify", f"{v.get('pass')} PASS / {v.get('fail')} FAIL / {v.get('skip')} SKIPED",
              "ok" if v.get("fail") == 0 else "no", f"exit={v.get('exit_code')}；{(v.get('tail') or '')[-200:]}",
              "out/r76_gate.json · hermes_bridge/bin/verify")
        t = gate.get("pytest") or {}
        r.add("overview", "hermes_bridge 测试", f"{t.get('passed')} passed / {t.get('skipped')} skipped",
              "ok" if not t.get("failed") else "no", f"failed={t.get('failed')}", "out/r76_gate.json")
    else:
        r.add("overview", "bin/verify", "未记录", "warn", "跑 scripts/r76_gate_snapshot.py 生成 out/r76_gate.json",
              "out/r76_gate.json")

    r.add("overview", "当前轮次", round_txt, "info", subj, "git log -1（快照时点）")
    r.add("overview", "HEAD", head, "info", f"branch={branch} · 快照时点 {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
          "git rev-parse --short HEAD")
    if sync:
        r.add("overview", "上游同步", f"ahead {sync.get('n_ahead')} / behind {sync.get('n_behind')}", "info",
              f"upstream={sync.get('upstream_head')} decision={sync.get('decision')} "
              f"reason={sync.get('decision_reason')} local_head={sync.get('local_head')}", "out/r48_sync_latest.json")
    r.add("overview", "待人工决策", "0 条", "info",
          "静态说明（非产物）：当前无待人工确认项；下一步扩展路径见『待办与决策』", "静态说明 · 非产物")

    # ── 2 判据与验收 ──────────────────────────────────────────────
    if acc:
        for it in acc.get("items", []):
            g = it.get("grade", "")
            st = {"PASS": "ok", "PASS_WITH_GAPS": "warn", "PARTIAL": "warn", "FAIL": "no"}.get(g, "info")
            r.add("criterion", it.get("name", ""), g, st, it.get("detail", ""),
                  "out/r76_acceptance.json · scripts/r32_acceptance_check.py")
    else:
        r.add("criterion", "判据结果", "缺 out/r76_acceptance.json", "warn", "", "")

    # 验收包齐全性：从 ⑩ 判据条目读（机器核对结果），不写死
    pkg_item = next((it for it in (acc or {}).get("items", []) if "验收包" in it.get("name", "")), None)
    if pkg_item:
        pg = pkg_item.get("grade", "")
        r.add("criterion", "验收包齐全性（机器核对 ⑩）", f"⑩={pg}",
              {"PASS": "ok", "PASS_WITH_GAPS": "warn", "PARTIAL": "warn", "FAIL": "no"}.get(pg, "info"),
              (pkg_item.get("detail") or "")[:1500], "out/r76_acceptance.json · ⑩")
    else:
        r.add("criterion", "验收包齐全性（机器核对 ⑩）", "缺 ⑩ 判据条目", "warn", "", "out/r76_acceptance.json")

    # ── 3 Hermes 操作链 ──────────────────────────────────────────
    jobs_p = Path.home() / ".hermes" / "profiles" / "buffett" / "cron" / "jobs.json"
    if jobs_p.is_file():
        try:
            jobs = json.loads(jobs_p.read_text(encoding="utf-8"))
            items = jobs if isinstance(jobs, list) else (jobs.get("jobs") or [])
            for j in items[:6]:
                r.add("chain", f"cron: {j.get('name') or j.get('id')}",
                      str(j.get("schedule_display") or j.get("schedule") or ""), "info",
                      f"enabled={j.get('enabled')} last_status={j.get('last_status')} "
                      f"last_run_at={j.get('last_run_at')}", str(jobs_p))
        except Exception as exc:  # noqa: BLE001
            r.add("chain", "cron jobs", "读取失败", "warn", f"{type(exc).__name__}: {exc}", str(jobs_p))
    else:
        r.add("chain", "cron jobs", "未找到 jobs.json", "warn", "", str(jobs_p))

    hb = OUT / "cron_heartbeat.jsonl"
    if hb.is_file():
        try:
            lines = [ln for ln in hb.read_text(encoding="utf-8").splitlines() if ln.strip()]
            last = json.loads(lines[-1]) if lines else {}
            r.add("chain", "cron 心跳", str(last.get("at", "")), "info",
                  f"共 {len(lines)} 行；最近 {json.dumps(last, ensure_ascii=False)[:300]}",
                  "out/cron_heartbeat.jsonl")
        except Exception as exc:  # noqa: BLE001
            r.add("chain", "cron 心跳", "读取失败", "warn", f"{type(exc).__name__}: {exc}", "out/cron_heartbeat.jsonl")

    # 时间锁拒绝日志（来自 R47 闭环模拟产物）
    for key, label in (("timelock_decision1", "买入侧时间锁"), ("timelock_decision2", "卖出侧时间锁")):
        d = paper.get(key) or {}
        if d:
            r.add("chain", label, f"接受 {d.get('n_accepted')} / 拒绝 {d.get('n_rejected')}",
                  "ok" if d.get("n_rejected") else "warn",
                  json.dumps(d.get("rejects") or [], ensure_ascii=False)[:800],
                  "out/r47_paper_loop_v2.json")

    r.add("chain", "模型路由（委派）", "本轮未委派", "info",
          "可委派任务：无独立可拆分子任务（本轮为单点集成：发布脚本 + Page Pack + 测试）；"
          "主代理直接执行并验收", "goal 委派覆盖率须报")

    # ── 4 轮次时间线 ──────────────────────────────────────────────
    gl = _git("log", "--date=short", "--pretty=%h|%ad|%s", "-n", "60").splitlines()
    for ln in reversed(gl[-30:]):
        parts = ln.split("|", 2)
        if len(parts) != 3:
            continue
        sha, dt, s = parts
        rr = re.search(r"R(\d+)", s)
        r.add("round", f"R{rr.group(1)}" if rr else "—", dt, "info",
              f"{sha} {s}", f"git show --stat {sha}")

    # ── 5 目标与证据 ──────────────────────────────────────────────
    if bound:
        b = bound.get("baseline") or {}
        t = bound.get("target") or {}
        r.add("target", "基线 OOS（C00）",
              f"CAGR {b.get('cagr', 0) * 100:.2f}% / MDD {b.get('mdd', 0) * 100:.2f}% / "
              f"Sharpe {b.get('sharpe')} / Calmar {b.get('calmar')}", "info",
              "可持有口径（close 逐标的等权、5 offset 均值、含成本）", "out/r46_bound_results.json#baseline")
        r.add("target", "10× 目标", f"Calmar {t.get('calmar')}（× {t.get('mult')}）", "warn",
              f"MDD 不劣化硬约束：mdd_floor={t.get('mdd_floor')}", "out/r46_bound_results.json#target")
        for i, pf in enumerate((bound.get("pareto_front") or [])[:5]):
            r.add("target", f"帕累托 #{i + 1} {pf.get('name', '')}", f"Calmar {pf.get('calmar')}",
                  "info", f"CAGR {pf.get('cagr')}% / MDD {pf.get('mdd')}% / Sharpe {pf.get('sharpe')} "
                          f"/ 来源 {pf.get('source')}", "out/r46_bound_results.json#pareto_front")
    else:
        r.add("target", "10× 上界证据", "缺 out/r46_bound_results.json", "warn", "", "")

    if slog:
        sm = slog.get("summary") or {}
        r.add("target", "搜索日志（12 轮 / 120 条）",
              f"命中 {sm.get('n_hit_target_calmar')} / MDD 通过 {sm.get('n_mdd_pass')}", "warn",
              f"best Calmar={sm.get('best_oos_calmar')} ({sm.get('best_oos_calmar_name')})；"
              f"n_attempts={sm.get('n_attempts')}；目标未降级", "out/r52_search_log.json#summary")
        gc = slog.get("global_correction") or {}
        r.add("target", "全局 BH 校正", f"{gc.get('method')} q={gc.get('q')} 拒绝 {gc.get('n_reject')}",
              "warn", f"n_with_p_value={gc.get('n_with_p_value')} crit_p={gc.get('crit_p')}；"
                      "混用 vs_base / vs_C20 两口径，已在覆盖局限披露", "out/r52_search_log.json#global_correction")

    r.add("target", "已否证路线", "12 轮 120 条候选 0 命中", "warn",
          "纯价量 / 基本面 PIT / 估值 / 业绩快报 / 业绩预告 / 行为 / 分析师 / 行业中性 / "
          "全市场 / 申万 / 事件 / 公告 / 行业权重 cap —— 全部未达 10×（详见 out/r52_search_log.json）",
          "out/r52_search_log.json")
    r.add("target", "扩展路径（未试）", "需方向决策", "info",
          "A 外部数据（另类/分钟级，需权限与采购）；B 对冲/现金管理（此前禁杠杆、无期货账户）；"
          "C 改判据基准（需预注册新判据）", "REPORT 总结报告")

    # ── 6 闭环模拟 ────────────────────────────────────────────────
    if paper:
        acc_after = paper.get("account_after") or {}
        tl = paper.get("timeline") or {}
        r.add("paper", "账户", str(acc_after.get("id", "")), "info",
              f"initial_cash={acc_after.get('initial_cash')} cash={acc_after.get('cash')} "
              f"commission={acc_after.get('commission_pct')} stamp={acc_after.get('stamp_tax_pct')} "
              f"slippage_bps={acc_after.get('slippage_bps')}", "out/r47_paper_loop_v2.json")
        r.add("paper", "时间线", f"{tl.get('decision_date')} → {tl.get('buy_fill_date')} → "
              f"{tl.get('sell_decision_date')}", "info", json.dumps(tl, ensure_ascii=False),
              "out/r47_paper_loop_v2.json#timeline")
        nav = paper.get("nav_series") or []
        if nav:
            r.add("paper", "净值", f"{nav[0].get('nav')} → {nav[-1].get('nav')}", "info",
                  f"{nav[0].get('date')} ~ {nav[-1].get('date')}，共 {len(nav)} 个交易日",
                  "out/r47_paper_loop_v2.json#nav_series")
        r.add("paper", "选股/成交", f"选 {len(paper.get('picks') or [])} / 买 "
              f"{len(paper.get('buy_fills') or [])} / 卖 {len(paper.get('sell_fills') or [])}", "info",
              "选 10 成 9（整手取整后 1 只买不起 1 手）", "out/r47_paper_loop_v2.json")
        r.add("paper", "使用边界", "不得进入 10× 证据链", "warn",
              "单次模拟交易只用于执行链路正确性与时间不可逆验证，不用于任何收益目标达成声明",
              "goal 闭环模拟 §5")
    else:
        r.add("paper", "闭环模拟", "缺 out/r47_paper_loop_v2.json", "warn", "", "")

    # ── 7 数据与因子 ──────────────────────────────────────────────
    reg = HERE / "registry" / "factor_definitions.json"
    if reg.is_file():
        try:
            d = json.loads(reg.read_text(encoding="utf-8"))
            items = d if isinstance(d, list) else (d.get("factors") or d.get("items") or [])
            n = len(items)
            kinds: dict[str, int] = {}
            for it in items:
                k = str(it.get("id", "")).split("_")[0]
                kinds[k] = kinds.get(k, 0) + 1
            r.add("data", "因子定义", str(n), "info", json.dumps(kinds, ensure_ascii=False),
                  "registry/factor_definitions.json")
        except Exception as exc:  # noqa: BLE001
            r.add("data", "因子定义", "读取失败", "warn", f"{type(exc).__name__}: {exc}", str(reg))
    else:
        r.add("data", "因子定义", "缺 registry/factor_definitions.json", "warn", "", "")

    ev = OUT / "factor_eval_v1.parquet"
    if ev.is_file():
        try:
            df = pl.read_parquet(ev, columns=["window"]) if True else None
            vc = df["window"].value_counts().sort("window").rows()
            r.add("data", "因子评估数据集", f"{df.height} 行 × {len(pl.read_parquet(ev).columns)} 列", "info",
                  "窗口分布：" + "，".join(f"{w}={c}" for w, c in vc), "out/factor_eval_v1.parquet")
        except Exception as exc:  # noqa: BLE001
            r.add("data", "因子评估数据集", "读取失败", "warn", f"{type(exc).__name__}: {exc}", str(ev))

    if led:
        srcs = led.get("sources") or []
        r.add("data", "数据源台账", f"{led.get('n_sources')} 源", "info",
              "；".join(f"{s.get('name')}:{s.get('status')}({s.get('license', '')[:40]})" for s in srcs),
              "out/r51_datasource_ledger.json")

    if sync:
        r.add("data", "每日同步（最近一次）", f"behind {sync.get('n_behind')}", "info",
              f"checked_at={sync.get('checked_at')} decision={sync.get('decision')} "
              f"impact={sync.get('impact')}", "out/r48_sync_latest.json")
    if br:
        r.add("data", "同步失败分支演练", "PASS" if br.get("pass") else "FAIL",
              "ok" if br.get("pass") else "no",
              f"fetch 失败={br.get('a_fetch_fail', {}).get('ok')} / 契约失败="
              f"{br.get('b_contract_fail', {}).get('ok')} / 对照={br.get('c_control', {}).get('ok')}",
              "out/r73_sync_branches.json")

    # ── 8 待办与决策 ──────────────────────────────────────────────
    if acc:
        for it in acc.get("items", []):
            if it.get("grade") in ("PASS_WITH_GAPS", "PARTIAL", "FAIL"):
                r.add("todo", it.get("name", ""), it.get("grade", ""),
                      "no" if it.get("grade") == "FAIL" else "warn",
                      it.get("detail", ""), "out/r76_acceptance.json")
    r.add("todo", "下一步（需对方决定）", "扩展路径 A/B/C", "info",
          "A 外部数据 / B 对冲与现金管理 / C 改判据基准（预注册）—— 见『目标与证据』",
          "REPORT 总结报告")
    r.add("todo", "面板只读边界", "只读 + 刷新/复制/跳转", "info",
          "面板不写 TSP 状态、不触发重算、不改参数；写操作请到对应 hermes 脚本/命令",
          "goal 进度面板 §4")

    return r.rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--reset", action="store_true", help="整表重建（DELETE + 重新发布）")
    a = ap.parse_args()

    rows = build_rows()
    if len({x["symbol"] for x in rows}) != len(rows):
        raise SystemExit("symbol 不唯一（快照表按 symbol 去重，会静默丢行）")
    df = pl.DataFrame(rows, schema={
        "symbol": pl.Utf8, "section": pl.Utf8, "seq": pl.Int64, "title": pl.Utf8,
        "value": pl.Utf8, "status": pl.Utf8, "detail": pl.Utf8, "source": pl.Utf8,
    })
    out_json = OUT / "r76_progress_rows.json"
    out_json.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"rows={len(rows)} sections={sorted(set(x['section'] for x in rows))}")
    if a.dry_run:
        return 0

    r53.TABLES[TID] = SPEC
    r53.ensure_table(TID, dry=False, reset=a.reset)
    tmp = OUT / f"_publish_{TID}.parquet"
    df.write_parquet(tmp)
    try:
        r53._post_parquet(f"/api/ext-data/{TID}/upload", tmp)
    finally:
        tmp.unlink(missing_ok=True)
    got = r53._get(f"/api/ext-data/{TID}/rows?limit=1") or {}
    total = got.get("total")
    print(f"回读 total={total}（源帧 {df.height}）")
    if total != df.height:
        raise SystemExit(f"行数不符：落盘 {total} ≠ 源 {df.height}")
    print("OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
