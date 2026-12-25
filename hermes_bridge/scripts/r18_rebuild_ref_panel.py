"""R18：用与 D 段（2010-2018）完全相同的重建口径，把 2019-2026 的 panel_w20 也重算一遍，
输出到 hermes_bridge/out/ref_panel_rebuilt_w20/，用于检验「口径混用」是否影响 2019-2026 的结论。

用法: ../backend/.venv/bin/python scripts/r18_rebuild_ref_panel.py
"""
# ruff: noqa: N812
from __future__ import annotations

import sys
from pathlib import Path

BRIDGE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BRIDGE / "scripts"))

import r17_d_panel as P  # noqa: E402

P.OUT_DIR = BRIDGE / "out" / "ref_panel_rebuilt_w20"
P.OUT_JSON = BRIDGE / "out" / "r18_ref_panel_rebuilt.json"

if __name__ == "__main__":
    sys.argv = ["r18_rebuild_ref_panel", "--years", "2019-2026"]
    raise SystemExit(P.main())
