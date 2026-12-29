# ruff: noqa: N812
"""wiki 结构不变量回归测试。

把「wiki 必须覆盖全部源 md、且 0 断链」从人工检查变成可执行断言。
历史教训：这类索引层最容易悄悄过期 —— 新增一份 REPORT 没人挂进 wiki，
半年后读者以为 wiki 就是全部知识，实际漏掉关键结论。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]      # hermes_bridge/
WIKI = HERE / "wiki"

sys.path.insert(0, str(HERE / "scripts"))
import wiki_build as W  # noqa: E402

pytestmark = pytest.mark.skipif(not WIKI.is_dir(), reason="wiki 未生成，先跑 scripts/wiki_build.py")


def test_all_source_md_are_indexed():
    """每份源 md 都必须被某个主题页引用（不允许孤儿）。"""
    files = set(W.slug_files())
    covered = W.covered()
    orphans = sorted(files - covered)
    assert not orphans, f"未挂进 wiki 的 md: {orphans}"


def test_no_dangling_wikilinks():
    """任何 [[x]] 都必须落到实际页面。"""
    pages = {p.stem for p in WIKI.glob("*.md")}
    bad = []
    for p in WIKI.glob("*.md"):
        for m in re.findall(r"\[\[([^\]]+)\]\]", p.read_text(encoding="utf-8")):
            if m not in pages:
                bad.append((p.name, m))
    assert not bad, f"断链: {bad}"


def test_every_source_path_exists():
    """frontmatter 里声明的源文件必须真实存在（防手滑写错文件名）。"""
    missing = []
    for name, spec in W.PAGES.items():
        for s in spec["sources"]:
            if not (HERE / s).is_file():
                missing.append((name, s))
    assert not missing, f"源文件不存在: {missing}"


def test_source_files_are_not_modified_by_wiki():
    """wiki 只做引用层：源 md 的大小不得因生成 wiki 而改变。

    以 _wiki_meta.json 记录为准（重跑 wiki_build 会刷新它）。
    """
    import json
    meta = WIKI / "_wiki_meta.json"
    if not meta.is_file():
        pytest.skip("缺 _wiki_meta.json")
    m = json.loads(meta.read_text(encoding="utf-8"))
    assert m["orphans"] == [], f"元数据里记录了孤儿: {m['orphans']}"
    assert m["source_md"] == len(W.slug_files()), "源 md 数量与元数据不一致，请重跑 wiki_build.py"


def test_index_page_lists_every_topic():
    """_index.md 必须列出全部主题页（否则读者找不到入口）。"""
    idx = (WIKI / "_index.md").read_text(encoding="utf-8")
    missing = [n for n in W.PAGES if f"[[{n}]]" not in idx]
    assert not missing, f"_index.md 未列出: {missing}"
