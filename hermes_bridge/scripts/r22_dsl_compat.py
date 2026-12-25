#!/usr/bin/env python
"""R22-22：补 scale / ts_argmax（最小集，已验证 737 因子 / 538 列）。

为什么只补这两个（两次失败的经验）：
  把 product/sma/regbeta/regrsq/ts_argmin 也塞进 OPERATORS（R22-21、R22-22 试过），
  注册数从 737 掉到 733~734、列数从 538 掉到 535。这些算子能过 E002 校验，但
  `_ALL_TS_OPERATORS` 是 dsl.py:94 在 import 时算好的 frozenset，后加的 TS 算子
  进不去 → 编译期返回 None，反而把依赖它们的因子一起打没了。只补真正缺的两个。

为什么在 `_compile_call` 层拦截：
  `HAS_SHARED_RESEARCH` 时 `_compile_node` 会调
  `_compile_shared_node(node, compile_call=_compile_call)`，按模块全局名查找，
  所以改 `dsl._compile_call` 会被递归调用看到；改 `_compile_node` 会打断递归
  （R22-21 实测：注册数 737→734、列数 538→535）。

scale 原始实现（patches/0002-dsl-operators.patch）：
    total = inner.abs().sum().over("date")
    a = constants.get("a", 1.0)
    return pl.when(total > 0).then(inner * (a / total)).otherwise(None), False, False

`when(total > 0)` 守卫是关键：某日截面全 null 时 sum=0，无守卫除零得 inf
（R22-20 漏守卫 → uf_alpha101_028 有 184499 行 inf，golden 只有 10562 行）。
"""
from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "backend"))

import polars as pl  # noqa: E402


def install_full() -> dict:
    """补 scale / ts_argmax（进程内 monkeypatch，TSP 源码零改动）。"""
    from app.factors import dsl

    for name, sig in (("scale", (1, ())), ("ts_argmax", (1, ("n",)))):
        dsl.OPERATORS[name] = sig
        dsl._ALL_OPERATORS[name] = sig

    # 关键：必须进 CROSS_OPERATORS / _ALL_TS_OPERATORS，否则 compile_formula 的
    # 「含窗口操作数先物化成临时列」分级不会触发（dsl.py:530 的注释写明
    # Polars 嵌套窗口会静默全 null）。R22-23 实测：只进 OPERATORS 时
    # scale(ts_corr(...)) 整列 null=185,853、finite=0。
    dsl.CROSS_OPERATORS = frozenset(set(dsl.CROSS_OPERATORS) | {"scale"})
    dsl.TS_OPERATORS = frozenset(set(dsl.TS_OPERATORS) | {"ts_argmax"})
    dsl._ALL_TS_OPERATORS = frozenset(set(dsl._ALL_TS_OPERATORS) | {"ts_argmax"})

    orig = dsl._compile_call

    def patched(node):
        name = node["value"]
        consts = node.get("_constants") or {}

        if name == "scale":
            inner, inner_window, _ = dsl._compile_node(node["children"][0])
            if inner is None:
                return None, False, False
            if inner_window:
                inner = inner.over("symbol")
            total = inner.abs().sum().over("date")
            a = float(consts.get("a", 1.0))
            return (pl.when(total > 0).then(inner * (a / total)).otherwise(None),
                    False, False)

        if name == "ts_argmax":
            inner, _, _ = dsl._compile_node(node["children"][0])
            if inner is None:
                return None, False, False
            n = int(consts.get("n", 0))

            def _pos(s):
                v = s.arg_max()
                return None if v is None else float(v)

            return inner.rolling_map(_pos, window_size=n, min_samples=n), True, False

        return orig(node)

    dsl._compile_call = patched
    return {"operators_added": ["scale", "ts_argmax"], "intercept": "dsl._compile_call"}
