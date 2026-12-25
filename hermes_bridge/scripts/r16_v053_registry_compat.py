"""R16B — v0.5.3 升级后的注册表兼容补丁（仅进程内 monkeypatch，不改 TSP 源码）。

背景：TSP 升级到 v0.5.3 后，`backend/app/factors/py_expr.py` 把 T2 时间方向校验
委托给 pip 包 `tivelo_backtest.research.py_expr.temporal_error`（0.1.0a8），而
升级前的本地 py_expr 曾补过 `_WINDOW_METHODS`（rolling_corr/cov/rank/kurtosis）、
`_ROW_METHODS`（arctan/dt 访问器），以及 `dsl.OPERATORS` 里的 ts_sma/ts_ema。
升级后这些扩展丢失 → 20 个 custom 因子注册失败（E215 / E002）→ 重建面板少 20 列。

本模块在**本进程**里把这三处补回来（等价于升级前的注册能力），用于重建
2010-2018 面板以产出 538 列 schema。TSP 服务端代码不动。
"""
from __future__ import annotations

import ast

_PL_TYPE_NAMES = {
    "Float32", "Float64", "Int8", "Int16", "Int32", "Int64", "UInt8",
    "UInt16", "UInt32", "UInt64", "Boolean", "String", "Utf8", "Date", "Datetime",
}


def _temporal_error_dt(tree: ast.Module) -> str | None:
    """tivelo_backtest.research.py_expr.temporal_error 的拷贝 + 允许 `.dt` 访问器。"""
    from tivelo_backtest.research import py_expr as pe

    parents = {child: parent for parent in ast.walk(tree) for child in ast.iter_child_nodes(parent)}
    explicit = any(
        isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
        and node.func.attr == "over"
        for node in parents
    )
    for statement, constants in pe._statements_with_constants(tree):
        for node in ast.walk(statement):
            if isinstance(node, ast.Subscript):
                return "T2 不支持按位置索引序列，请用非负滞后"
            if isinstance(node, ast.Attribute):
                parent = parents.get(node)
                if not (isinstance(parent, ast.Call) and parent.func is node):
                    if isinstance(node.value, ast.Name) and node.value.id == "pl" and node.attr in _PL_TYPE_NAMES:
                        continue
                    if node.attr == "dt":
                        continue  # 日期访问器: date.dt.month() 等 (升级前允许)
                    return "T2 方法须直接调用，以便验证时间方向"
            if not isinstance(node, ast.Call):
                continue
            if not isinstance(node.func, ast.Attribute):
                return "T2 仅支持可验证时间方向的直接方法调用"
            name = node.func.attr
            options = {kw.arg: kw.value for kw in node.keywords}
            if None in options:
                return "T2 不支持展开未知参数"
            if explicit and pe._history_call(node):
                enclosing = parents.get(node)
                while enclosing is not None:
                    if (isinstance(enclosing, ast.Call) and isinstance(enclosing.func, ast.Attribute)
                            and enclosing.func.attr == "over"):
                        break
                    enclosing = parents.get(enclosing)
                if enclosing is None:
                    return "混用分组表达式时，每段历史窗口须显式声明 over 分组"
            if name in pe._ROW_METHODS:
                continue
            if name in {"shift", "diff", "pct_change"}:
                lag = pe._literal(options.get("n", node.args[0] if node.args else ast.Constant(1)), constants)
                if type(lag) is int and lag >= 0:
                    continue
            elif name in pe._WINDOW_METHODS:
                if pe._literal(options.get("center", ast.Constant(False)), constants) is False:
                    continue
            elif name in pe._CUMULATIVE:
                if pe._literal(options.get("reverse", ast.Constant(False)), constants) is False:
                    continue
            elif name == "fill_null":
                strategy = options.get("strategy", node.args[1] if len(node.args) > 1 else ast.Constant(None))
                if pe._literal(strategy, constants) in (None, "forward", "zero", "one", "min_bound", "max_bound"):
                    continue
            elif name == "over":
                order = pe._literal(options.get("order_by", ast.Constant(None)), constants)
                descending = pe._literal(options.get("descending", ast.Constant(False)), constants)
                if (not (options.keys() - {"partition_by", "order_by", "descending"})
                        and order in (None, "date") and descending is False
                        and pe._partition_keys(node) & {"symbol", "date"}):
                    continue
            elif name in pe._REDUCTIONS:
                parent = parents.get(node)
                outer = parents.get(parent)
                if (isinstance(parent, ast.Attribute) and parent.attr == "over"
                        and isinstance(outer, ast.Call) and "date" in pe._partition_keys(outer)):
                    continue
            return f"T2 无法保证 {name} 仅使用当前或历史数据"
    return None


_EXTRA_WINDOW = {"rolling_corr", "rolling_cov", "rolling_rank", "rolling_kurtosis"}
_EXTRA_ROW = {"arctan", "month", "year", "day", "weekday", "hour", "date"}
_EXTRA_DSL_OPERATORS = {"ts_sma": (1, ("n", "m")), "ts_ema": (1, ("n",))}


def install() -> dict:
    """把 v0.5.3 之前本地 py_expr/dsl 的扩展补回当前进程。返回补了什么。"""
    from tivelo_backtest.research import py_expr as pe

    pe._WINDOW_METHODS = frozenset(set(pe._WINDOW_METHODS) | _EXTRA_WINDOW)
    pe._ROW_METHODS = frozenset(set(pe._ROW_METHODS) | _EXTRA_ROW)
    pe.temporal_error = _temporal_error_dt

    import app.factors.py_expr as bpe

    bpe.temporal_error = _temporal_error_dt

    from app.factors import dsl

    dsl.OPERATORS.update(_EXTRA_DSL_OPERATORS)
    return {
        "window_methods_added": sorted(_EXTRA_WINDOW),
        "row_methods_added": sorted(_EXTRA_ROW),
        "dsl_operators_added": sorted(_EXTRA_DSL_OPERATORS),
        "temporal_error": "patched (allows .dt accessor)",
    }
