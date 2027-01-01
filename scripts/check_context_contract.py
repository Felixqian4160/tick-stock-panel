#!/usr/bin/env python3
"""Executable replacement for the prose "contract" docs.

This script IS the contract. Anything it can check must not be written as
prose that an agent is asked to read and remember.

It enforces five classes of rules that used to live only in
``CONTRIBUTING.md`` / ``AGENTS.md``:

  C1  root-instruction budget      AGENTS.md stays small and non-duplicative
  C2  no bilingual duplication     one document must not carry two copies of
                                   the same normative content
  C3  claim -> test binding        every documented data/behaviour invariant
                                   must be enforced by a named test that still
                                   contains its assertion
  C4  layer boundaries             TickFlow SDK imports stay in their lane
  C5  single source of truth       frontend capability ids / tier vocabulary /
                                   raw network calls stay in their allowlists

Usage
-----
    python3 scripts/check_context_contract.py                 # exit 0/1
    python3 scripts/check_context_contract.py --json          # machine report
    python3 scripts/check_context_contract.py --markdown      # regenerate docs
                                                              # (piped output)

The pytest wrapper ``backend/tests/test_context_contract.py`` runs this file,
so the existing CI job (``uv run pytest tests -q``) enforces it with no CI
change. Config lives in ``scripts/context_contract_config.json`` so the
allowlists are data, not code.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
CONFIG = REPO / "scripts" / "context_contract_config.json"


# --------------------------------------------------------------------------- #
# config
# --------------------------------------------------------------------------- #
def load_config() -> dict:
    with CONFIG.open(encoding="utf-8") as fh:
        return json.load(fh)


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
def read(rel: str) -> str:
    return (REPO / rel).read_text(encoding="utf-8", errors="replace")


def exists(rel: str) -> bool:
    return (REPO / rel).exists()


def walk(rel: str, suffixes: tuple[str, ...]) -> list[Path]:
    base = REPO / rel
    if not base.exists():
        return []
    out: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(base):
        dirnames[:] = [d for d in dirnames if d not in {"node_modules", "dist", ".venv", "__pycache__"}]
        for fn in filenames:
            if fn.endswith(suffixes):
                out.append(Path(dirpath) / fn)
    return sorted(out)


def rel_of(p: Path) -> str:
    return str(p.relative_to(REPO)).replace(os.sep, "/")


@dataclass
class Violation:
    check: str
    message: str
    file: str = ""
    hint: str = ""

    def render(self) -> str:
        loc = f" [{self.file}]" if self.file else ""
        out = f"FAIL {self.check}{loc}: {self.message}"
        if self.hint:
            out += f"\n     hint: {self.hint}"
        return out


# --------------------------------------------------------------------------- #
# C1  root-instruction budget
# --------------------------------------------------------------------------- #
def check_root_budget(cfg: dict) -> list[Violation]:
    out: list[Violation] = []
    root = cfg["root_instructions"]
    path = root["path"]
    if not exists(path):
        out.append(Violation("C1", f"{path} is missing"))
        return out
    size = (REPO / path).stat().st_size
    budget = root["max_bytes"]
    if size > budget:
        out.append(Violation(
            "C1", f"{path} is {size} bytes > budget {budget}",
            hint="root instructions are loaded into every agent session. "
                 "Anything a script can check belongs in scripts/, not here.",
        ))
    text = read(path)
    # root instructions must not restate another document verbatim
    for other in root["must_not_duplicate"]:
        if not exists(other):
            continue
        o_lines = {ln.strip() for ln in read(other).splitlines() if len(ln.strip()) > 40}
        dup = [ln for ln in text.splitlines() if ln.strip() in o_lines]
        if dup:
            out.append(Violation(
                "C1", f"{len(dup)} line(s) copied verbatim from {other}",
                file=path, hint="link to the source instead of copying it",
            ))
    return out


# --------------------------------------------------------------------------- #
# C2  no bilingual / duplicated normative body
# --------------------------------------------------------------------------- #
def _norm_lines(text: str) -> list[str]:
    return [re.sub(r"\s+", " ", ln).strip() for ln in text.splitlines()
            if len(ln.strip()) > 12]


def check_duplication(cfg: dict) -> list[Violation]:
    out: list[Violation] = []
    for spec in cfg["duplication"]:
        if spec.get("enforce") is False:
            continue
        path = spec["path"]
        if not exists(path):
            continue
        text = read(path)
        marker = spec.get("split_marker")
        if marker and marker in text:
            # bilingual file: the same numbered sections appear in two languages,
            # so line-overlap is useless. Compare the section-number skeleton.
            head, tail = text.split(marker, 1)
            nums_a = set(re.findall(r"^#{2,3}\s+(\d+(?:\.\d+)?)", head, re.M))
            nums_b = set(re.findall(r"^#{2,3}\s+(\d+(?:\.\d+)?)", tail, re.M))
            if nums_a and nums_b:
                overlap = len(nums_a & nums_b) / min(len(nums_a), len(nums_b))
                limit = spec["max_overlap_ratio"]
                if overlap > limit:
                    out.append(Violation(
                        "C2",
                        f"{path} carries the same {len(nums_a & nums_b)} numbered "
                        f"sections twice ({overlap:.0%} of the smaller half; limit "
                        f"{limit:.0%}) — one language only",
                        file=path,
                        hint="archive the second language for humans "
                             "(docs/archive/) so agents are not asked to read it",
                    ))
            continue
        half = len(_norm_lines(text)) // 2
        lines = _norm_lines(text)
        a = set(lines[:half])
        b = set(lines[half:])
        if not a or not b:
            continue
        overlap = len(a & b) / min(len(a), len(b))
        limit = spec["max_overlap_ratio"]
        if overlap > limit:
            out.append(Violation(
                "C2",
                f"{path} carries two near-identical bodies "
                f"({overlap:.0%} of the smaller half is duplicated; limit {limit:.0%})",
                file=path,
                hint="keep one language; the other belongs in a human-only "
                     "archive, not in text every agent is told to read",
            ))
    return out


# --------------------------------------------------------------------------- #
# C3  claim -> test binding
# --------------------------------------------------------------------------- #
@dataclass
class Binding:
    claim_id: str
    description: str
    doc_refs: list[str]
    test_path: str
    assertion_regex: str
    status: str = field(default="missing")


def check_bindings(cfg: dict) -> tuple[list[Violation], list[Binding]]:
    out: list[Violation] = []
    bindings: list[Binding] = []
    for b in cfg["bindings"]:
        bd = Binding(b["id"], b["description"], b.get("doc_refs", []),
                     b["test"], b["regex"])
        if not exists(bd.test_path):
            bd.status = "test_missing"
            out.append(Violation(
                "C3", f"binding {bd.claim_id}: enforcing test {bd.test_path} does not exist",
                hint="the doc claim it enforced is now unenforced; restore the test "
                     "or delete the claim",
            ))
            bindings.append(bd)
            continue
        body = read(bd.test_path)
        if not re.search(bd.assertion_regex, body):
            bd.status = "assertion_missing"
            out.append(Violation(
                "C3",
                f"binding {bd.claim_id}: {bd.test_path} no longer contains "
                f"/{bd.assertion_regex}/",
                hint="the assertion that made this documented invariant real is gone",
            ))
        else:
            bd.status = "ok"
        bindings.append(bd)
    return out, bindings


# --------------------------------------------------------------------------- #
# C4  layer boundaries
# --------------------------------------------------------------------------- #
def check_boundaries(cfg: dict) -> list[Violation]:
    out: list[Violation] = []
    for spec in cfg["boundaries"]:
        pattern = re.compile(spec["forbidden_regex"])
        allow = set(spec.get("allow", []))
        roots = spec["roots"]
        for root in roots:
            for p in walk(root, tuple(spec.get("suffixes", [".py"]))):
                rel = rel_of(p)
                if rel in allow or any(rel.startswith(a) for a in allow):
                    continue
                for i, line in enumerate(read(rel).splitlines(), 1):
                    if pattern.search(line) and not line.lstrip().startswith("#"):
                        out.append(Violation(
                            "C4", f"{spec['name']}: {line.strip()[:90]}",
                            file=f"{rel}:{i}", hint=spec.get("hint", ""),
                        ))
    return out


# --------------------------------------------------------------------------- #
# C5  single source of truth (cross-language)
# --------------------------------------------------------------------------- #
def registry_capability_ids() -> set[str]:
    """Parse CAPABILITY_REGISTRY ids out of Python without importing the app."""
    src = read("backend/app/data_providers/capabilities.py")
    start = src.index("CAPABILITY_REGISTRY")
    body = src[start:]
    return set(re.findall(r'"id":\s*"([a-z0-9_]+)"', body))


def check_single_source(cfg: dict) -> list[Violation]:
    out: list[Violation] = []
    reg = registry_capability_ids()

    for spec in cfg["single_source"]:
        if spec.get("requires_registry_ids"):
            allow = set(spec["allow"]) | reg
        else:
            allow = set(spec["allow"])
        pattern = re.compile(spec["regex"])
        # 可选: 只扫渲染文案, 跳过源码注释 (注释里讨论档位是正当的)
        skip_comments = bool(spec.get("skip_comments"))
        # 可选: 同句必须出现订阅语境才判定 (「档位」是通用词: 推理档位/枢轴档位/分时档位)
        context = spec.get("require_context")
        hits: list[Violation] = []
        for root in spec["roots"]:
            for p in walk(root, tuple(spec.get("suffixes", [".ts", ".tsx"]))):
                rel = rel_of(p)
                if any(rel.startswith(a) for a in spec.get("allow_paths", [])):
                    continue
                for i, line in enumerate(read(rel).splitlines(), 1):
                    stripped = line.lstrip()
                    if skip_comments and stripped.startswith(("//", "/*", "*", "#")):
                        continue
                    if context is not None and not re.search(context, line):
                        continue
                    m = pattern.search(line)
                    if not m:
                        continue
                    tok = m.group(0)
                    if spec.get("requires_registry_ids") and tok not in allow:
                        continue
                    if tok in allow and not spec.get("requires_registry_ids"):
                        continue
                    hits.append(Violation(
                        "C5", f"{spec['name']}: {tok}",
                        file=f"{rel}:{i}", hint=spec.get("hint", ""),
                    ))

        # ratchet: a rule that already has live violations cannot hard-fail the
        # repo, but it must never get worse. The ceiling is data in the config.
        ceiling = spec.get("max_violations")
        if not spec.get("enforce", True) and ceiling is not None:
            if len(hits) > ceiling:
                out.append(Violation(
                    "C5",
                    f"{spec['name']}: {len(hits)} occurrences > ratchet ceiling "
                    f"{ceiling} (regression: this used-to-be-prose rule got worse)",
                    hint=spec.get("hint", ""),
                ))
            continue
        out.extend(hits)
    return out


# --------------------------------------------------------------------------- #
# report
# --------------------------------------------------------------------------- #
def check_prose_budget(cfg: dict) -> list[Violation]:
    """C6: agent 面向散文总量护栏 —— 消融实证 71KB 与 5KB 同分, 超预算即回归。"""
    out: list[Violation] = []
    spec = cfg["prose_budget"]
    total = 0
    for rel in spec["paths"]:
        if exists(rel):
            total += (REPO / rel).stat().st_size
    if total > spec["max_bytes"]:
        out.append(Violation(
            "C6",
            f"agent-facing prose is {total} bytes > budget {spec['max_bytes']}",
            hint="ablation (evidence/context_ablation_20261209) shows 5KB matches 71KB "
                 "on real tasks; anything a script can check must move to code",
        ))
    return out


# --------------------------------------------------------------------------- #
# report
# --------------------------------------------------------------------------- #
def run_all(cfg: dict):
    v: list[Violation] = []
    v += check_root_budget(cfg)
    v += check_duplication(cfg)
    b_v, bindings = check_bindings(cfg)
    v += b_v
    v += check_boundaries(cfg)
    v += check_single_source(cfg)
    v += check_prose_budget(cfg)
    return v, bindings


def to_markdown(bindings: list[Binding]) -> str:
    lines = [
        "<!-- GENERATED by scripts/check_context_contract.py --markdown. Do not edit. -->",
        "",
        "# Context contract (generated)",
        "",
        "Every row is a documented invariant **and** the test that makes it real.",
        "The linter fails if the test is deleted or its assertion disappears, so this",
        "table cannot drift from the code. Generated by",
        "`python3 scripts/check_context_contract.py --markdown`.",
        "",
        "| claim id | invariant | enforced by |",
        "| --- | --- | --- |",
    ]
    for b in bindings:
        docs = ", ".join(f"`{d}`" for d in b.doc_refs) or "—"
        lines.append(f"| `{b.claim_id}` | {b.description} | `{b.test_path}` |")
    lines += [
        "",
        "## What is deliberately *not* written here",
        "",
        "- Anything a script can decide (units, trading days, limit prices, capability",
        "  routing, layer boundaries, licence trailers) — see",
        "  `scripts/check_context_contract.py` and the tests it binds.",
        "- Anything CI already gates (`pytest`, `tsc`, `vitest`, DCO trailer check).",
        "- The Chinese duplicate of this guide — kept in `docs/archive/` for humans.",
    ]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", action="store_true", help="machine-readable report")
    ap.add_argument("--markdown", action="store_true", help="print generated doc")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    cfg = load_config()
    violations, bindings = run_all(cfg)

    if args.markdown:
        sys.stdout.write(to_markdown(bindings))
        return 0

    if args.json:
        print(json.dumps({
            "violations": [v.__dict__ for v in violations],
            "bindings": [b.__dict__ for b in bindings],
            "counts": {
                "violations": len(violations),
                "bindings_total": len(bindings),
                "bindings_ok": sum(1 for b in bindings if b.status == "ok"),
            },
        }, ensure_ascii=False, indent=2))
        return 1 if violations else 0

    if not args.quiet:
        n_ok = sum(1 for b in bindings if b.status == "ok")
        print(f"context contract: {len(bindings)} claim->test bindings "
              f"({n_ok} ok), {len(violations)} violation(s)")
        for v in violations:
            print(v.render())
    return 1 if violations else 0


if __name__ == "__main__":
    raise SystemExit(main())
