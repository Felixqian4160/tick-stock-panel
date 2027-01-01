"""R22 回归测试 (I14): 回测结果必须绑定数据快照指纹。

复现步骤（这条 bug 的实测证据）：
  同一配置 `custom_dyn_ic_composite` / M=100 / OOS 2025-01-02~2026-11-13 / 本金 1 亿，
  在盘前维表同步（`data/instruments` mtime 09:12）前后各跑一次：
    前: CAGR +18.58%  MDD -19.95%  n_trades 2299
    后: CAGR  +3.99%  MDD -31.02%  n_trades 2300
  → CAGR 差 14.59pp 而笔数只差 1：差异来自数据快照，不是引擎随机。
  引擎本身确定：固定快照下连跑 3 次逐位相同（final_equity 均 107,254,721.14）。

因此本测试锁三件事：
  1. 回测驱动脚本必须带 `force=1`（绕开结果缓存，保证是真实重算）；
  2. 回测驱动脚本必须把 `data_fingerprint()` 写进输出；
  3. `data_fingerprint()` 本身必须是确定的（连调两次结果相同）。
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

BRIDGE = Path(__file__).resolve().parents[1]
SCRIPTS = BRIDGE / "scripts"

# 产出"可用于横向比较的数字"的脚本 —— 必须带 snapshot 指纹 + force
DRIVERS = ("r22_engine_pareto.py", "r22_determinism.py", "r22_is_oos_pick_m.py")


def _load(script: str):
    path = SCRIPTS / script
    spec = importlib.util.spec_from_file_location(f"r22_{path.stem}", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.mark.parametrize("script", DRIVERS)
def test_backtest_driver_uses_force_and_records_fingerprint(script: str) -> None:
    """I14: 驱动脚本必须 force=1 且记录数据快照指纹。"""
    src = (SCRIPTS / script).read_text(encoding="utf-8")
    assert "force=1" in src, f"{script} 未传 force=1 —— 会命中结果缓存，得到旧数字"
    assert "data_fingerprint" in src or "fingerprint" in src, (
        f"{script} 未记录数据快照指纹 —— 不同快照的数字会被混进同一张表"
    )


def test_data_fingerprint_is_deterministic() -> None:
    """I14: 指纹函数必须是确定的（同快照连调两次逐字段相同）。"""
    mod = _load("r22_engine_pareto.py")
    a = mod.data_fingerprint()
    b = mod.data_fingerprint()
    assert a == b
    # 至少要覆盖 instruments（实测就是它 09:12 同步把 CAGR 打掉 14.59pp）
    assert "data/instruments" in a
    assert a["data/instruments"] is not None
    assert a["data/instruments"]["bytes"] > 0


def test_determinism_protocol_states_fixed_snapshot() -> None:
    """I14: 确定性检验脚本必须写明「固定快照下才要求逐位相同」这一前提。"""
    src = (SCRIPTS / "r22_determinism.py").read_text(encoding="utf-8")
    assert "force=1" in src
    assert "data_revisions" in src, "确定性检验必须同时记录数据版本，否则无法区分引擎随机与数据漂移"
