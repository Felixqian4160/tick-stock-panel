"""TSP 信号库：定义解析、版本指纹、条件求值。

信号条件形态（实测 127 个信号 / 150 条条件）：
    {"left": "close", "op": "<", "right": "field:boll_lower", "leftDays": 0, "rightDays": 0}
左右两侧可以是数值常量、普通字段名、或 `field:<名>` 前缀；days 用于取历史行偏移。

求值是**因果安全**的：只用截止 as_of 当日及更早的行（rows 已按日期升序，末行即当日）。
任何一侧取不到值（字段缺失/为空/类型不对）一律返回 None，由调用方记为 skipped，
绝不把缺失当 0 或 False。
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any

OPS = {
    ">": lambda a, b: a > b,
    "<": lambda a, b: a < b,
    ">=": lambda a, b: a >= b,
    "<=": lambda a, b: a <= b,
    "==": lambda a, b: a == b,
    "!=": lambda a, b: a != b,
}


# ── 方向判定 ────────────────────────────────────────────
# TSP 信号库 kind 只有 entry/exit/both 三种；both 的一类里既有「突破MA20」(买)
# 也有「跌破MA20」(卖)。二者 id 命名是系统化的，因此用可审计的词表推断方向，
# 匹配不上的一律视为**方向不明**（不生成指令，记入 skipped）。
#
# 词表带版本号：词表一改，历史上「哪些信号曾被判为未分类」可回溯。
WORDLIST_VERSION = "2026-12-16.1"

BULL_MARKS = ("breakout", "golden", "recovery", "_high", "limit_up")
BEAR_MARKS = ("breakdown", "dead", "_low", "limit_down", "broken", "regime_exit")
# 已知的无方向信号：恒定占位 / 纯量能，不参与买卖，但也不属于「新信号」
KNOWN_UNDIRECTED = {"cash_slot_t1", "volume_surge"}

# 分类状态
ST_KIND_ENTRY = "kind=entry"
ST_KIND_EXIT = "kind=exit"
ST_BULL_MARK = "bull_mark"
ST_BEAR_MARK = "bear_mark"
ST_KNOWN_UNDIRECTED = "known_undirected"
ST_UNCLASSIFIED = "unclassified"


def classify(sig: SignalDef) -> tuple[str | None, str]:
    """返回 (side, status)。side ∈ {'buy','sell',None}；status 见上方 ST_* 常量。"""
    if sig.kind == "entry":
        return "buy", ST_KIND_ENTRY
    if sig.kind == "exit":
        return "sell", ST_KIND_EXIT
    key = (sig.column or sig.id).removeprefix("signal_")
    if key in KNOWN_UNDIRECTED or sig.id in KNOWN_UNDIRECTED:
        return None, ST_KNOWN_UNDIRECTED
    if any(m in key for m in BEAR_MARKS):
        return "sell", ST_BEAR_MARK
    if any(m in key for m in BULL_MARKS):
        return "buy", ST_BULL_MARK
    return None, ST_UNCLASSIFIED


def resolve_side(sig: SignalDef) -> str | None:
    """返回 'buy' / 'sell' / None（None = 方向不明，不参与指令生成）。"""
    return classify(sig)[0]


@dataclass(frozen=True)
class SignalDef:
    id: str
    name: str
    kind: str                     # entry / exit / both
    timeframe: str
    column: str | None
    conditions: tuple[dict, ...] = field(default_factory=tuple)
    enabled: bool = True

    def required_fields(self) -> set[str]:
        out: set[str] = set()
        for c in self.conditions:
            for side in ("left", "right"):
                v = c.get(side)
                if isinstance(v, str) and not _is_number(v):
                    out.add(v[len("field:"):] if v.startswith("field:") else v)
        return out

    def canonical(self) -> str:
        """稳定序列化，用于版本指纹。"""
        return json.dumps(
            {
                "id": self.id, "name": self.name, "kind": self.kind,
                "timeframe": self.timeframe, "column": self.column,
                "conditions": list(self.conditions),
            },
            ensure_ascii=False, sort_keys=True, separators=(",", ":"),
        )

    def version(self, tsp_version: str) -> str:
        """`tsp-<项目版本>/<信号id>@<定义内容指纹8位>`，定义一变版本即变。"""
        digest = hashlib.sha256(self.canonical().encode("utf-8")).hexdigest()[:8]
        return f"tsp-{tsp_version}/{self.id}@{digest}"


def parse_signals(raw: list[dict]) -> list[SignalDef]:
    out = []
    for item in raw:
        sid = str(item.get("id") or "").strip()
        if not sid:
            continue
        out.append(
            SignalDef(
                id=sid,
                name=str(item.get("name") or sid),
                kind=str(item.get("kind") or "both"),
                timeframe=str(item.get("timeframe") or "daily"),
                column=item.get("column"),
                conditions=tuple(item.get("conditions") or ()),
                enabled=bool(item.get("enabled", True)),
            )
        )
    return out


def _is_number(v: Any) -> bool:
    if isinstance(v, (int, float)):
        return True
    if isinstance(v, str):
        try:
            float(v)
        except ValueError:
            return False
        return True
    return False


def _side_value(v: Any, rows: list[dict], idx: int) -> float | None:
    """解析条件的一侧；取不到返回 None（不臆造 0）。"""
    if isinstance(v, (int, float)):
        return float(v)
    if not isinstance(v, str):
        return None
    if _is_number(v):
        return float(v)
    name = v[len("field:"):] if v.startswith("field:") else v
    if idx < 0 or idx >= len(rows):
        return None
    raw = rows[idx].get(name)
    if raw is None or isinstance(raw, bool):
        return None
    try:
        val = float(raw)
    except (TypeError, ValueError):
        return None
    if val != val:  # NaN
        return None
    return val


def evaluate(sig: SignalDef, rows: list[dict]) -> bool | None:
    """对截止当日的行求值：全部条件成立 → True；任一不成立 → False；取不到值 → None。"""
    if not sig.conditions or not rows:
        return None
    last = len(rows) - 1
    for c in sig.conditions:
        op = str(c.get("op") or "")
        fn = OPS.get(op)
        if fn is None:
            return None
        li = last - int(c.get("leftDays") or 0)
        ri = last - int(c.get("rightDays") or 0)
        left = _side_value(c.get("left"), rows, li)
        right = _side_value(c.get("right"), rows, ri)
        if left is None or right is None:
            return None
        try:
            if not fn(left, right):
                return False
        except TypeError:
            return None
    return True


# 供 evaluate 内部复用（保持单点实现）
_side_value = _side_value
