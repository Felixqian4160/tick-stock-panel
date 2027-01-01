# ruff: noqa: N802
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

import pytest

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
    """基线必须带根因分类与自洽的块数，避免「N 个失败」被误读成「N 个 bug」。

    不写死某个具体根因（如 env_missing_pytest_asyncio）——
    该缺口已修复，写死会让测试随环境变化而误报。
    """
    d = json.loads(BASELINE.read_text(encoding="utf-8"))
    assert d.get("failed_ids"), "基线缺 failed_ids"
    causes = d.get("root_cause_blocks") or {}
    assert causes, "基线缺 root_cause_blocks（根因分类）"
    # 块数必须与 failed_ids 数量级自洽（参数化用例会共享一个块，故块数 ≤ 失败数）
    assert 0 < d.get("n_blocks", 0) <= len(d["failed_ids"]), \
        f"n_blocks={d.get('n_blocks')} 与 failed_ids={len(d['failed_ids'])} 不自洽"
    # 根因分类必须覆盖全部失败块，不能有块漏分类
    assert sum(causes.values()) == d["n_blocks"], \
        f"根因分类块数 {sum(causes.values())} != n_blocks {d['n_blocks']}"


def test_G7_baseline_records_environment():
    """基线必须记录环境版本；否则换环境后判据会把环境差异读成代码回归。"""
    d = json.loads(BASELINE.read_text(encoding="utf-8"))
    env = d.get("env") or {}
    assert env.get("backend_venv_python"), "基线缺 env.backend_venv_python"
    pkgs = env.get("packages") or {}
    assert pkgs.get("pytest"), f"基线未记录 pytest 版本：{pkgs}"
    # pytest-asyncio 缺失会让 ~83% 的 async 用例根本不执行 —— 必须显式记录
    assert "pytest-asyncio" in pkgs, f"基线未记录 pytest-asyncio：{pkgs}"


def test_G8_known_flaky_is_engine_family_only():
    """已知偶发集必须限定在 engine jobs/调度器一族，且带说明。

    这是防止「把难修的失败偷偷塞进偶发集」的唯一闸门。
    """
    d = json.loads(BASELINE.read_text(encoding="utf-8"))
    flaky = d.get("known_flaky_ids")
    if not flaky:
        pytest.skip("本轮基线未声明已知偶发集")
    allowed = ("test_engine_jobs", "test_engine_schedules", "test_engine_trading_schedules")
    bad = [x for x in flaky if not any(k in x for k in allowed)]
    assert not bad, f"偶发集里出现 engine 族之外的用例：{bad}"
    assert d.get("known_flaky_note"), "偶发集必须带 known_flaky_note 说明口径"


def test_G9_log_error_line_is_not_collection_error():
    """`ERROR app.x:file.py:62 消息` 是日志行，不得被记成收集错误。"""
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "_r53_base", HERE / "scripts" / "r53_backend_tests_baseline.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    sample = (
        "ERROR    app.strategy_library:strategy_library.py:62 本地策略库未启用 (ValueError)\n"
        "FAILED tests/a.py::test_x - assert 1\n"
        "1 failed, 2 passed in 1.0s\n"
    )
    d = mod.parse(sample)
    assert d["failed_ids"] == ["tests/a.py::test_x"], d["failed_ids"]
    assert d["error_ids"] == [], f"日志行被误记成收集错误：{d['error_ids']}"


def test_G10_c7b_excludes_known_flaky():
    """⑦b 判新增失败时必须排除已知偶发集，并单独报告命中数。"""
    body = _c7b_body()
    assert "known_flaky_ids" in body, "⑦b 未读取 known_flaky_ids"
    assert "base_failed - flaky" in body, "⑦b 未在新增失败里排除偶发集"
    assert "flaky_hit" in body, "⑦b 未单独报告偶发命中（排除必须可见，不能静默）"


def test_G5_no_pytest_asyncio_install_attempt():
    """不得靠往 backend/.venv 装包「修好」环境缺口（requirements.txt 明令禁止）。

    注意：此处只约束**脚本里不得出现装包命令**。
    已授权的唯一破例是 backend/.venv 装了 pytest-asyncio==1.5.0（见 G6）。
    """
    for name in ("scripts/r53_backend_tests_baseline.py", "scripts/r32_acceptance_check.py"):
        src = (HERE / name).read_text(encoding="utf-8")
        for bad in ("pip install pytest-asyncio", "uv pip install pytest-asyncio",
                    "uv add pytest-asyncio"):
            assert bad not in src, f"{name} 里出现装包命令：{bad}（违反只读约定）"


def test_G6_pytest_asyncio_is_present_in_backend_venv():
    """环境缺口不得静默回归：backend/.venv 必须能 import pytest_asyncio。

    背景：`pyproject.toml` 的 dev extras 声明了 pytest-asyncio>=0.23 且
    `asyncio_mode = "auto"`，但 venv 同步时没带 dev extras → 259 个失败块
    （约 83% 的 async 用例）根本没被执行，「核心功能未破坏」缺证据。
    经用户明确授权，已按 uv.lock 锁定的 1.5.0 装入 backend/.venv。
    本测试锁死该事实：若 venv 被重建而漏装，这里立刻红。
    """
    venv_py = HERE.parent / "backend" / ".venv" / "bin" / "python"
    if not venv_py.is_file():
        pytest.skip("本机无 backend/.venv（判据依赖 TSP 生产环境）")
    r = subprocess.run(
        [str(venv_py), "-c", "import pytest_asyncio, sys; sys.stdout.write(pytest_asyncio.__version__)"],
        capture_output=True, text=True, timeout=120,
    )
    assert r.returncode == 0, f"backend/.venv 缺 pytest_asyncio：{r.stderr[-300:]}"
    assert r.stdout.strip(), "未拿到 pytest-asyncio 版本"
