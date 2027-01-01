"""R126 —— 可委派入口（scripts/r123_delegate_pack.py）的回归测试。

锁定不变量：
  P1 脚本存在，且 FILES 覆盖 harness 需要的 7 个缓存（r29_candidates.load 依赖）
  P2 若 out/delegate_pack 存在 → manifest 齐全且 7 个文件 sha256 与 manifest 一致
  P3 --check 模式对缺文件/被改文件返回非零（负向控制）
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
SCRIPT = HERE / "scripts" / "r123_delegate_pack.py"
PACK = HERE / "out" / "delegate_pack"

NEED = {
    "_cache_ret.npy", "_cache_dates.npy", "_cache_symbols.npy",
    "_r5_breadth.npy", "_r5_mom60.npy", "_score_icw_w20.npy", "_cache_st_mask.npy",
}


def _load():
    spec = importlib.util.spec_from_file_location("r123_delegate_pack", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_p1_files_cover_harness_deps() -> None:
    mod = _load()
    assert set(mod.FILES) == NEED
    assert "C00 harness 口径合同" in mod.CONTRACT
    assert "Calmar 1.33" in mod.CONTRACT
    assert "7.93%" in mod.CONTRACT


def test_p2_manifest_matches_files_when_pack_exists() -> None:
    man_p = PACK / "manifest.json"
    if not man_p.is_file():
        return  # 包未生成（out/ 被 gitignore）→ 不判失败
    man = json.loads(man_p.read_text(encoding="utf-8"))
    assert set(man["files"]) == NEED
    for name, meta in man["files"].items():
        assert (PACK / name).is_file(), name
        assert (PACK / name).stat().st_size == meta["bytes"]
    mod = _load()
    for name in NEED:
        assert mod._sha(PACK / name) == man["files"][name]["sha256"], name


def test_p3_check_detects_tamper(tmp_path, monkeypatch) -> None:
    mod = _load()
    src = PACK
    if not (src / "manifest.json").is_file():
        return
    # 把包复制到 tmp，篡改一个文件 → --check 必须非零
    import shutil
    dst = tmp_path / "pack"
    shutil.copytree(src, dst)
    p = dst / "_cache_dates.npy"
    b = p.read_bytes()
    p.write_bytes(bytes([b[0] ^ 0xFF]) + b[1:])
    monkeypatch.setattr(mod, "DEST", dst)
    monkeypatch.setattr(sys, "argv", ["r123_delegate_pack.py", "--check"])
    assert mod.main() != 0
