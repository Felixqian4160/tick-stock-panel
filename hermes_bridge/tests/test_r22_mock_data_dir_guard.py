"""回归测试：非真实路径的 store.data_dir 必须显式报错，不得静默写到 CWD。

复现步骤（真实事故）：
  1. 某测试把 `repo.store` 配成 `MagicMock()`，但没有设置 `data_dir`；
  2. 分钟读取路径调用 `_minute_dir_for(asset_type)`；
  3. `Path(MagicMock())` **不抛异常** —— `MagicMock.__fspath__()` 返回
     `'MagicMock/<mock name>/<id>'` 这种**相对路径**；
  4. 于是分钟分区被静默写进仓库根目录下的 `MagicMock/`：
     实测 225 个目录 / 77 个 parquet / 1.2 MB，且被 .gitignore 吞掉，
     不会出现在 git status 里，长期无人发现。

修复：`_minute_dir_for` 显式校验 `store.data_dir` 必须是 str/Path，
把静默污染转成显式 TypeError。

本测试锁住：非路径对象必须抛 TypeError，且真实路径仍正常返回。
"""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

pl = pytest.importorskip("polars")


def _mixer(store):
    from app.repository.minute_mixin import MinuteQueryMixin

    obj = object.__new__(MinuteQueryMixin)
    obj.store = store
    return obj


def test_mock_data_dir_raises_instead_of_writing_to_cwd():
    """MagicMock 的 __fspath__ 会给出相对路径 —— 必须显式拒绝。"""
    store = MagicMock(name="app.state.repo.store")
    mixer = _mixer(store)
    with pytest.raises(TypeError) as exc:
        mixer._minute_dir_for("stock")
    assert "store.data_dir" in str(exc.value)


def test_none_data_dir_raises():
    mixer = _mixer(SimpleNamespace(data_dir=None))
    with pytest.raises(TypeError):
        mixer._minute_dir_for("etf")


def test_real_path_still_works(tmp_path):
    mixer = _mixer(SimpleNamespace(data_dir=tmp_path))
    assert mixer._minute_dir_for("stock") == Path(tmp_path) / "kline_minute"
    assert mixer._minute_dir_for("etf") == Path(tmp_path) / "kline_etf_minute"


def test_str_data_dir_is_coerced(tmp_path):
    """存量配置里 data_dir 可能是字符串 —— 必须继续工作。"""
    mixer = _mixer(SimpleNamespace(data_dir=str(tmp_path)))
    assert mixer._minute_dir_for("stock") == Path(tmp_path) / "kline_minute"


def test_mock_fspath_returns_relative_path_documented_behaviour():
    """记录触发条件本身：这是 Python mock 的行为，不是我们的 bug。

    若未来 Python 改变该行为（改为抛 TypeError），本测试会失败 ——
    那时上游防护可以简化，但不应在未确认前删除。
    """
    m = MagicMock(name="app.state.repo.store.data_dir")
    fspath = m.__fspath__()
    assert fspath.startswith("MagicMock/"), fspath
    assert not Path(fspath).is_absolute(), "若变成绝对路径, 污染范围会扩大, 需重审"
