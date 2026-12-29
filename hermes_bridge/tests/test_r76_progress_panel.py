# ruff: noqa: N802
"""R76 — 进度面板（hb.progress, Page Pack v1 只读）与数据快照的回归锁。

锁：
  G1 产物契约：id hb.progress / apiVersion 1 / path /hb-progress / export default / mount
  G2 8 视图字符串齐全（总览 / 判据与验收 / 操作链 / 轮次时间线 / 目标与证据 / 闭环模拟 / 数据与因子 / 待办与决策）
  G3 零依赖 ES 模块：node --check(.mjs) 通过
  G4 只读：源码不得含 fetch( / method: （不改 TSP 状态、不触发重算）
  G5 服务分发：/api/ext-pages/hb_progress/bundle.js sha256 与源一致；enabled/manifest 回填
  G6 数字逐位一致：hb_progress 快照表 rows == out/r76_progress_rows.json；
     criterion 行 == out/r76_acceptance.json items（逐项 grade/title 相等）
  G7 PASS_WITH_GAPS 的 gap 在快照里 detail 非空（面板直接展开）；每行有 source
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import urllib.request
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
BUNDLE = HERE / "ext_pages" / "hb_progress.js"
ROWS_JSON = HERE / "out" / "r76_progress_rows.json"
ACC_JSON = HERE / "out" / "r76_acceptance.json"
BASE = "http://127.0.0.1:3018"
PACK_ID = "hb_progress"
VIEWS = ["总览", "判据与验收", "操作链", "轮次时间线", "目标与证据", "闭环模拟", "数据与因子", "待办与决策"]


def _src() -> str:
    if not BUNDLE.is_file():
        pytest.skip("页面包源不存在")
    return BUNDLE.read_text(encoding="utf-8")


def _get(path: str):
    with urllib.request.urlopen(f"{BASE}{path}", timeout=20) as r:
        return json.loads(r.read().decode() or "null")


def _rows() -> list[dict]:
    return _get(f"/api/ext-data/{PACK_ID}/rows?limit=5000").get("rows") or []


def test_G1_manifest_contract():
    src = _src()
    assert re.search(r"id:\s*'hb\.progress'", src), "扩展 id 必须是 hb.progress"
    assert re.search(r"apiVersion:\s*1\b", src)
    assert re.search(r"path:\s*'/hb-progress'", src)
    assert "export default extension" in src
    assert "mount:" in src
    assert re.search(r"routeId:\s*'hb-progress'", src)
    assert PACK_ID == "hb_progress" and "hb.progress".replace(".", "_") == PACK_ID


def test_G2_eight_views_present():
    src = _src()
    for v in VIEWS:
        assert v in src, f"缺视图 {v}"


def test_G3_node_check_esm():
    node = None
    for cand in (Path.home() / ".hermes/node/bin/node", Path("/usr/local/bin/node"), Path("/usr/bin/node")):
        if cand.is_file():
            node = str(cand)
            break
    if node is None:
        pytest.skip("环境无 node，ESM 语法检查未执行（不得当作通过）")
    tmp = HERE / "out" / "_hb_progress_check.mjs"
    tmp.write_bytes(BUNDLE.read_bytes())
    p = subprocess.run([node, "--check", str(tmp)], capture_output=True, text=True, timeout=60)
    assert p.returncode == 0, f"ESM 语法错误: {p.stderr[:400]}"


def test_G4_read_only_no_mutation():
    src = _src()
    assert "fetch(" not in src, "面板不得直接 fetch（绕过宿主 ctx.api）"
    assert "method:" not in src, "面板不得并发起写请求"


def test_G5_served_bundle_and_manifest():
    with urllib.request.urlopen(f"{BASE}/api/ext-pages/{PACK_ID}/bundle.js", timeout=20) as r:
        served = r.read()
    assert hashlib.sha256(served).hexdigest() == hashlib.sha256(BUNDLE.read_bytes()).hexdigest()
    packs = _get("/api/ext-pages")
    hit = next((x for x in packs if x.get("id") == PACK_ID), None)
    assert hit and hit.get("enabled") and hit.get("label") and hit.get("path") and not hit.get("error")


def test_G6_rows_match_source_products():
    if not ROWS_JSON.is_file():
        pytest.skip("缺 out/r76_progress_rows.json")
    src_rows = json.loads(ROWS_JSON.read_text(encoding="utf-8"))
    rows = _rows()
    assert len(rows) == len(src_rows), f"快照表 {len(rows)} != 产物 {len(src_rows)}（逐位一致）"
    by = {r["symbol"]: r for r in rows}
    for s in src_rows:
        assert s["symbol"] in by, f"缺行 {s['symbol']}"
        assert by[s["symbol"]]["title"] == s["title"]
        assert by[s["symbol"]]["value"] == s["value"]

    if ACC_JSON.is_file():
        acc = json.loads(ACC_JSON.read_text(encoding="utf-8"))
        crit = [r for r in rows if r.get("section") == "criterion" and r.get("value") in
                ("PASS", "PASS_WITH_GAPS", "PARTIAL", "FAIL")]
        assert len(crit) == len(acc["items"]), "criterion 行数必须等于判据条目数"
        acc_grades = {it["name"]: it["grade"] for it in acc["items"]}
        for r in crit:
            assert acc_grades.get(r["title"]) == r["value"], f"{r['title']} 的 grade 与判据不一致"


def test_G7_gaps_expanded_and_sources_present():
    rows = _rows()
    gaps = [r for r in rows if r.get("section") == "criterion" and r.get("value") != "PASS"
            and r.get("value") in ("PASS_WITH_GAPS", "PARTIAL", "FAIL")]
    assert gaps, "应有 PASS_WITH_GAPS 条目"
    for g in gaps:
        assert (g.get("detail") or "").strip(), f"gap {g['title']} 的 detail 为空（面板无法展开）"
    with_src = sum(1 for r in rows if (r.get("source") or "").strip())
    assert with_src / max(1, len(rows)) >= 0.9, f"source 覆盖率过低 {with_src}/{len(rows)}"


def test_G8_traceable_ops_and_staleness_hint():
    """可追溯（点开可见原始 JSON）+ 有限操作（复制来源/标已阅）+ 刷新一致性提示。"""
    src = _src()
    for s in ("原始 JSON", "复制来源", "标已阅", "快照时间", "面板缓存过期"):
        assert s in src, f"缺 {s}"
    assert "extDataRows('hb_progress', { limit: 1 })" in src, "切换页签时的轻量探测缺失"
