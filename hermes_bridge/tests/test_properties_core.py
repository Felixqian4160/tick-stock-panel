"""R9 原则⑤：把历史 bug 变成属性测试（纯 Python 部分，跑在 `.venv`）。

每条测试对应 `REPORT.md` 的 10 条真实缺陷表 + `ITERATIONS.md`/`DECISIONS.md`/`AUDIT_*` 里的已知坑。
断言形式统一为「对**任意**输入该性质成立」，不是「跑一遍看结果」。

编号与 PLAN_R9 §1.5 一致（#n）。跑法：
    .venv/bin/python -m pytest tests/test_properties_core.py -q
"""
from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

# 本文件跑在 .venv（hypothesis + numpy 都在那里）；在 backend/.venv 下优雅跳过
hypothesis = pytest.importorskip("hypothesis", reason="需要 hypothesis：用 .venv 运行")
from hypothesis import HealthCheck, given, settings  # noqa: E402
from hypothesis import strategies as st  # noqa: E402

BRIDGE = Path(__file__).resolve().parents[1]
for p in (BRIDGE, BRIDGE / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

FAST = settings(max_examples=120, deadline=None,
                suppress_health_check=[HealthCheck.function_scoped_fixture])

SYMBOLS = st.sampled_from(["000001.SZ", "600519.SH", "300750.SZ", "688981.SH", "830799.BJ"])

# schema 强制 timestamp 带时区（这是契约，不是可选项）
GEN_AT = datetime(2026, 12, 16, 15, 0, tzinfo=timezone(timedelta(hours=8)))


def _sig(sid: str, kind: str = "both", column: str | None = None):
    from bridge.signals import SignalDef

    return SignalDef(id=sid, name=sid, kind=kind, timeframe="1d", column=column)


# ───────────── #2 方向不明的信号绝不能被当成买入 ─────────────

@FAST
@given(st.text(min_size=1, max_size=12, alphabet="abcdefghijklmnop_0123456789"))
def test_02_ambiguous_signal_never_becomes_buy(sid: str):
    """kind='both' 且 id 里不含任何方向词 ⇒ resolve_side 必须是 None，绝不猜。"""
    from bridge.signals import BEAR_MARKS, BULL_MARKS, resolve_side

    if any(m in sid for m in BULL_MARKS) or any(m in sid for m in BEAR_MARKS):
        return                                    # 含方向词的情形由 #1 覆盖
    if sid.removeprefix("signal_") in {"ma20", "macd", "kdj", "rsi"}:
        return
    got = resolve_side(_sig(sid))
    assert got is None, f"{sid!r} 被猜成了 {got}"


@FAST
@given(SYMBOLS)
def test_02b_kind_entry_is_buy_kind_exit_is_sell(sym: str):
    """显式 kind 优先于任何文本推断。"""
    from bridge.signals import resolve_side

    assert resolve_side(_sig("whatever", kind="entry")) == "buy"
    assert resolve_side(_sig("whatever", kind="exit")) == "sell"


# ───────────── #3 同一标的绝不能被卖两次 ─────────────

@FAST
@given(st.lists(st.tuples(SYMBOLS, st.text(min_size=1, max_size=8, alphabet="abc_")),
                min_size=0, max_size=8))
def test_03_same_symbol_sold_at_most_once(rows):
    """无论同一标的命中多少条卖出信号，输出里该标的的 sell 至多一条。"""
    from bridge.planner import build_instructions

    exits = [{"symbol": s, "signal_id": sid, "ts": f"2026-12-16T15:00:0{i % 10}+08:00",
              "price_ref": 10.0} for i, (s, sid) in enumerate(rows)]
    positions = {s: 0.1 for s, _ in rows}
    versions = {sid: "v1" for _, sid in rows}
    instr, _stats, _skip = build_instructions(
        as_of="2026-12-16", entries=[], exits=exits, positions=positions,
        versions=versions, generated_at=GEN_AT)
    sells = [i for i in instr if i.action == "sell"]
    syms = [i.symbol for i in sells]
    assert len(syms) == len(set(syms)), f"重复卖出: {syms}"


# ───────────── #4 大仓位必须清得掉（卖出不受单票 20% 上限约束） ─────────────

@FAST
@given(st.floats(min_value=0.01, max_value=1.0))
def test_04_large_position_fully_cleared(held: float):
    """持仓 100% 也必须一次卖完；MAX_SINGLE_RATIO 只管买入。"""
    from bridge.planner import build_instructions

    instr, _s, _k = build_instructions(
        as_of="2026-12-16",
        entries=[], exits=[{"symbol": "000001.SZ", "signal_id": "s1", "ts": "2026-12-16T15:00:00+08:00"}],
        positions={"000001.SZ": held}, versions={"s1": "v1"},
        generated_at=GEN_AT)
    sells = [i for i in instr if i.action == "sell"]
    assert len(sells) == 1
    assert abs(sells[0].qty_ratio - min(held, 1.0)) < 1e-9, "卖出被单票上限截断了"


# ───────────── #6 持仓文件里的注释键永不被当成标的 ─────────────

@FAST
@given(st.text(min_size=1, max_size=10, alphabet="abc_说明xyz"))
def test_06_underscore_keys_are_comments(key: str):
    """以 `_` 开头的键是注释，不得进入持仓字典。"""
    from bridge.cli import _load_positions

    tmp = BRIDGE / "out" / "_r9_prop_positions.json"
    tmp.parent.mkdir(exist_ok=True)
    tmp.write_text(json.dumps({"000001.SZ": 0.1, f"_{key}": "说明文字"}), encoding="utf-8")
    try:
        got = _load_positions(str(tmp))
        assert "000001.SZ" in got
        assert all(not k.startswith("_") for k in got), f"注释键泄漏: {got}"
    finally:
        tmp.unlink(missing_ok=True)


# ───────────── #7 干净环境下 import 不抛 NameError ─────────────

def test_07_schema_imports_without_nameerror():
    """`timedelta` 未导入这类错误会在空环境暴露；子进程隔离验证。"""
    r = subprocess.run(
        [sys.executable, "-c", "import bridge.schema as s; print(s.now_cst().tzinfo)"],
        capture_output=True, text=True, cwd=str(BRIDGE))
    assert r.returncode == 0, r.stderr[-500:]
    assert "NameError" not in r.stderr


# ───────────── #8 没有 token 时绝不带 Authorization 头 ─────────────

def test_08_no_authorization_header_without_token():
    """TSP 是本地无鉴权服务；请求头里出现 Authorization 说明误加了凭据。"""
    src = (BRIDGE / "bridge" / "tsp_client.py").read_text(encoding="utf-8")
    assert "Authorization" not in src or "刻意不带 Authorization" in src


# ───────────── #9 绝不写 ~/.hermes ─────────────

def test_09_no_writes_into_hermes_home():
    """本工程任何文件都不得出现对 ~/.hermes 的写操作。"""
    import re

    pat = re.compile(r"(open|write_text|write_bytes|mkdir|Path)\([^)]*\.hermes")
    hits = []
    for p in [*BRIDGE.rglob("*.py"), BRIDGE / "bin" / "verify"]:
        if ".venv" in p.parts or "__pycache__" in p.parts:
            continue
        if pat.search(p.read_text(encoding="utf-8", errors="ignore")):
            hits.append(str(p))
    assert not hits, f"发现写 ~/.hermes: {hits}"


# ───────────── #10 碎仓（<100 股 / 非整百）永不出现在指令里 ─────────────

@FAST
@given(st.floats(min_value=0.001, max_value=1e9), st.floats(min_value=0.5, max_value=5000))
def test_10_lot_size_always_multiple_of_100(capital: float, price: float):
    """任何资金/价格下，整手股数必须是 100 的整数倍或 0（买不起）。"""
    from r8_lot_audit import lot_shares

    q = lot_shares(capital, price)
    assert q >= 0 and q % 100 == 0, f"{capital=} {price=} -> {q}"


# ───────────── #11 META["scoring"] 与 SCORING 必须同时存在 ─────────────

# 本工程自己产出的策略文件（外部 TSP 策略库的既存状态不在本轮可改范围，
# 见 ASSUMPTIONS.md::CONFLICT-R9-9）
OUR_STRATEGIES = ("custom_hb_r7_full.py", "custom_hb_r7_nogate.py")


def test_11_scoring_meta_always_present():
    """本工程产出的策略若定义 SCORING，META 里必须同时有 scoring 键，否则 entry_score=0。"""
    d = BRIDGE.parent / "data" / "strategies" / "custom"
    if not d.is_dir():
        pytest.skip("TSP 策略目录不可见")
    files = [d / n for n in OUR_STRATEGIES if (d / n).is_file()]
    if not files:
        pytest.skip("本工程的策略文件不存在（尚未落盘）")
    bad = []
    for f in files:
        s = f.read_text(encoding="utf-8", errors="ignore")
        if "SCORING" not in s:
            continue
        # META 字典里的 "scoring": {...} 与 META["scoring"] 两种写法都合法
        if '"scoring"' not in s and "'scoring'" not in s:
            bad.append(f.name)
    assert not bad, f"META 缺 scoring 键: {bad}"


# ───────────── #13 filter_history 缺列必须抛异常，不得返回原帧 ─────────────

def test_13_filter_history_never_silently_passes():
    """宇宙过滤缺列时若返回原帧，宇宙会静默退化为全市场（跑出假的漂亮结果）。

    范围限定：本工程自己产出的策略（外部 TSP 策略库 300+ 文件普遍是 `return df`，
    属既存外部状态，本轮不改，见 ASSUMPTIONS.md::CONFLICT-R9-9）。
    """
    d = BRIDGE.parent / "data" / "strategies" / "custom"
    if not d.is_dir():
        pytest.skip("TSP 策略目录不可见")
    files = [d / n for n in OUR_STRATEGIES if (d / n).is_file()]
    if not files:
        pytest.skip("本工程的策略文件不存在（尚未落盘）")
    offenders = []
    for f in files:
        s = f.read_text(encoding="utf-8", errors="ignore")
        if "def filter_history" not in s:
            continue
        if "raise" not in s.split("def filter_history", 1)[1]:
            offenders.append(f.name)
    assert not offenders, f"filter_history 无 raise（缺列会静默放行）: {offenders}"


# ───────────── #24 ext 表必须有 config.json ─────────────

# #24（ext 表必须有 config.json）依赖 polars，写在 tests/test_properties_numeric.py
