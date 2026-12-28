"""R65 — 自定义 Page Pack 的 `@/lib/api` 具名 import 必须真的存在。

背景（CI 首次跑到 frontend 构建时抓到）：`frontend/src/custom/factor-matrix/Page.tsx`
`import { apiGetJson } from '@/lib/api'`，而 `src/lib/api.ts` 并没有导出 `apiGetJson`
→ `tsc` 报 TS2305 + 两个隐式 any，`pnpm build` 红。本地 `pnpm build` 之前没跑过，
所以这个 bug 在分支上躺了多轮。

这条测试是纯静态扫描（不跑 tsc）：解析 `frontend/src/lib/api.ts` 的导出名，
再核对 `frontend/src/custom/*/Page.tsx` 里从 `@/lib/api` 具名导入的每个符号。
"""
from __future__ import annotations

import re
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
FE = HERE.parent / "frontend"
API_TS = FE / "src" / "lib" / "api.ts"
CUSTOM_DIR = FE / "src" / "custom"


def _exported_names(src: str) -> set[str]:
    names: set[str] = set()
    for m in re.finditer(
        r"^export\s+(?:declare\s+)?(?:async\s+)?(?:function|const|let|var|class|enum|interface|type)\s+([A-Za-z0-9_$]+)",
        src, re.M,
    ):
        names.add(m.group(1))
    for m in re.finditer(r"^export\s*\{([^}]*)\}", src, re.M):
        for part in m.group(1).split(","):
            part = part.strip()
            if not part:
                continue
            if " as " in part:
                part = part.split(" as ")[-1].strip()
            names.add(part)
    return names


def _named_imports(page: str) -> set[str]:
    out: set[str] = set()
    for m in re.finditer(r"import\s*\{([^}]*)\}\s*from\s*'@/lib/api'", page, re.S):
        for part in m.group(1).split(","):
            part = part.strip()
            if not part:
                continue
            if part.startswith("type "):
                part = part[len("type "):].strip()
            if " as " in part:
                part = part.split(" as ")[0].strip()
            out.add(part)
    return out


def test_api_ts_parses():
    src = API_TS.read_text(encoding="utf-8")
    names = _exported_names(src)
    assert "api" in names, "解析失败：api.ts 应有 export const api"
    assert "ApiError" in names or any("Error" in n for n in names)


def test_custom_pages_import_only_exported_api_symbols():
    exported = _exported_names(API_TS.read_text(encoding="utf-8"))
    pages = sorted(CUSTOM_DIR.glob("*/Page.tsx"))
    assert pages, "没找到 frontend/src/custom/*/Page.tsx"
    bad: list[str] = []
    for p in pages:
        for name in _named_imports(p.read_text(encoding="utf-8")):
            if name not in exported:
                bad.append(f"{p.relative_to(FE)}: {name}")
    assert not bad, "从 @/lib/api 导入了不存在的符号（tsc 会 TS2305）：\n" + "\n".join(bad)


def test_factor_matrix_page_has_local_helper():
    """factor-matrix 是 Page Pack 适配层，helper 必须留在本文件内（不改核心 api.ts）。"""
    src = (CUSTOM_DIR / "factor-matrix" / "Page.tsx").read_text(encoding="utf-8")
    assert "async function apiGetJson" in src
    assert "from '@/lib/api'" not in src
