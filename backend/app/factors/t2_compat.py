"""T2 表达式时间方向守卫的升级兼容层（恢复 v0.4.4 本地补丁）。

背景
----
v0.4.4 时本地补丁给 `packages/tivelo-backtest` 的 `py_expr.py` 加过两批名字 + 一条例外：

- `_WINDOW_METHODS` += `rolling_corr`, `rolling_cov`, `rolling_kurtosis`, `rolling_rank`
  （都是**后向**滚动窗口，与同集合里的 rolling_mean 等一样只看当前与过去）
- `_ROW_METHODS` += `month/year/day/weekday/quarter/...` 与 `arctan/arcsin/...` 等标量数学
- 允许 `.dt/.str/.list/.struct/.arr` 命名空间访问器（它本身不是取数，真正的方法调用在
  下一层仍逐个校验时间方向）

v0.5.3 起该模块搬进 pip 包 `tivelo_backtest`（不在 git 仓库里），本地补丁遗失 →
12 个因子被 E215「无法保证仅使用当前或历史数据」拒注册：

    uf_acad_p_season, uf_alpha101_084, uf_alpha_custom_kurt_filter,
    uf_gith_kurt21_returns, uf_gith_pvcorr_21, uf_talib_beta,
    uf_talib_correl, uf_talib_covar, uf_talib_linearreg_angle,
    uf_mid_a052_tsrv, uf_mid_quan_bp_corr, uf_mid_quan_hfpv_corr

后果：生产面板（v0.4.4 之前构建）有这 12 列，用当前代码 rebuild 2025 只有 534 列
（少 12 列）→ 可复现性缺口。

本模块在 `app.factors` 包 import 时把**同一批确定因果的名字**补回模块常量，
并对 `.dt` 类命名空间访问器做一层 AST 掩码后重跑**原守则**（不复制规则、规则唯一来源仍是
pip 包；掩码后其余检查照旧生效）。
刻意不补 `shuffle`（非逐行/非因果算子），也不新增任何新的语义。
"""
from __future__ import annotations

import ast
import copy

from tivelo_backtest.research import py_expr as _py

__all__ = ["install", "WINDOW_EXTRA", "ROW_EXTRA", "NAMESPACE_ATTRS"]

# 全部是后向滚动窗口（window_size 只看当前与过去，无 center 之类的未来参数）
WINDOW_EXTRA = frozenset({
    "rolling_corr", "rolling_cov", "rolling_kurtosis", "rolling_rank",
})

# 全部是逐行（row-wise）标量：日期访问器 + 三角函数/对数等
ROW_EXTRA = frozenset("""
    month year day weekday quarter ordinal_day week iso_year day_of_year
    arctan arcsin arccos arctan2 sin cos tan sinh cosh tanh
    log1p exp2 deg_to_rad rad_to_deg
""".split())

# 命名空间访问器：不是求值，只是取下一层方法
NAMESPACE_ATTRS = frozenset({"dt", "str", "list", "struct", "arr"})

_ATTR_MSG = "T2 方法须直接调用，以便验证时间方向"


class _StripNamespace(ast.NodeTransformer):
    """把 `x.dt.month()` 改写成 `x.month()` 的副本，仅用于让原守则继续跑完。"""

    def visit_Attribute(self, node: ast.Attribute):  # noqa: N802 (ast 约定)
        self.generic_visit(node)
        if node.attr in NAMESPACE_ATTRS:
            return node.value
        return node


def _masked(tree: ast.Module) -> ast.Module:
    new = _StripNamespace().visit(copy.deepcopy(tree))
    ast.fix_missing_locations(new)
    return new


def install() -> None:
    """把额外名字并进 tivelo_backtest.research.py_expr 的守卫常量（幂等）。"""
    _py._WINDOW_METHODS = frozenset(_py._WINDOW_METHODS) | WINDOW_EXTRA
    _py._ROW_METHODS = frozenset(_py._ROW_METHODS) | ROW_EXTRA

    if getattr(_py.temporal_error, "_t2_compat", False):
        return
    original = _py.temporal_error

    def temporal_error(tree: ast.Module) -> str | None:  # noqa: D103
        msg = original(tree)
        if msg is None or msg != _ATTR_MSG:
            return msg
        # 只有当链上**只有**端点属性是命名空间访问器时才重跑；
        # 掩码后原守则会把剩下所有调用重新校验一遍（不过就照原样报错）。
        return original(_masked(tree))

    temporal_error._t2_compat = True  # type: ignore[attr-defined]
    _py.temporal_error = temporal_error
