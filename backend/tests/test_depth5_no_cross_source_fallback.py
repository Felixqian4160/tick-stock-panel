"""depth5 独立路由契约：解析期失败也不得跨源回落到 TickFlow。

对应 CONTRIBUTING §4 / CONTRIBUTING「能力路由矩阵」不变量：
depth5 由 CAPABILITY_REGISTRY 独立路由，生效源解析失败时必须显式失败（返回空 + 告警），
不得静默改用另一个数据源 —— 否则用户以为在看自选源的五档，实际拿到的是 TickFlow 的。

与 test_custom_depth_provider.py 互补：那边覆盖「provider.get_depth_batch 抛错」，
这里覆盖「provider_has_dataset / get_provider 解析阶段抛错」—— 这条路径此前没有任何测试。
"""
from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock

from app.services.depth_service import DepthService


def _service() -> DepthService:
    return DepthService()


def test_resolution_failure_does_not_fall_back_to_tickflow(monkeypatch):
    """provider_has_dataset 解析抛错 → 返回空, 绝不回落到 TickFlow。"""
    monkeypatch.setattr(
        "app.services.preferences.get_depth5_data_provider",
        lambda: "custom_depth",
    )
    monkeypatch.setattr(
        "app.data_providers.custom.provider_has_dataset",
        MagicMock(side_effect=RuntimeError("registry lookup exploded")),
    )
    # 若任何代码路径尝试解析 TickFlow 客户端, 直接爆炸
    tickflow_boom = MagicMock(
        side_effect=AssertionError("must not fall back to TickFlow")
    )
    monkeypatch.setattr("app.tickflow.client.get_client", lambda: tickflow_boom())
    monkeypatch.setattr(
        "app.data_providers.registry.get_provider",
        MagicMock(side_effect=AssertionError("must not fall back to any other source")),
    )

    assert _service()._call_depth_batch(["A", "B"]) == {}


def test_get_provider_failure_does_not_fall_back_to_tickflow(monkeypatch):
    """get_provider 解析抛错 → 返回空, 绝不回落到 TickFlow。"""
    monkeypatch.setattr(
        "app.services.preferences.get_depth5_data_provider",
        lambda: "custom_depth",
    )
    monkeypatch.setattr(
        "app.data_providers.custom.provider_has_dataset",
        lambda name, dataset: True,
    )
    monkeypatch.setattr(
        "app.data_providers.custom.get_provider",
        MagicMock(side_effect=RuntimeError("provider construct failed")),
    )
    monkeypatch.setattr(
        "app.tickflow.client.get_client",
        lambda: (_ for _ in ()).throw(AssertionError("must not fall back to TickFlow")),
    )
    monkeypatch.setattr(
        "app.data_providers.registry.get_provider",
        MagicMock(side_effect=AssertionError("must not fall back to any other source")),
    )

    assert _service()._call_depth_batch(["A"]) == {}


def test_missing_depth5_declaration_fails_closed(monkeypatch):
    """生效源未声明 depth5 → 跳过本轮 (fail closed), 不改用其它源。"""
    monkeypatch.setattr(
        "app.services.preferences.get_depth5_data_provider",
        lambda: "custom_depth",
    )
    monkeypatch.setattr(
        "app.data_providers.custom.provider_has_dataset",
        lambda name, dataset: False,
    )
    monkeypatch.setattr(
        "app.tickflow.client.get_client",
        lambda: (_ for _ in ()).throw(AssertionError("must not fall back to TickFlow")),
    )

    assert _service()._call_depth_batch(["A"]) == {}
