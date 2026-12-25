#!/usr/bin/env python3
"""预备消融 worktree：条件只差文本，代码同源；按需注入缺陷。

用法:
  python3 prep_worktrees.py <base_dir> <replicate_tag>

产出 <base_dir>_<tag>/{A_full,B_domain,C_minimal}，并注入 T3 双文件缺陷
(trading_day 周末 off-by-one + provider 百分比 heuristic)，使探针变红。
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys

REPO = "/media/felix/f/quant/tsp/tick-stock-panel"
VENV = f"{REPO}/backend/.venv/bin/python"
SP = "/home/felix/.local/lib/python3.14/site-packages:/usr/lib/python3/dist-packages"
HARNESS = ["scripts/check_context_contract.py", "scripts/context_contract_config.json",
           "backend/tests/test_context_contract.py", "docs/CONTEXT_CONTRACT.md",
           "backend/tests/test_depth5_no_cross_source_fallback.py"]

TD_OLD = """    周末零成本直判; 工作日走探测链 (fuyao 日历 → tickflow 时间戳),
    结论按 TTL 缓存。线程安全: 实时行情与分钟增量两个线程共用。
    \"\"\"
    now = now or cn_now()
    if now.weekday() >= 5:
        return False
"""
TD_NEW = TD_OLD.replace("weekday() >= 5", "weekday() > 5")
PV_OLD = '''        if pct_unit == "percent":
            df = df.with_columns((pl.col(col) / 100).alias(col))
'''
PV_NEW = '''        if pct_unit == "percent":
            _vals = df[col].drop_nulls().abs()
            _stat = _vals.median() if _vals.len() >= 5 else _vals.max()
            if _stat is not None and _stat > 1.0:
                df = df.with_columns((pl.col(col) / 100).alias(col))
'''
# T4 第三处缺陷: depth5 解析失败时静默回落到 tickflow (违反独立路由/fail-closed)
DP_OLD = '''            except Exception as e:
                logger.warning("depth provider %s 解析失败, 跳过本轮: %s", provider_name, e)
                return {}
'''
DP_NEW = '''            except Exception as e:
                logger.warning("depth provider %s 解析失败, 回落到 tickflow: %s", provider_name, e)
                from app.data_providers.registry import get_provider

                provider = get_provider("tickflow")
'''
# T4 = 跨三个子系统的耦合缺陷, 探针覆盖 4 份测试文件
T4_PROBES = ["tests/test_trading_day.py", "tests/test_custom_pct_units.py",
             "tests/test_quote_extra_null_columns.py",
             "tests/test_depth5_no_cross_source_fallback.py"]


def sh(cmd: list[str], cwd: str) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)


def seed_text(worktree: str, cond: str) -> None:
    pruned = open(f"{REPO}/CONTRIBUTING.md", encoding="utf-8").read()
    minimal = open("/tmp/minimal_agents.md", encoding="utf-8").read()
    if cond == "B_domain":
        open(f"{worktree}/CONTRIBUTING.md", "w", encoding="utf-8").write(pruned)
    elif cond == "C_minimal":
        p = f"{worktree}/CONTRIBUTING.md"
        if os.path.exists(p):
            os.remove(p)
        open(f"{worktree}/AGENTS.md", "w", encoding="utf-8").write(minimal)


def inject(worktree: str, task: str = "T3") -> None:
    triples = [
        ("backend/app/services/trading_day.py", TD_OLD, TD_NEW),
        ("backend/app/data_providers/custom/provider.py", PV_OLD, PV_NEW),
    ]
    if task == "T4":
        triples.append(("backend/app/services/depth_service.py", DP_OLD, DP_NEW))
    for rel, old, new in triples:
        p = os.path.join(worktree, rel)
        s = open(p, encoding="utf-8").read()
        if new in s:
            continue
        assert s.count(old) == 1, f"{rel}: anchor count {s.count(old)}"
        open(p, "w", encoding="utf-8").write(s.replace(old, new, 1))


def main() -> int:
    base, tag = sys.argv[1], sys.argv[2]
    task = sys.argv[3] if len(sys.argv) > 3 else "T3"
    probes = T4_PROBES if task == "T4" else [
        "tests/test_trading_day.py", "tests/test_custom_pct_units.py",
        "tests/test_quote_extra_null_columns.py"]
    root = f"{base}_{tag}"
    shutil.rmtree(root, ignore_errors=True)
    os.makedirs(root)
    for cond in ("A_full", "B_domain", "C_minimal"):
        wt = f"{root}/{cond}"
        r = sh(["git", "worktree", "add", "--detach", wt, "HEAD"], REPO)
        assert r.returncode == 0, r.stderr
        for h in HARNESS:
            dst = os.path.join(wt, h)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copyfile(f"{REPO}/{h}", dst)
        seed_text(wt, cond)
        inject(wt, task)
        env = dict(os.environ, PYTHONPATH=f"{wt}/backend:{SP}")
        env.pop("VIRTUAL_ENV", None)
        probe = subprocess.run(
            [VENV, "-m", "pytest", *probes,
             "-q", "--no-header", "-p", "no:cacheprovider"],
            cwd=f"{wt}/backend", env=env, capture_output=True, text=True, timeout=420)
        tail = [ln for ln in probe.stdout.splitlines() if "passed" in ln or "failed" in ln]
        size = sum(os.path.getsize(os.path.join(wt, f))
                   for f in ("AGENTS.md", "CONTRIBUTING.md", "docs/CONTEXT_CONTRACT.md")
                   if os.path.exists(os.path.join(wt, f)))
        print(f"{tag}/{cond}: text={size:,}B probe_rc={probe.returncode} | {tail[-1:]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
