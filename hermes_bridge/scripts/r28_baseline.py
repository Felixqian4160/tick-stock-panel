# ruff: noqa: BLE001
"""R28 P0 基线采集：所有指标同口径落盘，供后续每轮对比。

输出 hermes_bridge/out/r28_baseline.json + 控制台摘要。
只读，不修改任何数据。
"""
from __future__ import annotations

import glob
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "hermes_bridge" / "out" / "r28_baseline.json"


def _sh(cmd: str) -> str:
    return subprocess.run(cmd, shell=True, cwd=ROOT, capture_output=True, text=True).stdout.strip()


def _loc(pattern: str, exclude: tuple[str, ...] = ()) -> int:
    total = 0
    for f in glob.glob(str(ROOT / pattern), recursive=True):
        if any(x in f for x in exclude):
            continue
        try:
            with open(f, encoding="utf-8", errors="ignore") as fh:
                total += sum(1 for _ in fh)
        except OSError:
            pass
    return total


def _fingerprint(paths: list[str]) -> dict:
    """数据快照指纹：目录内所有 parquet 的 (相对路径, size) 摘要。"""
    entries = []
    for p in paths:
        base = ROOT / p
        if not base.exists():
            continue
        for f in sorted(base.rglob("*.parquet")):
            entries.append((str(f.relative_to(ROOT)), f.stat().st_size))
    h = hashlib.sha256()
    for rel, size in entries:
        h.update(f"{rel}:{size}".encode())
    return {"files": len(entries), "sha256": h.hexdigest()[:16]}


def main() -> None:
    sys.path.insert(0, str(ROOT / "backend"))
    import polars as pl

    fv = sorted(glob.glob(str(ROOT / "data/factor_values/*.parquet")))
    cols = {os.path.basename(p)[:4]: len(pl.read_parquet_schema(p)) for p in fv}
    sample = pl.read_parquet(fv[-1])
    uf = [c for c in sample.columns if c.startswith("uf_")]

    health = _sh("curl -s -m 6 http://127.0.0.1:3018/health")
    try:
        health_obj = json.loads(health)
    except Exception:
        health_obj = {"raw": health}

    rec = {
        "git": {
            "head": _sh("git rev-parse --short HEAD"),
            "branch": _sh("git rev-parse --abbrev-ref HEAD"),
            "dirty_files": len(_sh("git status --porcelain").splitlines()),
        },
        "service": {
            "health": health_obj.get("status"),
            "version": health_obj.get("version"),
            "rss_gib": round((health_obj.get("rss_bytes") or 0) / 2**30, 2),
        },
        "loc": {
            "backend_app": _loc("backend/app/**/*.py", ("__pycache__",)),
            "backend_tests": _loc("backend/tests/**/*.py", ("__pycache__",)),
            "hermes_bridge_py": _loc("hermes_bridge/**/*.py", ("__pycache__", ".venv")),
        },
        "factors": {
            "panel_years": len(cols),
            "panel_columns_set": sorted(set(cols.values())),
            "uf_columns": len(uf),
            "registered_defs": len(glob.glob(str(ROOT / "data/user_data/custom_factors/*.json"))),
        },
        "strategies": {
            "files": len(glob.glob(str(ROOT / "data/strategies/custom/*.py"))),
            "signals": len(glob.glob(str(ROOT / "data/user_data/custom_signals/*.json"))),
            "position_policies": len(glob.glob(str(ROOT / "data/user_data/position_policies/up_*.py"))),
        },
        "data_snapshot": {
            "factor_values": _fingerprint(["data/factor_values"]),
            "ext_data": _fingerprint(["data/ext_data"]),
        },
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(rec, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
