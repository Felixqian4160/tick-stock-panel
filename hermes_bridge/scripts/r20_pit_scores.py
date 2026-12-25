#!/usr/bin/env python3
"""R20：用 PIT 面板（out/unified_variants/panel_w20 → ref_panel_rebuilt_w20）生成 9 个 (K,L) 打分的 score 矩阵。

与 R18 的 _score_r18_unified_w20.npy 同法（build_score with VARIANT_DIR=unified_variants），
K∈{15,25,35} × L∈{60,120,250}，输出 out/_score_r20_pit_k{K}l{L}.npy。
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "scripts"))

import build_score as bs  # noqa: E402

bs.VARIANT_DIR = (HERE / "out" / "unified_variants").resolve()


def main() -> int:
    for k in (15, 25, 35):
        for ll in (60, 120, 250):
            out = f"_score_r20_pit_k{k}l{ll}.npy"
            if (HERE / "out" / out).exists():
                print("skip", out, flush=True)
                continue
            sys.argv = ["build_score", "--window", "20", "--k", str(k), "--l", str(ll),
                        "--out", out]
            rc = bs.main()
            print("done", out, rc, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
