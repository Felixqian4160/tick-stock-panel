#!/usr/bin/env python
"""R16B — 把旧代际（2010-2018, 610 列）的 95 个 uf_mid_* 映射写进因子词典（legacy 区块）。

输入: out/r16_legacy_uf_mid.json
输出: out/r16_factor_dictionary.json 增加 legacy_2010_2018；
      FACTOR_DICTIONARY.md 末尾追加同名小节（幂等：重复运行替换旧小节）。
"""
from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
OUT = HERE / "out"
LEG = OUT / "r16_legacy_uf_mid.json"
DICT = OUT / "r16_factor_dictionary.json"
MD = HERE / "FACTOR_DICTIONARY.md"
M0, M1 = "<!-- LEGACY_2010_2018_START -->", "<!-- LEGACY_2010_2018_END -->"


def main() -> int:
    leg = json.loads(LEG.read_text(encoding="utf-8"))
    d = json.loads(DICT.read_text(encoding="utf-8"))
    d["legacy_2010_2018"] = {
        "note": leg["note"], "n_old_cols": leg["n_old_cols"], "n_old_uf": leg["n_old_uf"],
        "n_old_uf_mid": leg["n_old_uf_mid"], "n_new_cols": leg["n_new_cols"],
        "n_new_mid_cols": leg["n_new_mid_cols"],
        "mapping_uf_mid_to_mid": leg["mapping"],
        "source": leg["source"],
    }
    DICT.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")

    md = MD.read_text(encoding="utf-8")
    if M0 in md:
        md = md[: md.index(M0)]
    add = [M0, "", "## 旧代际 2010-2018（F1）：95 个 uf_mid_* → mid_* 映射", "",
           f"- 旧文件：{leg['n_old_cols']} 列 / {leg['n_old_uf']} 个 uf（其中 {leg['n_old_uf_mid']} 个 uf_mid_*）",
           f"- R16B 重建后：{leg['n_new_cols']} 列 + factor_values_mid {leg['n_new_mid_cols']} 列（同 2019+ 口径）",
           "- 映射：uf_mid_xxx → mid_xxx（95/95 全部存在）；另新增 4 个 mid（mid_a052_tsrv, mid_489cd829, mid_quan_bp_corr, mid_quan_hfpv_corr）", "",
           "| old (uf_mid_*) | new (mid_*) |", "|---|---|"]
    for k, v in leg["mapping"].items():
        add.append(f"| {k} | {v} |")
    add += ["", M1, ""]
    MD.write_text(md + "\n".join(add), encoding="utf-8")
    print("patched", DICT.name, MD.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
