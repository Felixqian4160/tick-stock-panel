# ruff: noqa: B007, BLE001
"""R27 清理归档：ext_data 研究表 + 依赖信号 + 依赖策略（三件套，可恢复）。

用法：
  python r27_archive.py inventory          # 只出清单，不动文件
  python r27_archive.py apply phaseB       # 归档「无任何信号引用」的表
  python r27_archive.py apply phaseC       # 归档其余研究表 + 依赖信号 + 依赖策略
  python r27_archive.py restore [phaseB|phaseC]   # 从备份还原

判据（不可用「信号未引用」当唯一依据）：
  - 生产/活跃表硬保留：dyn_ic_score（生产 score）、ext_gn_ths / ext_hy_ths
    （ext_pull 每分钟在写）、ext_auction_scan（盘口扫描）。
  - phaseB = 磁盘上不被任何信号 JSON 引用的表（零风险）。
  - phaseC = 被信号引用的研究表 + 引用它们的信号 JSON + 使用这些信号的策略。
    三者必须同批动：只归档表而留着信号，引擎会要求生成这些 signal_* 列，
    所有回测直接报「回测字段依赖未生成」。
备份：.backups/ext_cleanup_r27/<phase>/<原相对路径>，清单 .backups/ext_cleanup_r27/<phase>.json
"""

from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EXT = ROOT / "data" / "ext_data"
SIG = ROOT / "data" / "user_data" / "custom_signals"
STRAT = ROOT / "data" / "strategies" / "custom"
BACKUP = ROOT / ".backups" / "ext_cleanup_r27"

PROTECTED = {"dyn_ic_score", "ext_gn_ths", "ext_hy_ths", "ext_auction_scan"}
SIG_RE = re.compile(r"^ENTRY_SIGNALS|^EXIT_SIGNALS", re.M)


def _size(p: Path) -> int:
    return sum(f.stat().st_size for f in p.rglob("*") if f.is_file())


def _signal_tables() -> dict[str, set[str]]:
    """信号 id -> 它引用的 ext 表 id 集合。

    表名自身含下划线（w60_K30L250_o0_r60 是 w60_K30L250_o0 的超串），
    因此不能用一个通用正则去解析列名 —— 按真实表名逐一匹配，长名优先，
    命中后把该片段从文本里抹掉，避免短名被长名前缀误判。
    """
    names = sorted((p.name for p in EXT.iterdir() if p.is_dir()), key=len, reverse=True)
    out: dict[str, set[str]] = {}
    for f in sorted(SIG.glob("*.json")):
        try:
            text = f.read_text(encoding="utf-8")
        except Exception:
            continue
        found: set[str] = set()
        for n in names:
            token = "ext_" + n + "_"
            if token in text:
                found.add(n)
                text = text.replace(token, "ext_@_")
        try:
            sid = json.loads(f.read_text(encoding="utf-8")).get("id", f.stem)
        except Exception:
            sid = f.stem
        out[sid] = found
    return out


def _strategy_signals() -> dict[str, set[str]]:
    """策略文件名 -> 它引用的信号 id 集合（ENTRY/EXIT_SIGNALS + 文件内出现的 signal id）。"""
    known = {f.stem for f in SIG.glob("*.json")}
    out: dict[str, set[str]] = {}
    for f in sorted(STRAT.glob("*.py")):
        text = f.read_text(encoding="utf-8", errors="ignore")
        ids: set[str] = set()
        for line in SIG_RE.findall(text):
            pass
        for m in re.finditer(r"^(?:ENTRY|EXIT)_SIGNALS\s*=\s*(\[[^\]]*\])", text, re.M):
            for s in re.findall(r"[\"']([^\"']+)[\"']", m.group(1)):
                if s in known:
                    ids.add(s)
        out[f.stem] = ids
    return out


def inventory() -> dict:
    tables = {p.name: _size(p) for p in EXT.iterdir() if p.is_dir()}
    sig_tabs = _signal_tables()
    strat_sigs = _strategy_signals()
    referenced = set().union(*sig_tabs.values()) if sig_tabs else set()

    phase_b = sorted(t for t in tables if t not in PROTECTED and t not in referenced)
    phase_c_tables = sorted(t for t in tables if t not in PROTECTED and t in referenced)
    phase_c_signals = sorted(s for s, tabs in sig_tabs.items() if tabs & set(phase_c_tables))
    gone = set(phase_c_signals)
    phase_c_strats = sorted(n for n, ss in strat_sigs.items() if ss & gone)
    keep_strats = sorted(n for n, ss in strat_sigs.items() if not (ss & gone))
    return {
        "tables": tables,
        "phaseB_tables": phase_b,
        "phaseC_tables": phase_c_tables,
        "phaseC_signals": phase_c_signals,
        "phaseC_strategies": phase_c_strats,
        "kept_strategies": keep_strats,
        "sig_tables": {k: sorted(v) for k, v in sig_tabs.items()},
        "strat_sigs": {k: sorted(v) for k, v in strat_sigs.items()},
    }


def _move(items: list[tuple[Path, str]], phase: str) -> dict:
    dest = BACKUP / phase
    dest.mkdir(parents=True, exist_ok=True)
    rec = {"phase": phase, "moved": [], "bytes": 0}
    for src, kind in items:
        rel = src.relative_to(ROOT)
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        if not src.exists():
            continue
        size = _size(src) if src.is_dir() else src.stat().st_size
        shutil.move(str(src), str(target))
        rec["moved"].append({"path": str(rel), "kind": kind, "bytes": size})
        rec["bytes"] += size
    (BACKUP / f"{phase}.json").write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
    return rec


def apply(phase: str) -> dict:
    inv = inventory()
    if phase == "phaseB":
        items = [(EXT / t, "ext_table") for t in inv["phaseB_tables"]]
    elif phase == "phaseC":
        items = [(EXT / t, "ext_table") for t in inv["phaseC_tables"]]
        items += [(SIG / f"{s}.json", "signal") for s in inv["phaseC_signals"]]
        items += [(STRAT / f"{s}.py", "strategy") for s in inv["phaseC_strategies"]]
    else:
        raise SystemExit(f"未知 phase: {phase}")
    return _move(items, phase)


def restore(phase: str) -> int:
    rec = json.loads((BACKUP / f"{phase}.json").read_text(encoding="utf-8"))
    n = 0
    for item in rec["moved"]:
        src = BACKUP / phase / item["path"]
        dst = ROOT / item["path"]
        if src.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dst))
            n += 1
    return n


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "inventory"
    if cmd == "inventory":
        inv = inventory()
        print(json.dumps({k: (len(v) if isinstance(v, list) else v) for k, v in inv.items()
                          if not k.startswith("sig_") and not k.startswith("strat_")},
                         ensure_ascii=False, indent=1))
        print("phaseB 释放 MB:", round(sum(inv["tables"][t] for t in inv["phaseB_tables"]) / 1048576, 1))
        print("phaseC 释放 MB:", round(sum(inv["tables"][t] for t in inv["phaseC_tables"]) / 1048576, 1))
        print("phaseC 表:", inv["phaseC_tables"])
        print("phaseC 策略样例:", inv["phaseC_strategies"][:5], "... 共", len(inv["phaseC_strategies"]))
        print("保留策略数:", len(inv["kept_strategies"]))
        print("保留策略含生产:", "custom_dyn_ic_composite" in inv["kept_strategies"])
    elif cmd == "apply":
        rec = apply(sys.argv[2])
        print(f"{rec['phase']}: 移动 {len(rec['moved'])} 项, 释放 {rec['bytes']/1048576:.1f} MB")
    elif cmd == "restore":
        print("已还原条目:", restore(sys.argv[2]))
