"""R9 原则②：打分矩阵的内容哈希缓存（合法提速，不是「算得更快」）。

诚实披露（写进所有引用处）：
  命中缓存意味着**跳过审计的 A1 重建动作**，省下的是 IO + 计算；
  它不是让计算变快，而是「同输入 → 同输出，已逐位验证过一次」。
  因此调用方必须读取返回的 `mode` 并如实写进产物（`cache_hit` / `rebuilt`）。

key 的构成（只由输入决定，绝不含时间戳/随机数）：
  sha256( 每个输入文件的 (绝对路径, 大小, mtime_ns) 有序列表 + 参数 JSON(sorted) )

用法：
    from r9_score_cache import load_or_build
    score, mode = load_or_build(files, {"window": 20}, cache_dir, build_fn)
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Iterable
from pathlib import Path

import numpy as np


def cache_key(files: Iterable[Path], params: dict) -> str:
    """输入内容指纹：文件 (路径, 大小, mtime_ns) 有序列表 + 参数（键排序）。"""
    h = hashlib.sha256()
    for p in files:
        p = Path(p)
        st = p.stat()
        h.update(str(p.resolve()).encode("utf-8"))
        h.update(b"\x00")
        h.update(str(st.st_size).encode("utf-8"))
        h.update(b"\x00")
        h.update(str(st.st_mtime_ns).encode("utf-8"))
        h.update(b"\x1e")
    h.update(json.dumps(params, sort_keys=True, ensure_ascii=False).encode("utf-8"))
    return h.hexdigest()


def load_or_build(
    files: Iterable[Path],
    params: dict,
    cache_dir: Path | str,
    build: Callable[[], np.ndarray],
    *,
    force: bool = False,
) -> tuple[np.ndarray, str]:
    """返回 (矩阵, mode)。mode ∈ {"cache_hit", "rebuilt"}。

    缓存损坏 / 不可读 ⇒ 静默重算（审计不能因为一个坏缓存就中断）。
    """
    cdir = Path(cache_dir)
    cdir.mkdir(parents=True, exist_ok=True)
    key = cache_key(files, params)
    cpath = cdir / f"{key}.npy"

    if not force and cpath.is_file():
        try:
            arr = np.load(cpath)
            return arr, "cache_hit"
        except Exception:                      # noqa: BLE001  坏缓存 ⇒ 重算
            cpath.unlink(missing_ok=True)

    arr = build()
    tmp = cdir / f"{key}.tmp"
    with open(tmp, "wb") as fh:                 # 用句柄写入，绕开 np.save 的 .npy 后缀逻辑
        np.save(fh, arr)
    tmp.replace(cpath)                          # 原子落盘，避免半写文件
    return arr, "rebuilt"
