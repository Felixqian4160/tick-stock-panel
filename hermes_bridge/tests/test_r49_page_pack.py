# ruff: noqa: N802
"""R49 前端集成（TSP Page Pack）的回归测试。

锁定不变量：
  F1 产物契约：id 合法/命名空间化、apiVersion=1、path 静态非根、export default、含 mount
  F2 禁止 import 宿主内部模块（@/lib/... 在产物构建中不可解析）
  F3 单位语义：/api/paper/stats 的 win_rate / max_drawdown 已是百分数，
     不得再过 ×100 的 fmtPct；而 /api/factors/trial 的 ic_win_rate 是 0-1 小数，必须过 ×100。
     这条锁的是 R49 实测踩到的真实 bug（显示成 5556.0% / 260.00%）。
  F4 后端分发：/api/ext-pages/<id>/bundle.js 的 sha256 必须等于上传文件
  F5 已启用且清单回填（enabled=true / label / path）
  F6 页面声明的导航与路由必须一致（navigation.routeId 能在 routes 里找到）
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
BUNDLE = HERE / "ext_pages" / "hb_research.js"
BASE = "http://127.0.0.1:3018"
PACK_ID = "hb_research"


def _src() -> str:
    if not BUNDLE.is_file():
        pytest.skip("页面包源不存在")
    return BUNDLE.read_text(encoding="utf-8")


def _api(path: str) -> dict | list | None:
    try:
        with urllib.request.urlopen(f"{BASE}{path}", timeout=15) as r:
            return json.loads(r.read().decode())
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
        return None


# ── F1 产物契约 ──────────────────────────────────────────────────
def test_F1_manifest_contract():
    src = _src()
    m = re.search(r"id:\s*'([^']+)'", src)
    assert m, "缺 id"
    pid = m.group(1)
    assert re.fullmatch(r"[a-z0-9]+(?:[._-][a-z0-9]+)*", pid), f"id 不合法: {pid}"
    assert "." in pid, f"id 必须带命名空间: {pid}"

    assert re.search(r"apiVersion:\s*1\b", src), "apiVersion 必须为 1"

    pm = re.search(r"path:\s*'([^']+)'", src)
    assert pm, "缺 routes[].path"
    path = pm.group(1)
    assert path.startswith("/") and path != "/", f"path 必须非根绝对路径: {path}"
    assert ":" not in path and "*" not in path, f"path 必须静态: {path}"

    assert "mount:" in src, "缺 mount"
    assert "export default extension" in src, "缺 export default"


# ── F2 不得 import 宿主内部模块 ─────────────────────────────────
def test_F2_no_host_internal_import():
    src = _src()
    bad = re.findall(r"from\s+'(@/[^']+)'", src)
    assert not bad, f"产物不得 import 宿主内部模块: {bad}"


# ── F3 单位语义（本轮真实 bug）──────────────────────────────────
def test_F3_paper_stats_units_are_percent():
    """paper/stats 返回百分数；源码必须用「已百分数」格式化器而非 ×100。"""
    src = _src()
    # 必须存在专门处理「已是百分数」的格式化器
    assert "fmtPctAlready" in src, "缺 fmtPctAlready：paper/stats 的 win_rate 已是百分数"
    assert "fmtDrawdown" in src, "缺 fmtDrawdown：max_drawdown 是正数幅值"
    # 胜率/回撤的渲染行不得再走 fmtPct（×100）
    for field in ("st.win_rate", "st.max_drawdown"):
        for ln in src.splitlines():
            if field in ln and "kvBox" in ln:
                assert "fmtPct(" not in ln, f"{field} 不得过 fmtPct（会二次×100）: {ln.strip()}"


def test_F3_factor_trial_units_are_decimal():
    """factor/trial 的 ic_win_rate / null_ratio 是 0-1 小数，必须走 fmtPct（×100）。"""
    src = _src()
    hits = [ln for ln in src.splitlines() if "r.ic_win_rate" in ln and "kvBox" in ln]
    assert hits, "找不到 ic_win_rate 渲染行"
    assert any("fmtPct(" in ln for ln in hits), "ic_win_rate 是小数，必须过 fmtPct"


def test_F3_live_api_units_match_source():
    """实测接口单位，若与源码假设不符立即失败（防上游改口径）。"""
    st = _api("/api/paper/stats?account=acc_r47loop")
    if st is None:
        pytest.skip("TSP 不可达或账户不存在")
    wr = st.get("win_rate")
    mdd = st.get("max_drawdown")
    if wr is not None:
        assert 0 <= wr <= 100, f"win_rate 应为 0-100 百分数，实测 {wr}"
    if mdd is not None:
        assert 0 <= mdd <= 100, f"max_drawdown 应为 0-100 正数幅值，实测 {mdd}"


# ── F4 后端分发逐位一致 ─────────────────────────────────────────
def test_F4_served_bundle_sha_matches():
    if not BUNDLE.is_file():
        pytest.skip("页面包源不存在")
    try:
        with urllib.request.urlopen(f"{BASE}/api/ext-pages/{PACK_ID}/bundle.js", timeout=20) as r:
            served = r.read()
    except (urllib.error.URLError, TimeoutError):
        pytest.skip("TSP 不可达")
    local = hashlib.sha256(BUNDLE.read_bytes()).hexdigest()
    remote = hashlib.sha256(served).hexdigest()
    assert local == remote, f"分发产物与源不一致 local={local[:12]} remote={remote[:12]}"


# ── F5 已启用 + 清单回填 ────────────────────────────────────────
def test_F5_pack_enabled_and_manifest_filled():
    packs = _api("/api/ext-pages")
    if packs is None:
        pytest.skip("TSP 不可达")
    hit = next((p for p in packs if p.get("id") == PACK_ID), None)
    assert hit is not None, f"{PACK_ID} 未安装"
    assert hit.get("enabled") is True, "页面包未启用"
    assert hit.get("label"), "label 未回填"
    assert hit.get("path"), "path 未回填"
    assert not hit.get("error"), f"宿主试载报错: {hit.get('error')}"


# ── F6 导航与路由一致 ──────────────────────────────────────────
def test_F6_navigation_route_consistent():
    src = _src()
    route_ids = re.findall(r"id:\s*'([^']+)',\s*\n\s*path:", src)
    nav_route_ids = re.findall(r"routeId:\s*'([^']+)'", src)
    assert nav_route_ids, "缺 navigation[].routeId"
    for rid in nav_route_ids:
        assert rid in route_ids, f"navigation 指向不存在的 route: {rid}"


# ── F7 JS 语法必须可解析（ESM）─────────────────────────────────
def _find_node() -> str | None:
    """定位 node：PATH 优先，其次已知安装位置。

    踩过的坑：原先直接 `subprocess.run(["node", ...])`，在开发 shell 能跑（node 在
    ~/.hermes/node/bin），换到 cron 的最小 PATH 立刻 FileNotFoundError，把「环境缺工具」
    误报成「契约失败」。这里显式回落，并让缺失可见（skip 带原因，不静默通过）。
    """
    import shutil

    hit = shutil.which("node")
    if hit:
        return hit
    for cand in (Path.home() / ".hermes/node/bin/node", Path("/usr/local/bin/node"), Path("/usr/bin/node")):
        if cand.is_file():
            return str(cand)
    return None


def test_F7_bundle_parses_as_esm():
    if not BUNDLE.is_file():
        pytest.skip("页面包源不存在")
    node = _find_node()
    if node is None:
        pytest.skip("环境无 node，ESM 语法检查未执行（不得当作通过）")
    tmp = HERE / "out" / "_hb_check.mjs"
    tmp.parent.mkdir(parents=True, exist_ok=True)
    tmp.write_bytes(BUNDLE.read_bytes())
    p = subprocess.run([node, "--check", str(tmp)], capture_output=True, text=True, timeout=60)
    assert p.returncode == 0, f"ESM 语法错误: {p.stderr[:400]}"


# ── F8 两个 id 必须区分（本项踩过的真实 bug）───────────────────
def test_F8_store_id_vs_extension_id():
    """扩展 id 带命名空间（前端 ID_RE 要求），存储 id 只允许字母数字下划线（后端
    _VALID_ID 要求）。用扩展 id 拼 URL 会得到 HTTP 400；首版验收判据因此把
    「无法验证」当成了通过。"""
    src = _src()
    m = re.search(r"id:\s*'([^']+)'", src)
    assert m, "缺 default.id"
    ext_id = m.group(1)
    store_id = BUNDLE.stem

    assert re.fullmatch(r"[a-z0-9]+(?:[._-][a-z0-9]+)*", ext_id), f"扩展 id 不合法: {ext_id}"
    assert "." in ext_id, "扩展 id 必须带命名空间"
    assert re.fullmatch(r"[a-zA-Z0-9_]{1,64}", store_id), f"存储 id 不合法: {store_id}"
    assert ext_id.replace(".", "_") == store_id, (
        f"扩展 id {ext_id} 与存储 id {store_id} 必须一一对应（点→下划线）")


def test_F8_store_id_url_works_extension_id_url_400():
    """反例锁死：用扩展 id 拼 URL 必须被后端拒（400），用存储 id 必须成功。"""
    m = re.search(r"id:\s*'([^']+)'", _src())
    if not m:
        pytest.skip("缺 default.id")
    ext_id, store_id = m.group(1), BUNDLE.stem
    if ext_id == store_id:
        pytest.skip("本包两种 id 相同，无区分可测")

    def _status(pack: str) -> int:
        try:
            with urllib.request.urlopen(
                    f"{BASE}/api/ext-pages/{pack}/bundle.js", timeout=15) as r:
                return r.status
        except urllib.error.HTTPError as e:
            return e.code
        except (urllib.error.URLError, TimeoutError):
            pytest.skip("TSP 不可达")

    assert _status(ext_id) == 400, f"用扩展 id {ext_id} 拼 URL 应被拒 400（反例）"
    assert _status(store_id) == 200, f"用存储 id {store_id} 拼 URL 应 200"


# ── F9 验收判据不得把「无法验证」当「通过」────────────────────
def test_F9_acceptance_check_fails_on_unverifiable():
    """锁定：r32 判据 ㉗ 在服务不可达时必须判 FAIL，而不是放过。"""
    chk = HERE / "scripts" / "r32_acceptance_check.py"
    if not chk.is_file():
        pytest.skip("缺验收判据脚本")
    src = chk.read_text(encoding="utf-8")
    i = src.find("def c27_r49_frontend")
    assert i >= 0, "缺 ㉗ 判据函数"
    body = src[i:src.find("\ndef c28", i)]
    # 不得出现「None 也当通过」的写法
    assert "served_ok is not False" not in body, "禁止把未验证（None）当通过"
    # 异常分支必须置 False
    assert "served_ok = enabled_ok = False" in body, "异常时必须显式置 False"
    # 必须用存储 id 拼 URL
    assert "/api/ext-pages/{store_id}/bundle.js" in body, "URL 必须用存储 id"



# ── F10 判据必须「真测量」：反例必须让它降档 ────────────────────
def test_F10_c27_gaps_are_measured_not_hardcoded():
    """锁定：㉗ 的数据缺口必须由实测产生，不得硬编码。

    事故背景：旧版把三条缺口（分组收益未展示 / 回测指标取不到数据 / 策略候选空缓存）
    硬编码 append 进 data_gaps，导致**无论是否修好都恒判 PARTIAL** ——
    那不是判据，是写死的结论。判据恒 PASS 与恒 PARTIAL 同样是失效。
    """
    chk = HERE / "scripts" / "r32_acceptance_check.py"
    src = chk.read_text(encoding="utf-8")
    i = src.find("def c27_r49_frontend")
    body = src[i:src.find("\ndef c28", i)]
    # 旧硬编码串必须消失
    for stale in ("回测指标取不到数据（宿主 api 未暴露 backtest runs 端点）",
                  "策略候选页签当前为空缓存"):
        assert stale not in body, f"仍存在硬编码缺口断言：{stale}"
    # 必须存在实测调用
    assert "_ext_rows_total(" in body, "㉗ 必须实测扩展表行数"
    assert "_paper_count(" in body, "㉗ 必须实测模拟账户子资源"
    assert "_nonnull(" in body, "㉗ 必须检查字段是否非空（不能只看行数）"


def test_F11_c27_downgrades_when_table_is_empty(monkeypatch):
    """反例：把扩展表读成空 → ㉗ 必须降为 PARTIAL。

    没有这条，「实测」可能只是换了个写法的恒 PASS。
    """
    scripts = HERE / "scripts"
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    try:
        import r32_acceptance_check as g
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"判据模块不可导入：{type(exc).__name__}: {exc}")
    if not (HERE / "ext_pages" / "hb_research.js").is_file():
        pytest.skip("缺 bundle")

    real = g._ext_rows_total

    def fake(tid, cols=None):
        # 只让 hb_candidates 变空，其余保持真实 —— 精确验证单点探测有效
        if tid == "hb_candidates":
            return 0, []
        return real(tid, cols)

    monkeypatch.setattr(g, "_ext_rows_total", fake)
    g.results.clear()
    try:
        g.c27_r49_frontend()
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"服务不可达，无法验证反例：{type(exc).__name__}: {exc}")
    rows = [r for r in g.results if "㉗" in r[0]]
    assert rows, "㉗ 未产生结果"
    grade, detail = rows[0][1], rows[0][2]
    assert grade != "PASS", "表为空却仍判 PASS —— 判据没有真的在测量"
    assert "hb_candidates" in detail, f"缺口明细应点名 hb_candidates，实得：{detail}"
