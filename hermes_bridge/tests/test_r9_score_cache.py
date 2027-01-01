"""R9 原则②：打分矩阵缓存的正确性测试（TDD 红 → 绿）。

契约（写死）：
  1. 缓存 key 只由**输入内容指纹**决定（panel 文件的 (路径, 大小, mtime) 三元组 + 参数），
     不含时间戳、不含随机数 ⇒ 同输入必同 key。
  2. 命中缓存时返回的矩阵与原文件**逐位一致**（`np.array_equal(equal_nan=True)`）。
  3. 输入一变（mtime 或大小变）⇒ key 变 ⇒ 必须重算，绝不返回陈旧结果。
  4. 缓存必须显式记录 `mode ∈ {"cache_hit", "rebuilt"}`，调用方据此如实披露，
     不得把「命中缓存」写成「算得更快」。

跑法：../backend/.venv/bin/python -m pytest tests/test_r9_score_cache.py -q
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

np = pytest.importorskip("numpy", reason="需要 numpy：用 backend/.venv 运行")

BRIDGE = Path(__file__).resolve().parents[1]
for p in (BRIDGE, BRIDGE / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))


def _mk_inputs(tmp: Path, n_files: int = 3, payload: str = "a") -> list[Path]:
    d = tmp / "panel_w20"
    d.mkdir(parents=True, exist_ok=True)
    out = []
    for i in range(n_files):
        p = d / f"{2019 + i}.parquet"
        p.write_text(payload * 10, encoding="utf-8")
        out.append(p)
    return out


def test_key_is_deterministic(tmp_path):
    """同输入两次算 key 必须相同（不得含时间戳/随机数）。"""
    from r9_score_cache import cache_key

    files = _mk_inputs(tmp_path)
    k1 = cache_key(files, {"window": 20, "k": 25, "l": 120})
    k2 = cache_key(files, {"window": 20, "k": 25, "l": 120})
    assert k1 == k2
    assert len(k1) == 64, "必须是 sha256 十六进制"


def test_key_changes_when_param_changes(tmp_path):
    """参数变 ⇒ key 必须变，否则会串味。"""
    from r9_score_cache import cache_key

    files = _mk_inputs(tmp_path)
    a = cache_key(files, {"window": 20, "k": 25, "l": 120})
    b = cache_key(files, {"window": 20, "k": 30, "l": 120})
    assert a != b


def test_key_changes_when_input_file_changes(tmp_path):
    """输入文件变（大小或 mtime）⇒ key 必须变。"""
    from r9_score_cache import cache_key

    files = _mk_inputs(tmp_path)
    before = cache_key(files, {"window": 20})

    files[0].write_text("b" * 40, encoding="utf-8")      # 改内容 ⇒ 大小变
    after = cache_key(files, {"window": 20})
    assert before != after, "输入变了 key 却没变 ⇒ 会返回陈旧结果"


def test_key_stable_under_whitespace_of_params(tmp_path):
    """参数键的顺序不影响 key（dict 顺序无关）。"""
    from r9_score_cache import cache_key

    files = _mk_inputs(tmp_path)
    a = cache_key(files, {"window": 20, "k": 25})
    b = cache_key(files, {"k": 25, "window": 20})
    assert a == b


def test_hit_returns_bitwise_identical(tmp_path):
    """命中缓存必须逐位一致，不得有任何浮点漂移。"""
    from r9_score_cache import load_or_build

    files = _mk_inputs(tmp_path)
    cdir = tmp_path / "cache"
    calls = {"n": 0}
    ref = np.array([[1.0, np.nan], [0.5, -0.25]])

    def build() -> np.ndarray:
        calls["n"] += 1
        return ref.copy()

    got1, mode1 = load_or_build(files, {"window": 20}, cdir, build)
    got2, mode2 = load_or_build(files, {"window": 20}, cdir, build)

    assert mode1 == "rebuilt", mode1
    assert mode2 == "cache_hit", mode2
    assert calls["n"] == 1, "命中缓存时不得再调用 build"
    assert np.array_equal(got1, got2, equal_nan=True)
    assert np.array_equal(got2, ref, equal_nan=True)


def test_miss_rebuilds_and_overwrites(tmp_path):
    """输入变了必须重算并覆盖缓存，不得沿用旧值。"""
    from r9_score_cache import load_or_build

    files = _mk_inputs(tmp_path)
    cdir = tmp_path / "cache"
    v1 = np.array([[1.0]])
    v2 = np.array([[2.0]])

    g1, m1 = load_or_build(files, {"window": 20}, cdir, lambda: v1.copy())
    files[0].write_text("z" * 99, encoding="utf-8")
    g2, m2 = load_or_build(files, {"window": 20}, cdir, lambda: v2.copy())

    assert m1 == "rebuilt" and m2 == "rebuilt"
    assert float(g1[0, 0]) == 1.0
    assert float(g2[0, 0]) == 2.0, "输入变了却返回旧缓存"


def test_force_bypasses_cache(tmp_path):
    """force=True 必须强制重算（审计 A1 的真重建模式要用）。"""
    from r9_score_cache import load_or_build

    files = _mk_inputs(tmp_path)
    cdir = tmp_path / "cache"
    calls = {"n": 0}

    def build() -> np.ndarray:
        calls["n"] += 1
        return np.array([[float(calls["n"])]])

    load_or_build(files, {"window": 20}, cdir, build)
    _g, mode = load_or_build(files, {"window": 20}, cdir, build, force=True)
    assert mode == "rebuilt"
    assert calls["n"] == 2, "force=True 没有真正重算"


def test_corrupt_cache_does_not_crash(tmp_path):
    """缓存文件损坏时必须静默重算，不能抛异常中断审计。"""
    from r9_score_cache import cache_key, load_or_build

    files = _mk_inputs(tmp_path)
    cdir = tmp_path / "cache"
    cdir.mkdir()
    (cdir / f"{cache_key(files, {'window': 20})}.npy").write_bytes(b"not a numpy file")

    got, mode = load_or_build(files, {"window": 20}, cdir, lambda: np.array([[7.0]]))
    assert mode == "rebuilt"
    assert float(got[0, 0]) == 7.0


def test_mode_strings_are_exactly_two(tmp_path):
    """mode 只允许两个值，调用方据此披露，不许自造。"""
    from r9_score_cache import load_or_build

    files = _mk_inputs(tmp_path)
    cdir = tmp_path / "cache"
    modes = {load_or_build(files, {"w": 1}, cdir, lambda: np.array([[1.0]]))[1],
             load_or_build(files, {"w": 1}, cdir, lambda: np.array([[1.0]]))[1]}
    assert modes == {"rebuilt", "cache_hit"}, modes
