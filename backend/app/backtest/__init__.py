"""回测模块 — 因子回测 + 策略回测 + 信号回测。

架构: BacktestEngine (共享) → FactorBacktestService / StrategyBacktestService
"""


# 升级兼容层: 上游把打分实现移进 tivelo_backtest 包后, 本地补丁 0006/0007 以 monkeypatch 形式生效
from app.backtest.scoring_compat import install as _install_scoring_compat  # noqa: E402

_install_scoring_compat()
