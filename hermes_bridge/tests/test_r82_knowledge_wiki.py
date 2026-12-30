"""R82d：自建 wiki 五类条目（goal §5.5）的结构回归。

- 五个文件都存在：lessons / failures / factor-sources / source-traits / decisions
- 每条 front-matter 含 7 个字段：date / round / source / evidence / conclusion / scope / expiry
- evidence 路径必须真实存在（可追溯），不得是虚构路径
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
KDIR = HERE / "KNOWLEDGE"
FILES = ["lessons.md", "failures.md", "factor-sources.md", "source-traits.md", "decisions.md"]
FIELDS = ["date", "round", "source", "evidence", "conclusion", "scope", "expiry"]


def _entries(text: str) -> list[dict]:
    out = []
    for block in re.findall(r"---\n(.*?)\n---", text, flags=re.S):
        d = {}
        for ln in block.splitlines():
            if ":" in ln:
                k, v = ln.split(":", 1)
                d[k.strip()] = v.strip()
        if d:
            out.append(d)
    return out


def test_five_files_exist():
    for f in FILES:
        assert (KDIR / f).is_file(), f"缺 KNOWLEDGE/{f}"


def test_every_entry_has_all_fields_and_evidence_exists():
    missing, bad_ev = [], []
    n = 0
    for f in FILES:
        for e in _entries((KDIR / f).read_text(encoding="utf-8")):
            n += 1
            for k in FIELDS:
                if not e.get(k):
                    missing.append((f, k))
            ev = e.get("evidence", "")
            # 路径可相对 hermes_bridge 或项目根（data/... 是相对项目根）
            if ev and not ((HERE / ev).exists() or (HERE.parent / ev).exists()):
                bad_ev.append((f, ev))
    assert n >= 15, f"条目太少: {n}"
    assert not missing, f"缺字段: {missing[:5]}"
    assert not bad_ev, f"evidence 路径不存在: {bad_ev[:5]}"


def test_regenerate_is_idempotent():
    import importlib
    import sys

    sys.path.insert(0, str(HERE / "scripts"))
    m = importlib.import_module("r82_knowledge_wiki")
    before = {f: (KDIR / f).read_text(encoding="utf-8") for f in FILES}
    m.main()
    after = {f: (KDIR / f).read_text(encoding="utf-8") for f in FILES}
    assert before == after
