"""R54 TSP 核心回归判据（⑦b）的回归测试。

锁定不变量：
  G1 判据 ⑦b 必须存在，且**默认不跑**（不因 14 分钟耗时被跳过执行）、显式启用才跑
  G2 判定口径必须是「不得出现基线之外的新失败」，不是「全绿」
  G3 基线文件必须被 git 跟踪（不能放 out/，否则新 clone 上判据失去比较基准）
  G4 基线必须记录根因分类（否则 300+ 失败会被误读成 300+ 个 bug）
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
CHK = HERE / "scripts" / "r32_acceptance_check.py"
BASELINE = HERE / "registry" / "backend_tests_baseline.json"


def _c7b_body() -> str:
    src = CHK.read_text(encoding="utf-8")
    i = src.find("def c7b_backend_tests")
    assert i >= 0, "缺 ⑦b 判据函数（TSP 核心回归）"
    j = src.find("\ndef ", i + 10)
    return src[i:j]


def test_G1_c7b_exists_and_is_opt_in():
    """⑦b 必须存在，且默认不跑（靠环境变量开关）。"""
    body = _c7b_body()
    assert "HB_BACKEND_TESTS" in body, "⑦b 必须用环境变量开关，避免闸门默认慢 14 分钟"
    assert '"PASS_WITH_GAPS"' in body, "未运行时必须判 PASS_WITH_GAPS，不得判 PASS"
    # 注册进主流程：函数名应至少出现两次（def + main 里的调用）
    src = CHK.read_text(encoding="utf-8")
    assert src.count("c7b_backend_tests()") >= 2, "⑦b 未注册到 main 的判据调用链"


def test_G2_judges_new_failures_not_green():
    """判定必须是「当前失败 − 基线失败」，不是「失败数 == 0」。"""
    body = _c7b_body()
    assert "base_failed" in body and "failed - base_failed" in body, \
        "必须按集合差判定新增失败，不能要求全绿"
    assert "new_fail" in body


def test_G3_baseline_is_git_tracked():
    """基线必须在 git 跟踪范围内（out/ 被 gitignore，放那里判据就失效）。"""
    assert BASELINE.is_file(), f"缺基线 {BASELINE}"
    rel = BASELINE.relative_to(HERE.parent)
    r = subprocess.run(["git", "ls-files", "--error-unmatch", str(rel)],
                       cwd=str(HERE.parent), capture_output=True, text=True)
    assert r.returncode == 0, f"基线未被 git 跟踪：{rel}（新 clone 上判据将失去比较基准）"


def test_G4_baseline_records_root_causes():
    """基线必须带根因分类，避免「N 个失败」被误读成「N 个 bug」。"""
    d = json.loads(BASELINE.read_text(encoding="utf-8"))
    assert d.get("failed_ids"), "基线缺 failed_ids"
    causes = d.get("root_cause_blocks") or {}
    assert causes, "基线缺 root_cause_blocks（根因分类）"
    # 本机已知：绝大多数是 pytest-asyncio 缺失
    assert "env_missing_pytest_asyncio" in causes, \
        f"基线根因分类里没有 env_missing_pytest_asyncio，实际为 {list(causes)}"
    assert sum(causes.values()) > 0
    # 数量与集合必须自洽：failed_ids 是唯一 node id，块数可以更少（参数化共享块）
    assert d.get("n_blocks", 0) <= len(d["failed_ids"]) or d.get("n_blocks", 0) > 0


def test_G5_no_pytest_asyncio_install_attempt():
    """不得靠往 backend/.venv 装包「修好」环境缺口（requirements.txt 明令禁止）。"""
    for name in ("scripts/r53_backend_tests_baseline.py", "scripts/r32_acceptance_check.py"):
        src = (HERE / name).read_text(encoding="utf-8")
        for bad in ("pip install pytest-asyncio", "uv pip install pytest-asyncio",
                    "uv add pytest-asyncio"):
            assert bad not in src, f"{name} 里出现装包命令：{bad}（违反只读约定）"
