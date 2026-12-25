"""收集运行环境事实 → out/env.json（阶段 A5）。

Hermes 版本来源：`hermes --version` 实测约 1m19s（启动时会自检依赖），
因此结果缓存 7 天（out/.hermes_version_cache.json）；verify 读 env.json 断言，
不每次都重新调用。缓存过期才重新采集。

运行: .venv/bin/python scripts/collect_env.py
"""
from __future__ import annotations

import json
import platform
import re
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

BRIDGE = Path(__file__).resolve().parents[1]
OUT = BRIDGE / "out"
CACHE = OUT / ".hermes_version_cache.json"
CACHE_TTL_DAYS = 7
VERSION_RE = re.compile(r"Hermes Agent\s+(v[\w.+-]+)")


def _now() -> datetime:
    return datetime.now(UTC)


def _pkg_version(name: str) -> str | None:
    from importlib.metadata import PackageNotFoundError, version

    try:
        return version(name)
    except PackageNotFoundError:
        return None


def _hermes_version() -> tuple[str | None, str, str]:
    """返回 (版本, 原始输出, 来源)。优先 7 天内的缓存。"""
    if CACHE.is_file():
        try:
            cached = json.loads(CACHE.read_text(encoding="utf-8"))
            ts = datetime.fromisoformat(cached["collected_at"])
            if _now() - ts < timedelta(days=CACHE_TTL_DAYS) and cached.get("version"):
                return cached["version"], cached.get("raw", ""), "cached"
        except (ValueError, KeyError, OSError):
            pass

    try:
        proc = subprocess.run(["hermes", "--version"], capture_output=True, text=True, timeout=240)
        raw = (proc.stdout or "") + (proc.stderr or "")
    except (OSError, subprocess.SubprocessError) as e:
        return None, f"hermes --version 失败: {e}", "error"

    m = VERSION_RE.search(raw)
    ver = m.group(1).lstrip("v") if m else None
    if ver:
        OUT.mkdir(parents=True, exist_ok=True)
        CACHE.write_text(json.dumps({
            "version": ver, "raw": raw.strip(), "collected_at": _now().isoformat(),
        }, ensure_ascii=False, indent=2), encoding="utf-8")
    return ver, raw.strip(), "live"


def _tsp_facts() -> tuple[str | None, bool]:
    sys.path.insert(0, str(BRIDGE))
    from bridge.runner import tsp_version
    from bridge.tsp_client import TspClient

    try:
        healthy = TspClient(timeout=5).health()
    except Exception:  # noqa: BLE001 - 健康探测失败即离线
        healthy = False
    return tsp_version(), healthy


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    hermes_ver, hermes_raw, hermes_src = _hermes_version()
    tsp_ver, tsp_ok = _tsp_facts()

    env = {
        "generated_at": _now().astimezone().isoformat(),
        "python": sys.version.split()[0],
        "python_executable": sys.executable,
        "platform": platform.platform(),
        "hermes_version": hermes_ver,
        "hermes_version_raw": hermes_raw,
        "hermes_version_source": hermes_src,
        "tsp_version": tsp_ver,
        "tsp_health": tsp_ok,
        "bridge_deps": {
            "mcp": _pkg_version("mcp"),
            "pydantic": _pkg_version("pydantic"),
            "pytest": _pkg_version("pytest"),
        },
    }
    (OUT / "env.json").write_text(
        json.dumps(env, ensure_ascii=False, indent=2), encoding="utf-8",
    )
    print(json.dumps({k: env[k] for k in ("hermes_version", "tsp_version", "tsp_health")},
                     ensure_ascii=False))
    return 0 if hermes_ver else 1


if __name__ == "__main__":
    raise SystemExit(main())
