"""R77e：㉖ 每日同步 判 PASS 的依据锁死。

规则：`ok`（不自动合并 / 契约 rc=0 / 字段齐 / 日志可解析）**且** 变更适配路径有实质证据
（R56 隔离适配已合入真实上游 v0.5.4 + R73 两条失败分支 PASS）。
daily 脚本自身最近一次 behind=0 只是「上游无新提交」，不影响判级，但必须在 detail 里写明。
"""
from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]


def test_c26_grade_pass_requires_iso_merge_and_r73():
    p = HERE / "out" / "r77_acceptance.json"
    if not p.is_file():
        p = HERE / "out" / "r76_acceptance.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    it = next(i for i in d["items"] if i["name"].startswith("㉖"))
    assert it["grade"] == "PASS"
    assert "R56 已合入且 R73 通过 True" in it["detail"]
    assert "behind=0" in it["detail"]  # 来源如实标注


def test_iso_evidence_files_exist():
    iso = json.loads((HERE / "out" / "r56_v054_merge.json").read_text(encoding="utf-8"))
    assert iso.get("merged") is True and iso.get("no_conflict_markers") is True
    assert iso.get("rollback_point")
    r73 = json.loads((HERE / "out" / "r73_sync_branches.json").read_text(encoding="utf-8"))
    assert r73.get("pass") is True
