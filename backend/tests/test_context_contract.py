"""把「文档契约」纳入 CI: pytest 直接执行 scripts/check_context_contract.py。

为什么用 pytest 包装而不是改 ci.yml:
  仓库 CI 已经跑 `uv run pytest tests -q`; 把可执行契约挂进测试目录,
  它就自动成为门禁 —— 不需要新增 workflow, 也不会出现"配置了但没人跑"的
  死门禁 (本仓 ruff 就是前车之鉴: pyproject 里选了 BLE, CI 从未执行)。

被测对象 (scripts/context_contract_config.json):
  C1 root 预算          AGENTS.md 体积上限 + 不得逐行复制其他文档
  C2 单语言            同一文档不得携带两份同编号章节 (中英双份 → 删一份)
  C3 声明 ↔ 测试绑定    每条文档不变量必须有一个仍然包含其断言的测试
  C4 分层边界          策略/监控/回测/插件/指标/通用 API 层禁止直接 import
                        TickFlow SDK (白名单写在配置里, 带理由)
  C5 单一真源 + 棘轮    前端裸 fetch、档位词等历史违规不得恶化 (ceiling 记在配置)
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "scripts" / "check_context_contract.py"
CONFIG = REPO / "scripts" / "context_contract_config.json"


def _load_module():
    spec = importlib.util.spec_from_file_location("check_context_contract", SCRIPT)
    assert spec and spec.loader, f"cannot load {SCRIPT}"
    mod = importlib.util.module_from_spec(spec)
    # dataclasses resolve annotations through sys.modules[cls.__module__];
    # a spec-loaded module is not registered automatically, so register it.
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


ccc = _load_module()


def test_contract_script_and_config_exist() -> None:
    assert SCRIPT.exists(), SCRIPT
    assert CONFIG.exists(), CONFIG
    json.loads(CONFIG.read_text(encoding="utf-8"))


def test_every_claim_is_bound_to_a_live_test() -> None:
    """C3: 文档里写的不变量, 必须有测试兜底; 测试被删或断言被改 → 这里红。"""
    cfg = ccc.load_config()
    violations, bindings = ccc.check_bindings(cfg)
    assert bindings, "no bindings configured — the contract became empty prose"
    bad = [b for b in bindings if b.status != "ok"]
    assert not violations, (
        "unenforced documented invariants:\n"
        + "\n".join(f"  {v.check}: {v.message}" for v in violations)
    )
    assert not bad, f"bindings not ok: {[b.claim_id for b in bad]}"


def test_bound_tests_are_real_pytest_files() -> None:
    """绑定指向的文件必须真的是测试 (避免绑定到空壳/文档)。"""
    cfg = ccc.load_config()
    for b in cfg["bindings"]:
        path = REPO / b["test"]
        assert path.exists(), f"{b['id']} -> missing {b['test']}"
        text = path.read_text(encoding="utf-8", errors="replace")
        assert "def test_" in text or b["test"].endswith(".yml"), (
            f"{b['id']} bound to {b['test']} which has no test function"
        )


def test_layer_boundaries_hold() -> None:
    """C4: 领域层/回测/插件/指标/通用 API 不得直接依赖 vendor SDK。"""
    cfg = ccc.load_config()
    violations = ccc.check_boundaries(cfg)
    assert not violations, (
        "layer boundary violations:\n" + "\n".join(v.render() for v in violations)
    )


def test_ratchets_have_not_grown() -> None:
    """C5: 历史违规 (前端裸 fetch / 档位词) 只能减少不能增加。"""
    cfg = ccc.load_config()
    violations = ccc.check_single_source(cfg)
    assert not violations, "\n".join(v.render() for v in violations)


def test_root_instructions_stay_small() -> None:
    """C1: 根指令进入每个会话, 体积有上限且不得复制其他文档。"""
    cfg = ccc.load_config()
    violations = ccc.check_root_budget(cfg)
    assert not violations, "\n".join(v.render() for v in violations)


def test_generated_contract_doc_is_fresh() -> None:
    """docs/CONTEXT_CONTRACT.md 是生成物, 不允许手改后与代码脱节。"""
    doc = REPO / "docs" / "CONTEXT_CONTRACT.md"
    assert doc.exists(), "run: python3 scripts/check_context_contract.py --markdown > docs/CONTEXT_CONTRACT.md"
    _, bindings = ccc.check_bindings(ccc.load_config())
    for b in bindings:
        assert b.claim_id in doc.read_text(encoding="utf-8"), (
            f"{b.claim_id} missing from docs/CONTEXT_CONTRACT.md — regenerate"
        )


def test_prose_budget_has_not_regrown() -> None:
    """C6: 消融实证 5,253B ≈ 74,895B 同分, 散文超预算即回归。"""
    cfg = ccc.load_config()
    violations = ccc.check_prose_budget(cfg)
    assert not violations, "\n".join(v.render() for v in violations)


def test_cli_exit_code_is_a_usable_gate() -> None:
    """命令行退出码必须是 0/1, 这样任何 CI 都能直接用。"""
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), "--quiet"],
        capture_output=True, text=True, cwd=str(REPO),
    )
    assert proc.returncode in (0, 1), proc.stderr
    assert proc.returncode == 0, proc.stdout
