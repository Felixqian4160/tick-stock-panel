"""R77f：㉙ fuyao 真实凭据取数证据的回归锁。

规则：判据 ㉙ 判 PASS 需要（a）R64/R71 通路演练 PASS；（b）R77f 真实凭据取数成功
且与生产 kline_daily 逐行逐值一致。dummy key 不算证据。
"""
from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]


def test_r77f_evidence_shape():
    p = HERE / "out" / "r77f_fuyao_real_fetch.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    assert d["has_key"] is True
    assert d["ok"] is True
    assert d["n_compared"] > 0
    assert d["n_exact_match"] == d["n_compared"]
    assert d["max_abs_diff"] == 0.0
    assert (d.get("availability") or {}).get("available") is True


def test_c29_grade_pass_when_real_fetch_present():
    p = HERE / "out" / "r77_acceptance.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    it = next(i for i in d["items"] if i["name"].startswith("㉙"))
    assert it["grade"] == "PASS"
    assert "R77f fuyao 真实取数 PASS" in it["detail"]
