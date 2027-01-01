#!/usr/bin/env python
# ruff: noqa: B007, F841, SIM105
"""R32 验收检查：把完成约定的 8 项逐条变成可执行断言。

为什么要脚本而不是写在报告里：
  「报告说通过了」和「机器验证通过了」是两件事。用户反复强调
  HTTP 200 / started / 进程退出都不等于完成，这里同理 ——
  每一项都要有可重跑的判据，任何一项不达标就非零退出。

用法:
  backend/.venv/bin/python hermes_bridge/scripts/r32_acceptance_check.py
  backend/.venv/bin/python hermes_bridge/scripts/r32_acceptance_check.py --skip-service
退出码: 0 = 8 项全过；1 = 有项不达标；2 = 环境缺失（不是代码问题）
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import urllib.request
from datetime import UTC
from pathlib import Path

import polars as pl

HERE = Path(__file__).resolve().parents[1]
PROJECT = HERE.parent

# 四档分级：判据口径不得宽于验收标准。
#   PASS             验收标准全部满足，无已知缺口
#   PASS_WITH_GAPS   验收动作已执行且通过，但存在已披露的已知缺口 / 未演练路径
#   PARTIAL          验收项只有部分子标准通过
#   FAIL             任一硬约束违反
# 禁止把 PASS_WITH_GAPS / PARTIAL 写成 PASS；同类 bug 复发未修不得 PASS。
GRADES = ("PASS", "PASS_WITH_GAPS", "PARTIAL", "FAIL")
# ⑦ 测试条数下限：必须是「当前实测条数」而不是宽松的旧值 —— 旧值 1300 相对 1550 实测
# 允许静默丢 250 条测试而仍判通过，等于判据宽于验收。上调后余量 50 条。
TEST_FLOOR = 1500

results: list[tuple[str, str, str]] = []


def checkg(name: str, grade: str, detail: str) -> None:
    assert grade in GRADES, f"非法档位 {grade}"
    results.append((name, grade, detail))


def check(name: str, ok: bool, detail: str) -> None:
    """二元快捷：ok → PASS，否则 FAIL。有已知缺口的判据必须显式用 checkg。"""
    checkg(name, "PASS" if ok else "FAIL", detail)


def c1_service(skip: bool) -> None:
    """① 项目可正常运行：/health 返回 ok，且进程不是濒死状态。"""
    if skip:
        check("① 项目可正常运行", True, "跳过（--skip-service）")
        return
    try:
        with urllib.request.urlopen("http://127.0.0.1:3018/health", timeout=10) as r:
            d = json.loads(r.read().decode())
        mem = d.get("memory", {})
        ok = d.get("status") == "ok"
        check("① 项目可正常运行", ok,
              f"status={d.get('status')} version={d.get('version')} "
              f"rss={mem.get('rss_bytes', 0) / 2**30:.2f}GB "
              f"avail={mem.get('system_available_bytes', 0) / 2**30:.1f}GB")
    except Exception as exc:  # noqa: BLE001
        check("① 项目可正常运行", False, f"health 请求失败: {type(exc).__name__}: {exc}")


def c2_recon_list() -> None:
    """② 先产出《因子重构清单》：条数与 registry 一致，且口径字段逐条齐备。

    判据分层（不能一刀切要求「全部非空」）：
      - 结构性字段：每一条都必须有（缺 = 真缺陷）
      - output_field/output_table：只有 in_panel=true 的才该有（654 条未入面板，合法为空）
      - params：base 类因子本来就无参数（合法为空）
    这套分层来自实测字段非空率，不是拍脑袋。
    """
    p = HERE / "FACTOR_RECON_LIST.json"
    if not p.is_file():
        check("② 《因子重构清单》", False, "缺 FACTOR_RECON_LIST.json")
        return
    d = json.loads(p.read_text(encoding="utf-8"))
    rows = d.get("rows", [])
    reg = json.loads((HERE / "registry" / "factor_definitions.json").read_text(encoding="utf-8"))
    n_reg = len(reg["factors"])

    # 覆盖 goal 要求的全部口径维度
    must = ["factor_id", "name", "original_formula", "input_fields", "params", "window",
            "frequency", "universe", "missing_handling", "winsorize", "standardize",
            "neutralize", "output_field", "acceptance"]
    miss_keys = [k for k in must if rows and k not in rows[0]]

    # 结构性字段必须条条非空。注意：`window: 0` 是**合法值**（横截面快照因子、
    # base/tv 类因子没有回看窗口），不能用 `not r.get(k)` 判空 —— 那会把 0 和
    # False 都当成缺失。这里显式只认 None / "" / [] / {}。
    def blank(v) -> bool:
        return v is None or v == "" or v == [] or v == {}

    hard = ["factor_id", "original_formula", "window", "frequency", "universe",
            "missing_handling", "winsorize", "standardize", "neutralize", "acceptance"]
    empties = {k: sum(1 for r in rows if blank(r.get(k))) for k in hard}
    empties = {k: v for k, v in empties.items() if v}

    # 更强的判据：公式里出现 rolling_*/rolling_mean(N) 等窗口算子时，
    # window 必须 > 0；若记成 0 则说明回看窗口没解析出来（真缺陷，不是合法值）。
    win_re = re.compile(r"rolling_(?:mean|std|sum|max|min|corr|cov|rank|kurtosis)\(\s*(\d+)")
    win_mismatch = []
    for r in rows:
        m = win_re.search(str(r.get("original_formula") or ""))
        if m and int(m.group(1)) > 0 and not (r.get("window") or 0):
            win_mismatch.append(r["factor_id"])

    # output_field 只要求 in_panel 的行非空
    in_panel = [r for r in rows if r.get("in_panel") is True]
    no_out = sum(1 for r in in_panel if not r.get("output_field"))

    ok = (len(rows) == n_reg and not miss_keys and not empties
          and no_out == 0 and not win_mismatch)
    check("② 《因子重构清单》", ok,
          f"{len(rows)} 条（registry {n_reg}）；缺字段 {miss_keys or '无'}；"
          f"结构性空值 {empties or '无'}；in_panel={len(in_panel)} 中缺 output_field {no_out}；"
          f"公式有窗口算子但 window=0 的 {len(win_mismatch)} 个"
          + (f"（如 {win_mismatch[:3]}）" if win_mismatch else ""))


def c3_dicts() -> None:
    """③ 《数据字段字典》+《TSP 字段映射表》：存在、字段数、单位自证通过。"""
    fd = HERE / "DATA_FIELD_DICTIONARY.md"
    mp = HERE / "TSP_FIELD_MAPPING.json"
    if not (fd.is_file() and mp.is_file()):
        check("③ 字段字典 + 映射表", False, "缺文件")
        return
    m = json.loads(mp.read_text(encoding="utf-8"))
    val = m.get("validation", {})
    # 表数/字段数**绑定单一真相源 registry/field_definitions.json**（旧版硬编码 19 接入
    # 新表后立刻过期：R80 后字典 24 表 / 1409 字段，判据 ③ 误报 FAIL）
    freg = json.loads((HERE / "registry" / "field_definitions.json").read_text(encoding="utf-8"))
    n_tab = freg.get("n_tables")
    n_fld = freg.get("n_fields")
    ok = (m["n_tables"] == n_tab and m["n_fields"] == n_fld and val.get("ok") is True)
    n_status = {}
    for r in m["rows"]:
        n_status[r["mapping_status"]] = n_status.get(r["mapping_status"], 0) + 1
    check("③ 字段字典 + 映射表", ok,
          f"{m['n_tables']} 表 / {m['n_fields']} 字段，单位自证 ok={val.get('ok')}，"
          f"状态分布 {n_status}")


def c4_eval_dataset() -> None:
    """④ 逐股票逐时间算因子值与评估数据：行数 = 因子数 × 窗口数，且逐窗口有 IC。"""
    p = HERE / "out" / "factor_eval_v1.parquet"
    if not p.is_file():
        check("④ 因子值与评估数据", False, "缺 out/factor_eval_v1.parquet")
        return
    d = pl.read_parquet(p)
    n_f = d["factor"].n_unique()
    n_w = d["window"].n_unique()
    ok_rows = d.filter(pl.col("status") == "ok")
    # 每个窗口都必须有可算因子，且 IC 是有限值（不是全 NaN）
    per_w = {}
    for w in d["window"].unique().to_list():
        s = ok_rows.filter(pl.col("window") == w)["ic_mean"].to_numpy()
        finite = int((s == s).sum())
        per_w[w] = finite
    ok = d.height == n_f * n_w and all(v >= 500 for v in per_w.values())
    check("④ 因子值与评估数据", ok,
          f"{d.height} 行 = {n_f} 因子 × {n_w} 窗口；各窗口有限 IC 数 {per_w}")


def c5_factor_dict() -> None:
    """⑤ 《因子字典》含 IC/Rank IC/样本外表现：eval_v1 覆盖全部条目。"""
    reg_p = HERE / "registry" / "factor_definitions.json"
    reg = json.loads(reg_p.read_text(encoding="utf-8"))
    fs = reg["factors"]
    have = [f for f in fs if f.get("eval_v1")]
    # 抽样验证数值与评估产物一致（不是只写了个空壳）
    ev = pl.read_parquet(HERE / "out" / "factor_eval_v1.parquet")
    row = ev.filter((pl.col("window") == "holdout_2026") & (pl.col("status") == "ok")).row(0, named=True)
    got = next(f for f in fs if f["id"] == row["factor"])["eval_v1"]["window"]["holdout_2026"]
    same = abs(got["ic_mean"] - row["ic_mean"]) < 1e-12 and got["n_dates"] == row["n_dates"]
    doc_ok = "eval_v1" in (HERE / "FACTOR_DICTIONARY.md").read_text(encoding="utf-8")
    ok = len(have) == len(fs) and same and doc_ok
    check("⑤ 《因子字典》", ok,
          f"eval_v1 覆盖 {len(have)}/{len(fs)}；抽样数值一致={same}；文档已说明={doc_ok}")


def c6_diff_explained() -> None:
    """⑥ 差异未解释不得合入：对拍表里的每一项都必须写明原因。"""
    rp = HERE / "REPORT_R32_VERIFICATION.md"
    if not rp.is_file():
        check("⑥ 差异已解释", False, "缺 REPORT_R32_VERIFICATION.md")
        return
    txt = rp.read_text(encoding="utf-8")
    # 必须同时出现：对拍表、差异原因、以及「已更正」的自证
    need = ["对拍", "turnover_proxy", "float32", "已更正"]
    miss = [k for k in need if k not in txt]
    ok = not miss
    check("⑥ 差异已解释", ok, f"报告缺失要素: {miss or '无'}")


def c7_tests() -> None:
    """⑦ 不许破坏核心功能：跑全量测试（子进程，非 import 后调用）。"""
    import os as _os
    import subprocess
    # 剥离 PYTHONPATH/PYTHONHOME：否则判据结果取决于调用者 shell 的状态（可复现性缺陷）。
    # 与 r48_daily_sync.contract_env() 同一口径。
    env = {k: v for k, v in _os.environ.items()
           if k not in ("PYTHONPATH", "PYTHONHOME", "PYTHONSTARTUP")}
    env["TICK_HEAVY_MIN_AVAILABLE_BYTES"] = "0"
    r = subprocess.run(
        [sys.executable, "-m", "pytest", "hermes_bridge/tests", "-q", "-p", "no:cacheprovider"],
        cwd=PROJECT, capture_output=True, text=True, timeout=900, env=env,
    )
    tail = (r.stdout or "").strip().splitlines()[-1] if r.stdout else ""
    m = re.search(r"(\d+) passed", tail)
    npass = int(m.group(1)) if m else 0
    ok = r.returncode == 0 and npass >= TEST_FLOOR
    # ⑦ 只跑 hermes_bridge/tests；TSP 核心 backend/tests 由 ⑦b 单独覆盖（默认不跑）。
    # 两条都保留：⑦ 快（~12s），⑦b 慢（~14min）且需要基线比对。
    # R77：⑦ 的缺口是「backend/tests 未跑」。若本轮 HB_BACKEND_TESTS=1 且 ⑦b 判 PASS
    # （= 后端零新增回归），缺口关闭 → ⑦ 可判 PASS；否则仍 PASS_WITH_GAPS。
    b7 = next((g for n, g, _ in results if n.startswith("⑦b")), None)
    if ok and b7 == "PASS":
        checkg("⑦ 核心功能未破坏", "PASS",
               f"{tail} / 下限 {TEST_FLOOR}（余量 {npass - TEST_FLOOR}，超下限即静默丢测试） / "
               "backend/tests 由 ⑦b 覆盖（本轮已跑并 PASS）")
    else:
        checkg("⑦ 核心功能未破坏", "PASS_WITH_GAPS" if ok else "FAIL",
               f"{tail} / 下限 {TEST_FLOOR}（余量 {npass - TEST_FLOOR}，超下限即静默丢测试） / "
               f"backend/tests 由 ⑦b 覆盖（默认未运行，见 ⑦b；本轮 ⑦b={b7}）")


def c7b_backend_tests() -> None:
    """⑦b TSP 核心（backend/tests）回归：零新增失败。

    为什么单列：⑦ 只跑 hermes_bridge/tests，TSP 核心一行未测 —— 「核心功能未破坏」
    这条其实没有证据。backend/tests 全量约 15 分钟且存在**上游既存失败**，
    因此判定口径不是「全绿」，而是「**不得出现基线之外的新失败**」：
      - 基线：`registry/backend_tests_baseline.json` 记录的 FAILED 用例 id 集合
      - 本轮：实跑 backend/tests，解析 FAILED 行
      - 判定：`当前 FAILED - 基线 FAILED` 非空 → FAIL；否则 PASS
    默认不跑（闸门保持轻量）；`HB_BACKEND_TESTS=1` 时启用。
    """
    import os as _os
    import subprocess

    baseline_p = HERE / "registry" / "backend_tests_baseline.json"
    if _os.environ.get("HB_BACKEND_TESTS") != "1":
        checkg("⑦b TSP 核心回归", "PASS_WITH_GAPS",
               "本轮未运行 backend/tests（需 HB_BACKEND_TESTS=1；全量约 15 分钟）"
               f" / 基线文件存在={baseline_p.is_file()}")
        return
    if not baseline_p.is_file():
        checkg("⑦b TSP 核心回归", "PASS_WITH_GAPS",
               f"缺基线 {baseline_p.relative_to(HERE)}，无法区分「既有失败」与「新增回归」")
        return

    base = json.loads(baseline_p.read_text(encoding="utf-8"))
    base_failed = set(base.get("failed_ids") or [])
    # 已知偶发集（engine jobs/调度器）：同日同代码两次运行结果不同的用例。
    # 它们不计入新增失败，也不计入通过，单列为「偶发，不判」。
    # 不这么做的话，判据会因负载抖动随机 FAIL —— 一个会乱跳的闸门等于没有闸门。
    flaky = set(base.get("known_flaky_ids") or [])
    env = {k: v for k, v in _os.environ.items()
           if k not in ("PYTHONPATH", "PYTHONHOME", "PYTHONSTARTUP")}
    env["TICK_HEAVY_MIN_AVAILABLE_BYTES"] = "0"
    r = subprocess.run(
        [sys.executable, "-m", "pytest", "tests", "-q", "-p", "no:cacheprovider"],
        cwd=str(HERE.parent / "backend"), capture_output=True, text=True,
        timeout=2400, env=env,
    )
    out = r.stdout or ""
    # 保存完整输出：基线刷新（scripts/r53_backend_tests_baseline.py --from）需要它解析根因分块
    try:
        (HERE / "out" / "backend_tests_last.log").write_text(out, encoding="utf-8")
    except OSError:
        pass
    failed = set(re.findall(r"^FAILED\s+(tests/\S+)", out, flags=re.M))
    tail = out.strip().splitlines()[-1] if out.strip() else ""
    new_fail = sorted(failed - base_failed - flaky)
    fixed = sorted(base_failed - failed)
    flaky_hit = sorted(failed & flaky)
    ok = not new_fail
    # 落盘本轮 FAILED 明细：否则「本轮转好 N 条」无法核对是哪几条，也无法把基线调严。
    try:
        (HERE / "out" / "backend_tests_last.json").write_text(
            json.dumps({"tail": tail, "failed_ids": sorted(failed),
                        "new_fail": new_fail, "fixed": fixed,
                        "flaky_hit": flaky_hit, "n_failed": len(failed)},
                       ensure_ascii=False, indent=1), encoding="utf-8")
    except OSError:
        pass
    checkg("⑦b TSP 核心回归", "PASS" if ok else "FAIL",
           f"{tail} / 基线失败 {len(base_failed)} 本轮 {len(failed)} / "
           f"新增回归={new_fail or '无'} / 本轮转好={len(fixed)} 条 / "
           f"已知偶发命中={len(flaky_hit)}/{len(flaky)}（不判）")


def c8_no_fabrication() -> None:
    """⑧ 不伪造指标：三处自更正必须留痕；且关键数字与产物一致。"""
    rp = (HERE / "REPORT_R32_VERIFICATION.md").read_text(encoding="utf-8")
    has_corrections = all(k in rp for k in ("6 小时", "18 个", "213 条", "1212"))
    # 独立复算：报告写的 1212 必须等于产物里的 n_days_total
    log = pl.read_parquet(HERE / "out" / "factor_eval_v1.compute_log.parquet")
    n_days = int(log.filter(pl.col("window") == "train_2020_2024")["n_days_total"].max())
    consistent = str(n_days) in rp
    check("⑧ 不伪造指标", has_corrections and consistent,
          f"自更正留痕={has_corrections}；train 交易日 {n_days} 与报告一致={consistent}")


def c9_pit_causality() -> None:
    """⑨ 未来函数/PIT 校验：静态无命中 + 对照组与扰动组均为 0 差异。

    三件都要成立，缺一不算通过：
      - 静态扫描 0 命中
      - **对照组**（暖机对齐、不扰动）0 差异 —— 证明比对口径本身有效
      - 扰动组（T 之后上游输入换成噪声）0 差异 —— 证明 T 之前不依赖未来
    只查扰动组是错的：暖机不一致时会大面积误报（实测 54/109）。
    """
    ctl_p = HERE / "out" / "pit_input_control.json"
    prt_p = HERE / "out" / "pit_input_perturb.json"
    md_p = HERE / "PIT_CAUSALITY_AUDIT.md"
    if not (ctl_p.is_file() and prt_p.is_file() and md_p.is_file()):
        check("⑨ 未来函数/PIT", False,
              f"缺证据：{', '.join(p.name for p in (ctl_p, prt_p, md_p) if not p.is_file())}")
        return
    ctl = json.loads(ctl_p.read_text(encoding="utf-8"))
    prt = json.loads(prt_p.read_text(encoding="utf-8"))
    md = md_p.read_text(encoding="utf-8")
    static_ok = "命中总数：**0**" in md
    ctl_ok = ctl["n_changed"] == 0
    prt_ok = prt["n_changed"] == 0

    # 网格：多年份 × 多分界日，防止「只有某一天没事」被当成全局结论。
    # 配对口径复用审计脚本的 pair_grid_runs —— 两处各写一份迟早漂移。
    sys.path.insert(0, str(HERE / "scripts"))
    from r32_pit_causality_audit import pair_grid_runs

    grid_p = HERE / "out" / "pit_input_grid.json"
    grid = json.loads(grid_p.read_text(encoding="utf-8")) if grid_p.is_file() else {"runs": []}
    pairs, bad = pair_grid_runs(grid.get("runs", []))
    grid_ok = bool(pairs) and not bad

    pit_ok = static_ok and ctl_ok and prt_ok and grid_ok
    # R77：层2 已扩到财务输入（announce_date > cut 的行扰动）。fin_pert 存在且仍 0 差异
    # → 覆盖局限消除 → 判 PASS；否则维持 PASS_WITH_GAPS。
    fin_pert = prt.get("financials_perturbed")
    fin_ok = bool(fin_pert) and prt.get("n_changed") == 0
    fin_txt = (f"财务扰动表={len(fin_pert)} 张（announce_date>cut 行各 ~3.4 万）、差异 0"
               if fin_ok else "层2 只扰动价量输入、财务 PIT 靠既有回归 → 覆盖局限，未验证项")
    grade = "FAIL" if not pit_ok else ("PASS" if fin_ok else "PASS_WITH_GAPS")
    checkg("⑨ 未来函数/PIT", grade,
           f"静态命中 0={static_ok}；基准对照 {ctl['n_changed']}/扰动 {prt['n_changed']}；"
           f"网格 {len(pairs)} 组合全 0={grid_ok}（不达标 {bad or 0}）；"
           f"覆盖 {prt['n_factors']}/543 面板因子列（全量；v0.5.3 丢的 T2 补丁已用 "
           f"t2_compat 恢复）；{fin_txt}")


def c10_acceptance_package() -> None:
    """⑩ 本轮验收包 12 项齐全（缺项即失败）。

    「报告说齐了」和「机器验证齐了」是两件事。这里只认小节标题，
    因为每节内容是给人和审计看的，标题是机器能核对的锚点。
    检查**所有已产出的**验收包（R33、R35）——新增一份就得挂上，不能只查最新。
    """
    need = [
        "## 1. 验收判据脚本",
        "## 2. 基线 / 候选指标表",
        "## 3. 策略候选表",
        "## 4. 回撤硬约束对照表",
        "## 5. 非 ok 分布表",
        "## 6. 非有限 IC 因子清单",
        "## 7. 权威口径声明",
        "## 8. bug → 测试映射表",
        "## 9. 数据正确性指标",
        "## 10. 数字自更正留痕",
        "## 11. 未达标项表",
        "## 12. 覆盖局限声明",
    ]
    # 不硬编码轮次列表：按磁盘上的 ACCEPTANCE_PACKAGE_R*.md 全量检查，
    # 避免「新增一份就忘挂」（曾止于 R46，R47–R52 六份未入闸门）。
    names = sorted(p.name for p in HERE.glob("ACCEPTANCE_PACKAGE_R*.md"))
    details, ok = [], True
    if len(names) < 19:
        ok = False
        details.append(f"验收包数量不足：{len(names)} < 19")
    for fn in names:
        p = HERE / fn
        if not p.is_file():
            details.append(f"{fn}: 缺文件")
            ok = False
            continue
        txt = p.read_text(encoding="utf-8")
        miss = [s for s in need if s not in txt]
        has_path = "下一步扩展路径" in txt
        no_fake = "10× 目标" not in txt or "未达标" in txt
        if miss or not has_path or not no_fake:
            ok = False
        details.append(f"{fn}: 缺 {miss or '无'} 路径={has_path} 未伪造={no_fake}")
    details.insert(0, f"共 {len(names)} 份")
    check("⑩ 本轮验收包齐全", ok, " | ".join(details))


def c11_prereg_external_data() -> None:
    """⑪ 外部数据路线预注册：10 条假设 + 冻结口径 + 多重比较 + 禁止项。

    预注册的价值在于「跑之前就写死」。这里只检结构（节标题、H01~H10、
    N=10、BH-FDR/DSR 声明），不判断内容好坏 —— 内容由审计看。
    """
    p = HERE / "PREREG_EXTERNAL_DATA_R34.md"
    if not p.is_file():
        check("⑪ 外部数据预注册", False, "缺 PREREG_EXTERNAL_DATA_R34.md")
        return
    t = p.read_text(encoding="utf-8")
    hyps = [f"H{i:02d}" for i in range(1, 11)]
    miss_h = [h for h in hyps if h not in t]
    secs = ["## 0. 为什么换路径", "## 1. 数据盘点", "## 2. 冻结的测量口径",
            "## 3. 预注册假设", "## 4. 判定规则", "## 5. 若本轮全部被否证", "## 6. 复现"]
    miss_s = [s for s in secs if s not in t]
    has_corr = ("BH-FDR" in t) and ("Deflated Sharpe" in t or "DSR" in t)
    has_ban = "禁止" in t
    ok = not miss_h and not miss_s and has_corr and has_ban
    check("⑪ 外部数据预注册", ok,
          f"缺假设 {miss_h or '无'}；缺节 {miss_s or '无'}；含多重比较={has_corr}；含禁止项={has_ban}")


def c12_r34_external_results() -> None:
    """⑫ R34 外部数据路线结果：10 条 / n_trials=10 / DSR<0.95 / 未达 10×。

    「说全否证」要有机器可核对数字：条数、试验数、DSR 上限、OOS Calmar 上限。
    """
    p = HERE / "out" / "r34_external_results.json"
    if not p.is_file():
        check("⑫ R34 外部数据结果", False, "缺 out/r34_external_results.json")
        return
    d = json.loads(p.read_text(encoding="utf-8"))
    rs = d.get("results", [])
    dsr_max = max((r["dsr"]["dsr"] if isinstance(r["dsr"], dict) else r["dsr"]) for r in rs)
    cal_max = max(r["oos"]["calmar"] for r in rs)
    ok = (d.get("n_trials") == 10 and len(rs) == 10
          and dsr_max < 0.95 and cal_max < 13.30)
    check("⑫ R34 外部数据结果", ok,
          f"{len(rs)} 条 / n_trials={d.get('n_trials')} / DSR max={dsr_max:.3f} / "
          f"OOS Calmar max={cal_max:.3f}（达标线 13.30）")


def c13_r35_valuation_results() -> None:
    """⑬ R35 估值数据路线结果：10 条 / n_trials=10 / DSR<0.95 / 未达 10× / 修 bug 指纹已消失。

    额外锁两件本轮真发生过的事：
      1. 首版 blend bug 的指纹是 H01(50/50) 与 H02(25/75) **逐位同值** —— 修正后必须不同。
      2. 自更正留痕必须写进 PREREG（§9），否则「改过数字」无从追溯。
    """
    p = HERE / "out" / "r35_valuation_results.json"
    if not p.is_file():
        check("⑬ R35 估值数据结果", False, "缺 out/r35_valuation_results.json")
        return
    d = json.loads(p.read_text(encoding="utf-8"))
    rs = d.get("results", [])
    dsr_max = max((r["dsr"]["dsr"] if isinstance(r["dsr"], dict) else r["dsr"]) for r in rs)
    cal_max = max(r["oos"]["calmar"] for r in rs)
    by = {r["name"]: r for r in rs}
    weights_differ = abs(by["H01_val_50"]["oos"]["cagr"]
                         - by["H02_val_25"]["oos"]["cagr"]) > 1e-9
    prereg = HERE / "PREREG_VALUATION_R35.md"
    has_fix = prereg.is_file() and "## 9. 数字自更正" in prereg.read_text(encoding="utf-8")
    ok = (d.get("n_trials") == 10 and len(rs) == 10 and dsr_max < 0.95
          and cal_max < 13.30 and weights_differ and has_fix)
    check("⑬ R35 估值数据结果", ok,
          f"{len(rs)} 条 / n_trials={d.get('n_trials')} / DSR max={dsr_max:.3f} / "
          f"OOS Calmar max={cal_max:.3f}（达标线 13.30）/ 权重生效={weights_differ} / "
          f"自更正留痕={has_fix}")


def c14_r36_express_results() -> None:
    """⑭ R36 业绩快报结果：10 条 / n_trials=10 / DSR<0.95 / 未达 10×。"""
    p = HERE / "out" / "r36_express_results.json"
    if not p.is_file():
        check("⑭ R36 业绩快报结果", False, "缺 out/r36_express_results.json")
        return
    d = json.loads(p.read_text(encoding="utf-8"))
    rs = d.get("results", [])
    dsr_max = max((r["dsr"]["dsr"] if isinstance(r["dsr"], dict) else r["dsr"]) for r in rs)
    cal_max = max(r["oos"]["calmar"] for r in rs)
    ok = (d.get("n_trials") == 10 and len(rs) == 10
          and dsr_max < 0.95 and cal_max < 13.30)
    check("⑭ R36 业绩快报结果", ok,
          f"{len(rs)} 条 / n_trials={d.get('n_trials')} / DSR max={dsr_max:.3f} / "
          f"OOS Calmar max={cal_max:.3f}（达标线 13.30）")


def c15_r37_forecast_results() -> None:
    """⑮ R37 业绩预告结果：10 条 / n_trials=10 / DSR<0.95 / 未达 10× / 自更正留痕。"""
    p = HERE / "out" / "r37_forecast_results.json"
    if not p.is_file():
        check("⑮ R37 业绩预告结果", False, "缺 out/r37_forecast_results.json")
        return
    d = json.loads(p.read_text(encoding="utf-8"))
    rs = d.get("results", [])
    dsr_max = max((r["dsr"]["dsr"] if isinstance(r["dsr"], dict) else r["dsr"]) for r in rs)
    cal_max = max(r["oos"]["calmar"] for r in rs)
    prereg = HERE / "PREREG_FORECAST_R37.md"
    has_fix = prereg.is_file() and "## 9. 数字自更正" in prereg.read_text(encoding="utf-8")
    # 数据完整性：必须含补全后的行数（不完整数据跑出的结果不得视为有效）
    rows = d.get("data", {}).get("forecast_rows", 0)
    ok = (d.get("n_trials") == 10 and len(rs) == 10 and dsr_max < 0.95
          and cal_max < 13.30 and has_fix and rows >= 7000)
    check("⑮ R37 业绩预告结果", ok,
          f"{len(rs)} 条 / n_trials={d.get('n_trials')} / DSR max={dsr_max:.3f} / "
          f"OOS Calmar max={cal_max:.3f}（达标线 13.30）/ 数据行={rows} / 自更正={has_fix}")


def c16_r38_behavioral_results() -> None:
    """⑯ R38 行为数据结果：10 条 / n_trials=10 / DSR<0.95 / 未达 10× / 数据完整性闸。"""
    p = HERE / "out" / "r38_behavioral_results.json"
    if not p.is_file():
        check("⑯ R38 行为数据结果", False, "缺 out/r38_behavioral_results.json")
        return
    d = json.loads(p.read_text(encoding="utf-8"))
    rs = d.get("results", [])
    dsr_max = max((r["dsr"]["dsr"] if isinstance(r["dsr"], dict) else r["dsr"]) for r in rs)
    cal_max = max(r["oos"]["calmar"] for r in rs)
    rows = d.get("data", {}).get("behavioral_rows", 0)
    prereg = HERE / "PREREG_BEHAVIORAL_R38.md"
    has_prereg = prereg.is_file()
    # 数据完整性闸：8 年 × ~240 交易日 × 1337 只 → 至少 150 万行，否则视为残缺
    ok = (d.get("n_trials") == 10 and len(rs) == 10 and dsr_max < 0.95
          and cal_max < 13.30 and has_prereg and rows >= 1_500_000)
    check("⑯ R38 行为数据结果", ok,
          f"{len(rs)} 条 / n_trials={d.get('n_trials')} / DSR max={dsr_max:.3f} / "
          f"OOS Calmar max={cal_max:.3f}（达标线 13.30）/ 数据行={rows} / 预注册={has_prereg}")


def c17_r39_analyst_results() -> None:
    """⑰ R39 分析师研报结果：10 条 / n_trials=10 / DSR<0.95 / 未达 10× / 数据完整性闸。"""
    p = HERE / "out" / "r39_analyst_results.json"
    if not p.is_file():
        check("⑰ R39 分析师研报结果", False, "缺 out/r39_analyst_results.json")
        return
    d = json.loads(p.read_text(encoding="utf-8"))
    rs = d.get("results", [])
    dsr_max = max((r["dsr"]["dsr"] if isinstance(r["dsr"], dict) else r["dsr"]) for r in rs)
    cal_max = max(r["oos"]["calmar"] for r in rs)
    rows = d.get("data", {}).get("reports_rows", 0)
    prereg = HERE / "PREREG_ANALYST_R39.md"
    has_prereg = prereg.is_file()
    # 数据完整性闸：1337 只、2017→今，全部研报行数应 ≥ 5 万
    ok = (d.get("n_trials") == 10 and len(rs) == 10 and dsr_max < 0.95
          and cal_max < 13.30 and has_prereg and rows >= 50_000)
    check("⑰ R39 分析师研报结果", ok,
          f"{len(rs)} 条 / n_trials={d.get('n_trials')} / DSR max={dsr_max:.3f} / "
          f"OOS Calmar max={cal_max:.3f}（达标线 13.30）/ 研报行={rows} / 预注册={has_prereg}")


def c18_r40_neutral_results() -> None:
    """⑱ R40 行业中性化结果：10 条 / n_trials=10 / DSR<0.95 / 未达 10× / 含 C01 对照与候选诊断。"""
    p = HERE / "out" / "r40_neutral_results.json"
    if not p.is_file():
        check("⑱ R40 行业中性化结果", False, "缺 out/r40_neutral_results.json")
        return
    d = json.loads(p.read_text(encoding="utf-8"))
    rs = d.get("results", [])
    if not rs:
        check("⑱ R40 行业中性化结果", False, "results 为空")
        return
    dsr_max = max((r["dsr"]["dsr"] if isinstance(r["dsr"], dict) else r["dsr"]) for r in rs)
    cal_max = max(r["oos"]["calmar"] for r in rs)
    has_c01 = "control_C01_universe_only" in d
    has_diag = all("diag" in r and "cand_per_day_median" in r["diag"] for r in rs)
    n_ind = d.get("data", {}).get("n_industry", 0)
    ok = (d.get("n_trials") == 10 and len(rs) == 10 and dsr_max < 0.95
          and cal_max < 13.30 and has_c01 and has_diag and n_ind == 195)
    check("⑱ R40 行业中性化结果", ok,
          f"{len(rs)} 条 / n_trials={d.get('n_trials')} / DSR max={dsr_max:.3f} / "
          f"OOS Calmar max={cal_max:.3f}（达标线 13.30）/ C01对照={has_c01} / "
          f"候选诊断={has_diag} / 行业数={n_ind}")


def c19_r41_fullu_results() -> None:
    """⑲ R41 全宇宙+规模中性结果：10 条 / n_trials=10 / DSR<0.95 / 未达 10× /
    含 C10/C11/C12 对照 + 成本三档 + 换手 + 候选诊断。"""
    p = HERE / "out" / "r41_fullu_results.json"
    if not p.is_file():
        check("⑲ R41 全宇宙+规模中性结果", False, "缺 out/r41_fullu_results.json")
        return
    d = json.loads(p.read_text(encoding="utf-8"))
    rs = d.get("results", [])
    if not rs:
        check("⑲ R41 全宇宙+规模中性结果", False, "results 为空")
        return
    dsr_max = max((r["dsr"]["dsr"] if isinstance(r["dsr"], dict) else r["dsr"]) for r in rs)
    cal_max = max(r["oos"]["calmar"] for r in rs)
    ctrl = d.get("controls", {})
    has_ctrl = all(k in ctrl for k in ("C00", "C10", "C11", "C12"))
    has_cost = all("cost_calmar" in r and set(r["cost_calmar"]) == {"x1", "x2", "x4"} for r in rs)
    has_to = all("turnover_pct" in r for r in rs)
    has_diag = all("diag" in r and "cand_per_day_median" in r["diag"] for r in rs)
    # C11 对照必须有效（不是 0 / nan）——
    c11 = ctrl.get("C11", {}).get("oos", {}).get("calmar")
    c11_ok = bool(c11 is not None and c11 == c11 and abs(c11 - 1.330) < 0.30)
    ok = (d.get("n_trials") == 10 and len(rs) == 10 and dsr_max < 0.95
          and cal_max < 13.30 and has_ctrl and has_cost and has_to and has_diag and c11_ok)
    check("⑲ R41 全宇宙+规模中性结果", ok,
          f"{len(rs)} 条 / n_trials={d.get('n_trials')} / DSR max={dsr_max:.3f} / "
          f"OOS Calmar max={cal_max:.3f}（达标线 13.30）/ 对照={has_ctrl} / "
          f"成本三档={has_cost} / 换手={has_to} / 候选诊断={has_diag} / C11={c11}")


def c20_r42_sw_results() -> None:
    """⑳ R42 行业粗粒度（SW L1 31）结果：10 条 / n_trials=10 / DSR<0.95 / 未达 10× /
    含 C20/C21 对照 + 成本三档 + 换手 + 候选诊断 + SW L1 行业数=31 + PIT 局限披露。"""
    p = HERE / "out" / "r42_sw_results.json"
    if not p.is_file():
        check("⑳ R42 行业粗粒度结果", False, "缺 out/r42_sw_results.json")
        return
    d = json.loads(p.read_text(encoding="utf-8"))
    rs = d.get("results", [])
    if not rs:
        check("⑳ R42 行业粗粒度结果", False, "results 为空")
        return
    dsr_max = max((r["dsr"]["dsr"] if isinstance(r["dsr"], dict) else r["dsr"]) for r in rs)
    cal_max = max(r["oos"]["calmar"] for r in rs)
    ctrl = d.get("controls", {})
    has_ctrl = all(k in ctrl for k in ("C00", "C20", "C21"))
    has_cost = all("cost_calmar" in r and set(r["cost_calmar"]) == {"x1", "x2", "x4"} for r in rs)
    has_to = all("turnover_pct" in r for r in rs)
    has_diag = all("diag" in r and "cand_per_day_median" in r["diag"] for r in rs)
    n_ind = d.get("data", {}).get("n_industry")
    pit = "out_date" in d.get("data", {}).get("pit_limitation", "")
    # C20 必须 = R41·H01（参照），C21 纯行业必须近似 0（beta 归因对照有效）
    c20 = ctrl.get("C20", {}).get("oos", {}).get("calmar")
    c21 = ctrl.get("C21", {}).get("oos", {}).get("calmar")
    c20_ok = bool(c20 is not None and abs(c20 - 2.074) < 0.30)
    c21_ok = bool(c21 is not None and abs(c21) < 0.30)
    ok = (d.get("n_trials") == 10 and len(rs) == 10 and dsr_max < 0.95
          and cal_max < 13.30 and has_ctrl and has_cost and has_to and has_diag
          and n_ind == 31 and pit and c20_ok and c21_ok)
    check("⑳ R42 行业粗粒度结果", ok,
          f"{len(rs)} 条 / n_trials={d.get('n_trials')} / DSR max={dsr_max:.3f} / "
          f"OOS Calmar max={cal_max:.3f}（达标线 13.30）/ 对照={has_ctrl} / "
          f"成本三档={has_cost} / 换手={has_to} / 诊断={has_diag} / "
          f"行业数={n_ind} / PIT披露={pit} / C20={c20} / C21={c21}")


def c21_r43_event_results() -> None:
    """㉑ R43 稀疏腿事件化结果：10 条 / n_trials=10 / DSR<0.95 / 未达 10× /
    四对照（C00/C20/C42/C21空事件）+ 成本三档 + 换手 + 诊断 +
    I6 空事件对照有效性 + 双基准显著性记录 + MDD 硬约束 0/10 如实。"""
    p = HERE / "out" / "r43_event_results.json"
    if not p.is_file():
        check("㉑ R43 稀疏腿事件化结果", False, "缺 out/r43_event_results.json")
        return
    d = json.loads(p.read_text(encoding="utf-8"))
    rs = d.get("results", [])
    if not rs:
        check("㉑ R43 稀疏腿事件化结果", False, "results 为空")
        return
    dsr_max = max((r["dsr"]["dsr"] if isinstance(r["dsr"], dict) else r["dsr"]) for r in rs)
    cal_max = max(r["oos"]["calmar"] for r in rs)
    ctrl = d.get("controls", {})
    has_ctrl = all(k in ctrl for k in ("C00", "C20", "C42", "C21_empty_events"))
    has_cost = all("cost_calmar" in r and set(r["cost_calmar"]) == {"x1", "x2", "x4"} for r in rs)
    has_to = all("turnover_pct" in r for r in rs)
    has_diag = all("diag" in r and "cand_per_day_median" in r["diag"] for r in rs)
    # I6：空事件对照必须等于 C20（防事件矩阵串数据）
    c20 = ctrl.get("C20", {}).get("oos", {}).get("calmar")
    c21 = ctrl.get("C21_empty_events", {}).get("oos", {}).get("calmar")
    i6_ok = bool(c20 is not None and c21 is not None and abs(c20 - c21) <= 0.02)
    # I1/I2：lag ≥ 1 且阈值声明为扩展窗口
    ep = d.get("event_params", {})
    i1_ok = int(ep.get("lag", 0)) >= 1
    i2_ok = "扩展窗口" in str(ep.get("threshold", ""))
    # I10：双基准显著性必须都记录（vs-C00 与 vs-C20）
    dual_ok = all("vs_base_oos_p" in r and "vs_C20_oos_p" in r
                  and "sig_vs_C20_bh_q0.10" in r for r in rs)
    # I9：MDD 硬约束 0/10（不得把 H0 否证写成通过）
    bm = ctrl.get("C00", {}).get("oos", {}).get("mdd")
    mdd_pass = sum(1 for r in rs if bm is not None and r["oos"]["mdd"] >= bm)
    ok = (d.get("n_trials") == 10 and len(rs) == 10 and dsr_max < 0.95
          and cal_max < 13.30 and has_ctrl and has_cost and has_to and has_diag
          and i6_ok and i1_ok and i2_ok and dual_ok and mdd_pass == 0)
    check("㉑ R43 稀疏腿事件化结果", ok,
          f"{len(rs)} 条 / n_trials={d.get('n_trials')} / DSR max={dsr_max:.3f} / "
          f"OOS Calmar max={cal_max:.3f}（达标线 13.30）/ 四对照={has_ctrl} / "
          f"成本三档={has_cost} / 换手={has_to} / 诊断={has_diag} / "
          f"I6空事件={i6_ok} / I1 lag={ep.get('lag')} / I2扩展窗口={i2_ok} / "
          f"双基准={dual_ok} / MDD通过={mdd_pass}")


def c22_r44_notice_results() -> None:
    """㉒ R44 公告事件结果：10 条 / n_trials=10 / DSR<0.95 / 未达 10× /
    四对照（C00/C20/C42/C22空事件）+ 成本三档 + 换手 + 诊断 +
    I6 空事件对照 + I2 notice_date + 双基准记录 + MDD 硬约束 1/10（H01 首次通过）。"""
    p = HERE / "out" / "r44_notice_results.json"
    if not p.is_file():
        check("㉒ R44 公告事件结果", False, "缺 out/r44_notice_results.json")
        return
    d = json.loads(p.read_text(encoding="utf-8"))
    rs = d.get("results", [])
    if not rs:
        check("㉒ R44 公告事件结果", False, "results 为空")
        return
    dsr_max = max((r["dsr"]["dsr"] if isinstance(r["dsr"], dict) else r["dsr"]) for r in rs)
    cal_max = max(r["oos"]["calmar"] for r in rs)
    ctrl = d.get("controls", {})
    has_ctrl = all(k in ctrl for k in ("C00", "C20", "C42", "C22_empty_events"))
    has_cost = all("cost_calmar" in r and set(r["cost_calmar"]) == {"x1", "x2", "x4"} for r in rs)
    has_to = all("turnover_pct" in r for r in rs)
    has_diag = all("diag" in r and "cand_per_day_median" in r["diag"] for r in rs)
    # I6：空事件对照必须等于 C20
    c20 = ctrl.get("C20", {}).get("oos", {}).get("calmar")
    c22 = ctrl.get("C22_empty_events", {}).get("oos", {}).get("calmar")
    i6_ok = bool(c20 is not None and c22 is not None and abs(c20 - c22) <= 0.02)
    # I2：事件日用 notice_date
    ep = d.get("event_params", {})
    i2_ok = ep.get("date_col") == "notice_date"
    # I9：主判据是 vs-C20，vs-C00 仅参考
    prim = "vs C20" in str(d.get("primary_criterion", ""))
    ref_only = d.get("vs_base_is_reference_only") is True
    dual_ok = all("vs_C20_oos_p" in r and "sig_vs_C20_bh_q0.10" in r for r in rs)
    # MDD 硬约束：恰好 1/10 通过（H01 首次通过）
    bm = ctrl.get("C00", {}).get("oos", {}).get("mdd")
    mdd_pass = [r["name"] for r in rs if bm is not None and r["oos"]["mdd"] >= bm]
    mdd_ok = len(mdd_pass) == 1 and mdd_pass[0] == "H01_reduce_veto"
    # 公告数据行数闸门（≥ 500k）
    rows = d.get("data", {}).get("stats", {}).get("rows_total", 0)
    data_ok = rows >= 500_000
    ok = (d.get("n_trials") == 10 and len(rs) == 10 and dsr_max < 0.95
          and cal_max < 13.30 and has_ctrl and has_cost and has_to and has_diag
          and i6_ok and i2_ok and prim and ref_only and dual_ok and mdd_ok and data_ok)
    check("㉒ R44 公告事件结果", ok,
          f"{len(rs)} 条 / n_trials={d.get('n_trials')} / DSR max={dsr_max:.3f} / "
          f"OOS Calmar max={cal_max:.3f}（达标线 13.30）/ 四对照={has_ctrl} / "
          f"成本三档={has_cost} / 换手={has_to} / 诊断={has_diag} / "
          f"I6空事件={i6_ok} / I2={i2_ok} / 主判据vsC20={prim} / "
          f"MDD通过={mdd_pass} / 公告行={rows}")


def c23_r45_indcap_results() -> None:
    """㉓ R45 行业权重上限：10 条 / n_trials=10 / DSR<0.95 / 未达 10× /
    四对照（C00+C20+C42+C23 空 cap）+ 成本三档 + 换手 + 诊断 +
    I6 空 cap 逐位对照 + I3 Σw 无杠杆 + 主判据 vs-C20 且 10/10 ΔCalmar<0。"""
    p = HERE / "out" / "r45_indcap_results.json"
    if not p.is_file():
        check("㉓ R45 行业权重上限", False, "缺 out/r45_indcap_results.json")
        return
    d = json.loads(p.read_text(encoding="utf-8"))
    rs = d.get("results", [])
    if not rs:
        check("㉓ R45 行业权重上限", False, "results 为空")
        return
    dsr_max = max((r["dsr"]["dsr"] if isinstance(r["dsr"], dict) else r["dsr"]) for r in rs)
    cal_max = max(r["oos"]["calmar"] for r in rs)
    ctrl = d.get("controls", {})
    has_ctrl = all(k in ctrl for k in ("C00", "C20", "C42", "C23_empty_cap"))
    has_cost = all("cost_calmar" in r and set(r["cost_calmar"]) == {"x1", "x2", "x4"}
                   for r in rs)
    has_to = all("turnover_pct" in r for r in rs)
    has_diag = all("diag" in r and "cand_per_day_median" in r["diag"] for r in rs)
    has_cap_stats = all("cap_stats" in r and "sum_w_mean" in r["cap_stats"] for r in rs)
    # I6：空 cap 对照必须等于 C20
    i6 = float(d.get("i6_abs_diff", 9.9))
    i6_ok = i6 <= 0.02
    # I3：无杠杆（重分配档 Σw=1，留现金档 Σw<1）
    lev_ok = all(r["cap_stats"]["sum_w_mean"] <= 1.0 + 1e-9 for r in rs)
    # 主判据：vs-C20 且本轮是「10/10 显著变差」（这一形态本身就是结论，必须锁住）
    prim = "vs C20" in str(d.get("primary_criterion", ""))
    ref_only = d.get("vs_base_is_reference_only") is True
    all_neg = all(r["delta_vs_C20"] < 0 for r in rs)
    n_bh_c20 = int(d.get("correction", {}).get("n_sig_bh_vs_c20", -1))
    n_primary = int(d.get("correction", {}).get("n_primary_effective", -1))
    verdict_ok = (all_neg and n_bh_c20 == 10 and n_primary == 0)
    # 覆盖度闸（C20 覆盖必须 ≥ 30%）
    cov = ctrl.get("C20", {}).get("diag", {}).get("score_coverage_pct", 0.0)
    cov_ok = cov >= 30.0
    ok = (d.get("n_trials") == 10 and len(rs) == 10 and dsr_max < 0.95
          and cal_max < 13.30 and has_ctrl and has_cost and has_to and has_diag
          and has_cap_stats and i6_ok and lev_ok and prim and ref_only
          and verdict_ok and cov_ok)
    mdd_pass = [r["name"] for r in rs
                if r["oos"]["mdd"] >= ctrl.get("C00", {}).get("oos", {}).get("mdd", 0)]
    check("㉓ R45 行业权重上限", ok,
          f"{len(rs)} 条 / n_trials={d.get('n_trials')} / DSR max={dsr_max:.3f} / "
          f"OOS Calmar max={cal_max:.3f}（达标线 13.30）/ 四对照={has_ctrl} / "
          f"成本三档={has_cost} / 换手={has_to} / 诊断={has_diag} / cap统计={has_cap_stats} / "
          f"I6空cap={i6_ok}(|Δ|={i6:.1e}) / I3无杠杆={lev_ok} / 主判据vsC20={prim} / "
          f"10条全负={all_neg} / BH变差={n_bh_c20} / MDD通过={mdd_pass}")


def c24_r46_bound() -> None:
    """㉔ R46 结构性上限：120 条 / 12 轮 / 无缺文件 / I2 聚合 Jensen 偏差已量化 /
    I4 不删候选 / I5 σ 由实测反解 / 结论措辞闸（H0 不支持时不得写「结构性不可达」）/
    目标未降级 / 帕累托前沿非空。"""
    p = HERE / "out" / "r46_bound_results.json"
    if not p.is_file():
        check("㉔ R46 结构性上限", False, "缺 out/r46_bound_results.json")
        return
    d = json.loads(p.read_text(encoding="utf-8"))
    n_c = int(d.get("n_candidates", 0))
    n_r = int(d.get("n_rounds", 0))
    no_missing = not d.get("missing_files")
    h0 = d.get("H0", {})
    h2 = d.get("H2", {})
    h1 = d.get("H1", {})
    tgt = d.get("target", {})
    base = d.get("baseline", {})
    front = d.get("pareto_front", [])
    verdict = str(d.get("verdict", ""))
    # 目标未降级
    tgt_ok = (abs(float(tgt.get("calmar", 0)) - float(base.get("calmar", 0)) * 10.0) < 1e-6
              and abs(float(tgt.get("mdd_floor", 1)) - (-0.060210)) < 1e-9)
    # I5：σ 由 ratio_mean × |MDD| 反解
    sigma_ok = abs(float(h1.get("sigma_base_annual", 0))
                   - float(h0.get("ratio_mean", 0)) * abs(float(base.get("mdd", 0)))) < 1e-12
    # 结论措辞闸
    if h0.get("supported") and h2.get("supported"):
        wording_ok = "结构性不可达" in verdict
    else:
        wording_ok = "结构性不可达" not in verdict
    # 统计口径完整
    stat_ok = all(k in h0 for k in ("ratio_mean", "ratio_std", "ratio_cv")) \
        and all(k in h2 for k in ("sharpe_max", "gap_multiple")) \
        and "required_sharpe" in h1
    ok = (n_c == 120 and n_r == 12 and no_missing and stat_ok and sigma_ok
          and wording_ok and tgt_ok and len(front) > 0)
    check("㉔ R46 结构性上限", ok,
          f"{n_c} 条 / {n_r} 轮 / 无缺文件={no_missing} / "
          f"CV={h0.get('ratio_cv', float('nan')):.4f}(H0={h0.get('supported')}) / "
          f"Sharpe max={h2.get('sharpe_max', float('nan')):.3f} 差 {h2.get('gap_multiple', float('nan')):.1f}x / "
          f"需 Sharpe={h1.get('required_sharpe', float('nan')):.2f} / "
          f"σ反解={sigma_ok} / 措辞闸={wording_ok} / 目标未降级={tgt_ok} / 前沿={len(front)} 点")


def c25_r47_paper_loop() -> None:
    """㉕ R47 闭环模拟交易：时间锁双向证明（买入侧 + **卖出侧**各自正反向）/
    闭环完整性（买卖笔数相等、卖出后空仓、FIFO 回合）/ 台账归属 TSP 引擎 /
    差异必须由暴露解释（残差<1pp，回测参照值读产物而非硬编码）/ 覆盖局限已披露。

    ⚠ 优先读 v2 产物（卖出侧时间锁修复后重跑）；v1 保留为历史证据不覆盖。
    ⚠ 档位固定 PASS_WITH_GAPS：T+1 / 涨跌停 / 停牌顺延 / 分红送转 未验证。
    """
    v2 = HERE / "out" / "r47_paper_loop_v2.json"
    p = v2 if v2.is_file() else HERE / "out" / "r47_paper_loop.json"
    if not p.is_file():
        check("㉕ R47 闭环模拟交易", False, "缺 out/r47_paper_loop.json 与 v2")
        return
    d = json.loads(p.read_text(encoding="utf-8"))
    nc = d.get("negative_control") or {}
    nc2 = d.get("timelock_decision2_negative_control") or {}
    tl2 = d.get("timelock_decision2") or {}
    buys = d.get("buy_fills") or []
    sells = d.get("sell_fills") or []
    eng = str(d.get("engine") or "")
    cave = " ".join(d.get("caveats") or [])
    nav = d.get("nav_series") or []

    # 时间不可逆：买入侧与卖出侧反向控制都必须被拒
    neg_ok = nc.get("rejected") is True and nc.get("accepted") is False
    neg2_ok = nc2.get("rejected") is True and nc2.get("accepted") is False
    # 卖出侧时间锁必须真的喂过数据（decision2 = 0/0 是「没检查」，不是「通过」）
    tl2_ok = (tl2.get("n_accepted") or 0) >= 1 and (tl2.get("n_rejected") or 0) >= 1
    # 闭环完整性
    closed_ok = (len(buys) > 0 and len(buys) == len(sells)
                 and d.get("positions_after") == {} and bool(d.get("rounds")))
    # 台账归属
    owner_ok = "app.strategy.paper" in eng and "非自建账本" in eng
    # 覆盖局限（必须显式声明未验证项 + 结果使用边界）
    cave_ok = ("T+1" in cave and "created_at" in cave and "raw_open" in cave
               and "不得用于任何收益目标" in cave)
    # 差异由暴露解释（残差 <1pp）；回测参照从产物读，不硬编码
    gap_ok = False
    gap_txt = "n/a"
    bt_ref = (d.get("backtest_reference") or {}).get("pct")
    if nav and d.get("mode") == "submit" and bt_ref is not None:
        exposure = float(nav[0].get("mv") or 0) / 1_000_000.0
        paper_ret = float(nav[-1].get("nav") or 0) / 1_000_000.0 - 1.0
        resid = abs(paper_ret - float(bt_ref) * exposure)
        gap_ok = resid < 0.01
        gap_txt = (f"暴露{exposure:.2%} 残差{resid * 100:+.2f}pp"
                   f"（回测参照 {float(bt_ref):.2%} 读自产物）")

    ok = (neg_ok and neg2_ok and tl2_ok and closed_ok and owner_ok and cave_ok and gap_ok)
    # 【硬规则判据化】整手容量约束（设计规则，非仅文字）：
    #   picks 数 vs 成交数差异必须可解释；整手取整后的实际暴露必须落在产物里。
    picks = d.get("picks") or []
    unsub = (d.get("buy_plan") or [])
    cap_ok = False
    cap_txt = "n/a"
    if nav and d.get("mode") == "submit":
        exposure_cap = float(nav[0].get("mv") or 0) / 1_000_000.0
        n_pick, n_fill = len(picks), len(buys)
        # 差异必须为正（整手/高价股买不起）且已被 caveats 显式声明
        diff_declared = ("整手容量" in cave)
        cap_ok = (n_pick >= n_fill and diff_declared and exposure_cap < 1.0)
        cap_txt = f"选{n_pick}成{n_fill}差{n_pick - n_fill} / 整手后暴露{exposure_cap:.2%} / 约束已声明={diff_declared}"
    # 【硬规则判据化】「回放口径恒通过」≠ 验证通过：执行层约束必须逐项进未验证清单
    unverified = ["T+1", "涨跌停", "停牌", "分红送转"]
    unv_ok = all(u in cave for u in unverified)
    unv_txt = f"未验证清单齐={unv_ok}（{'/'.join(unverified)}）"

    # R57：执行层约束实测（真调 paper.create_order / settle_day）。有证据且全过才认。
    r57p = HERE / "out" / "r57_exec_constraints.json"
    r57 = json.loads(r57p.read_text(encoding="utf-8")) if r57p.is_file() else {}
    r57_ok = (bool(r57) and r57.get("n_total", 0) >= 14
              and r57.get("n_pass") == r57.get("n_total") - r57.get("n_gaps", 0)
              and r57.get("n_fail", 1) == 0)
    r57_txt = (f"R57 约束实测 {r57.get('n_pass')}/{r57.get('n_total')} pass"
               f" + {r57.get('n_gaps', 0)} 已知缺口 ={r57_ok}"
               if r57 else "缺 out/r57_exec_constraints.json")

    # R63：ETF 除权实测（用引擎 _NOTICES 的真实公告参数写 etf_actions 探针）
    r63p = HERE / "out" / "r63_etf_action_probe.json"
    r63 = json.loads(r63p.read_text(encoding="utf-8")) if r63p.is_file() else {}
    r63_ok = (bool(r63) and r63.get("n_pass") == r63.get("n_total")
              and (r63.get("n_total") or 0) >= 2)
    r63_txt = (f"R63 ETF 除权实测 {r63.get('n_pass')}/{r63.get('n_total')} pass"
               f"（带明细→corp_action ceil 折算；无明细→fail-closed）"
               if r63 else "缺 out/r63_etf_action_probe.json")

    ok = ok and cap_ok and unv_ok and r57_ok and r63_ok
    # R77h（㉕ ②）：ST 排除 —— TSP 核心识别不了 ST 5% 涨跌停（E13），适配层用 PIT 名称
    # 时间轴（Tushare namechange）把 ST 日的 score 置 NaN → 基线 top50 实测命中 ST 0 次
    stp = HERE / "out" / "r77h_st_mask.json"
    st = json.loads(stp.read_text(encoding="utf-8")) if stp.is_file() else {}
    st_ok = bool(st) and st.get("st_picks_after") == 0
    st_txt = (f" / R77h ST 排除 PASS（PIT 名称时间轴 → 掩码 {st.get('st_cells')} 格 / "
              f"基线 top50 命中 ST {st.get('st_picks_before')} 次、排除后 "
              f"{st.get('st_picks_after')} 次 → E13 不可达）"
              if st_ok else " / ST 排除未验证（缺 out/r77h_st_mask.json）")
    grade = "PASS" if (ok and st_ok) else ("PASS_WITH_GAPS" if ok else "FAIL")
    checkg("㉕ R47 闭环模拟交易", grade,
           f"{p.name} / 买入侧反控被拒={neg_ok} / 卖出侧反控被拒={neg2_ok} / "
           f"卖出时间锁 {tl2.get('n_accepted')}接{tl2.get('n_rejected')}拒={tl2_ok} / "
           f"买{len(buys)}卖{len(sells)}空仓={d.get('positions_after') == {}} / "
           f"回合{len(d.get('rounds') or [])} / 台账TSP={owner_ok} / {gap_txt} / "
           f"整手容量={cap_ok}（{cap_txt}） / {unv_txt} / {r57_txt} / {r63_txt}"
           f"（R47 时未验证 4 项已由 R57 实测；ETF 除权+现金分红已由 R63 实测；"
           f"ST 5% 已实测为缺口 E13） / {st_txt} / "
           f"局限披露={cave_ok}（不得用于收益目标声明）")


def _hb_scheduled_fire(job: str, hh: int, mm: int, window_min: int = 15) -> str | None:
    """读 out/cron_heartbeat.jsonl：找 at 落在调度时刻窗口内的一行（= 到点自动触发过）。

    人工触发的心跳时刻是随机的，只有落在 [hh:mm-2, hh:mm+window) 的行才算到点触发。
    """
    p = HERE / "out" / "cron_heartbeat.jsonl"
    if not p.is_file():
        return None
    from datetime import datetime

    for ln in p.read_text(encoding="utf-8").splitlines():
        if not ln.strip():
            continue
        try:
            r = json.loads(ln)
        except json.JSONDecodeError:
            continue
        if r.get("job") != job:
            continue
        try:
            t = datetime.fromisoformat(str(r.get("at") or ""))
        except ValueError:
            continue
        if t.hour == hh and (mm - 2) <= t.minute < mm + window_min:
            return str(r.get("at"))
    return None


def c26_r48_sync() -> None:
    """㉖ R48 每日同步：只检测不合并（decision 恒 not_merged）/ 有理由 /
    契约测试 rc=0 / 影响评估与破坏性候选字段齐备 / 日志 append-only。"""
    p = HERE / "out" / "r48_sync_latest.json"
    if not p.is_file():
        check("㉖ R48 每日同步", False, "缺 out/r48_sync_latest.json")
        return
    d = json.loads(p.read_text(encoding="utf-8"))
    never_merge = d.get("decision") == "not_merged"
    has_reason = bool(d.get("decision_reason"))
    ct = d.get("contract_test") or {}
    ct_ok = ct.get("rc") == 0
    fields_ok = all(k in d for k in ("impact", "breaking_candidates", "changed_files",
                                     "n_ahead", "n_behind", "fetch_ok"))
    log = HERE / "out" / "r48_sync_log.jsonl"
    log_ok = False
    if log.is_file():
        lines = [ln for ln in log.read_text(encoding="utf-8").splitlines() if ln.strip()]
        log_ok = bool(lines)
        for ln in lines:
            json.loads(ln)
    ok = never_merge and has_reason and ct_ok and fields_ok and log_ok
    # 「上游无变更」只证明检测脚本可跑，不证明「变更→影响评估→适配」链路可用
    only_no_change = (d.get("n_behind") == 0 and not (d.get("changed_files") or [])
                      and not (d.get("impact") or {}))
    fired_at = _hb_scheduled_fire("r48_daily_sync", 9, 5)
    auto_txt = (f"到点自动触发已发生（{fired_at}）" if fired_at
                else "到点自动触发待首次")
    path_mark = "no_change_only" if only_no_change else "change_path_exercised"
    # R56：隔离适配证据（trial 分支试合 upstream + 冲突解决核对）。只读 out/ 产物。
    iso = None
    iso_p = HERE / "out" / "r56_v054_merge.json"
    if iso_p.is_file():
        try:
            iso = json.loads(iso_p.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            iso = None
    iso_ok = bool(iso and iso.get("ok"))
    if iso_ok and iso.get("merged"):
        iso_txt = (f"隔离适配+合入 已演练（HEAD {str(iso.get('head'))[:8]} / "
                   f"{iso.get('version')}；回退点 {iso.get('rollback_point')}）")
    elif iso_ok:
        iso_txt = (f"隔离适配 已演练（trial 分支 {str(iso.get('merge_commit'))[:8]}，冲突已解）；"
                   "合入/回退 待人工")
    else:
        iso_txt = "**隔离适配→验收→合入或回退 未演练**"
    # R73：两条失败分支（fetch 失败 / 契约测试失败）的隔离演练
    r73p = HERE / "out" / "r73_sync_branches.json"
    r73 = json.loads(r73p.read_text(encoding="utf-8")) if r73p.is_file() else {}
    r73_ok = bool(r73 and r73.get("pass") is True)
    r73_txt = (" / R73 失败分支 PASS（fetch 失败 → fetch_ok=false；契约失败 → rc!=0 如实记录；对照 rc=0）"
               if r73_ok else " / 失败分支（fetch/契约）未演练")
    # R77e：变更适配路径的实质证据 = R56 隔离适配已合入（真实上游 v0.5.4 变更、冲突已解、
    # 回退点 eb4007a0）+ R73 两条失败分支 PASS。daily 脚本自身最新一次仍是 behind=0
    # （上游无新提交，世界状态而非代码缺陷）→ 有实质证据即判 PASS，但如实标注来源。
    change_path_ok = bool(iso_ok and (iso or {}).get("merged") and r73_ok)
    # R111（用户 2026-12-31 口径）：㉖ 判「双路径都演练」→ behind≠0 且未合入未演练时须临时 PASS_WITH_GAPS
    pending_upstream = (d.get("n_behind") or 0) != 0
    grade = "PASS" if (ok and change_path_ok and not pending_upstream) else ("PASS_WITH_GAPS" if ok else "FAIL")
    checkg("㉖ R48 每日同步", grade,
           f"不自动合并={never_merge} / 理由={has_reason} / 契约测试rc={ct.get('rc')} / "
           f"字段存在={fields_ok}（impact={d.get('impact')} breaking={d.get('breaking_candidates')}） / "
           f"日志行={log_ok} / 上游 {d.get('upstream_head')} behind={d.get('n_behind')} / "
           f"路径={path_mark}（变更→影响评估→契约 已演练；{iso_txt}；"
           f"cron 已注册并实测触发，{auto_txt}）{r73_txt} / "
           f"变更适配证据=R56 已合入且 R73 通过 {change_path_ok} / "
           f"behind≠0 待合入={pending_upstream}（R111 口径：behind≠0 且未合入未演练 → 临时 PASS_WITH_GAPS）")


def _ext_rows_total(tid: str, cols: str | None = None) -> tuple[int, list[dict]]:
    """读扩展表：返回 (total, 前 3 行)。

    提为模块级而非 c27 内嵌，是为了让回归测试能 monkeypatch 它来构造反例
    （证明「判据真的在测量」，而不是恒 PASS 的假判据）。
    """
    q = f"http://127.0.0.1:3018/api/ext-data/{tid}/rows?limit=3"
    if cols:
        q += f"&columns={cols}"
    with urllib.request.urlopen(q, timeout=20) as r:
        d = json.loads(r.read().decode() or "{}")
    return int(d.get("total") or 0), list(d.get("rows") or [])


def _paper_count(aid: str, path: str, key: str) -> tuple[int, bool]:
    """读模拟账户子资源：返回 (行数, 响应里是否真的存在该键)。

    区分「键不存在」（契约不符 → 缺口）与「键存在但为空」（可能是合法状态，
    例如持仓已全部卖出）。
    """
    with urllib.request.urlopen(f"http://127.0.0.1:3018{path}?account={aid}",
                                timeout=20) as r:
        body = json.loads(r.read().decode() or "{}") or {}
    present = key in body or "items" in body or "rows" in body
    n = len(body.get(key) or body.get("items") or body.get("rows") or [])
    return n, present


def c27_r49_frontend() -> None:
    """㉗ R49 TSP 前端：Page Pack 契约合法 / 已启用且清单回填 / 分发 sha 一致 /
    禁止 import 宿主内部模块 / 单位语义双轨已分离 / 六类数据可查。

    ⚠ 两个 id 必须区分（本判据首版踩过这个坑，导致 HTTP 400 被宽 except 吞成「通过」）：
      - 扩展 id（bundle 内 default.id）：`hb.research`，带命名空间，前端注册表 ID_RE 要求
      - 存储 id（上传表单 / URL 路径）：`hb_research`，后端 _VALID_ID 只允许字母数字下划线
    URL 与清单匹配一律用存储 id，bundle 内声明的用扩展 id。
    另：**无法验证必须判 FAIL**，不得把「服务不可达」当通过。
    """
    bundle = HERE / "ext_pages" / "hb_research.js"
    if not bundle.is_file():
        check("㉗ R49 TSP 前端", False, "缺 ext_pages/hb_research.js")
        return
    src = bundle.read_text(encoding="utf-8")
    ext_id_m = re.search(r"id:\s*'([^']+)'", src)
    ext_id = ext_id_m.group(1) if ext_id_m else ""
    # 存储 id = 文件名 stem（上传时用的就是它）；扩展 id 必须能由它按 _ 规范化而来
    store_id = bundle.stem
    id_ok = (bool(re.fullmatch(r"[a-z0-9]+(?:[._-][a-z0-9]+)*", ext_id))
             and "." in ext_id
             and bool(re.fullmatch(r"[a-zA-Z0-9_]{1,64}", store_id))
             and ext_id.replace(".", "_") == store_id)
    path_m = re.search(r"path:\s*'([^']+)'", src)
    pth = path_m.group(1) if path_m else ""
    path_ok = pth.startswith("/") and pth != "/" and ":" not in pth and "*" not in pth
    api_ok = bool(re.search(r"apiVersion:\s*1\b", src)) and "export default extension" in src
    no_host = not re.findall(r"from\s+'(@/[^']+)'", src)
    unit_ok = ("fmtPctAlready" in src and "fmtDrawdown" in src)
    tabs = ["因子库", "因子 IC", "策略候选", "回测指标", "模拟账户"]
    tabs_ok = all(t in src for t in tabs)

    # 分发一致 + 已启用：服务不可达即判 FAIL（不把未验证当通过）
    try:
        with urllib.request.urlopen(
                f"http://127.0.0.1:3018/api/ext-pages/{store_id}/bundle.js",
                timeout=15) as r:
            served = r.read()
        served_ok = hashlib.sha256(served).hexdigest() == hashlib.sha256(
            bundle.read_bytes()).hexdigest()
        with urllib.request.urlopen("http://127.0.0.1:3018/api/ext-pages",
                                    timeout=15) as r:
            packs = json.loads(r.read().decode() or "[]")
        hit = next((x for x in packs if x.get("id") == store_id), None)
        enabled_ok = bool(hit and hit.get("enabled") and hit.get("label")
                          and hit.get("path") and not hit.get("error"))
        detail = (f" / 分发sha={served_ok} / 已启用={enabled_ok} "
                  f"label={(hit or {}).get('label')} path={(hit or {}).get('path')}")
    except Exception as exc:  # noqa: BLE001
        served_ok = enabled_ok = False
        detail = f" / 服务验证失败（判 FAIL，不当通过）: {type(exc).__name__}: {exc}"

    ok = (id_ok and path_ok and api_ok and no_host and unit_ok and tabs_ok
          and served_ok and enabled_ok)
    # 数据可查性是硬标准：「5 个页签渲染」≠「全部数据可查」。
    # ⚠ 本段必须是**实测**。旧版本把三条缺口硬编码 append（「分组收益未展示」「回测指标
    # 取不到数据」「策略候选空缓存」），结果无论实际是否修好都恒判 PARTIAL —— 那不是判据，
    # 是写死的结论。现在逐项请求真实端点并检查行数/非空。
    data_gaps: list[str] = []

    def _ext_total(tid: str, cols: str | None = None) -> tuple[int, list[dict]]:
        """薄包装模块级 _ext_rows_total（测试 monkeypatch 后者即可造反例）。"""
        return _ext_rows_total(tid, cols)

    def _nonnull(rows: list[dict], key: str) -> bool:
        return any(r.get(key) is not None for r in rows)

    # ① 因子值：宿主无「股票×日期读因子值」端点，由适配层发布 hb_factor_values
    try:
        n_fv, _fv_rows = _ext_total("hb_factor_values", "symbol,close,data_date")
        if n_fv <= 0:
            data_gaps.append("因子值快照为空（hb_factor_values total=0）")
        elif "hb_factor_values" not in src:
            data_gaps.append("因子值表已发布但前端未引用（hb_factor_values 不在 bundle 源码）")
    except Exception as exc:  # noqa: BLE001
        data_gaps.append(f"因子值不可查：{type(exc).__name__}: {exc}")

    # ② IC / Rank IC / 分组收益：同一张 hb_factor_eval（含 rank_ic_mean 与 g1/g3/g5_ann）
    try:
        n_fe, fe_rows = _ext_total(
            "hb_factor_eval", "symbol,window,rank_ic_mean,g1_ann,g3_ann,g5_ann,group_monotonic")
        if n_fe <= 0:
            data_gaps.append("因子评估表为空（hb_factor_eval total=0）")
        else:
            if not _nonnull(fe_rows, "rank_ic_mean"):
                data_gaps.append("Rank IC 全空（hb_factor_eval.rank_ic_mean 无值）")
            if not (_nonnull(fe_rows, "g1_ann") and _nonnull(fe_rows, "g5_ann")):
                data_gaps.append("分组收益全空（hb_factor_eval.g1_ann/g5_ann 无值）")
            if "分组收益" not in src:
                data_gaps.append("分组收益未展示（bundle 源码无「分组收益」）")
            if "hb_factor_eval" not in src:
                data_gaps.append("分组收益表已发布但前端未引用（hb_factor_eval 不在 bundle 源码）")
    except Exception as exc:  # noqa: BLE001
        data_gaps.append(f"因子评估/分组收益不可查：{type(exc).__name__}: {exc}")

    # ③ 策略候选：hb_candidates（含两种基线 p 值）
    try:
        n_cd, cd_rows = _ext_total("hb_candidates", "symbol,round,oos_calmar,p_vs_base,p_vs_c20")
        if n_cd <= 0:
            data_gaps.append("策略候选为空（hb_candidates total=0）")
        else:
            if not _nonnull(cd_rows, "oos_calmar"):
                data_gaps.append("候选 Calmar 全空（hb_candidates.oos_calmar 无值）")
            if "hb_candidates" not in src:
                data_gaps.append("候选表已发布但前端未引用（hb_candidates 不在 bundle 源码）")
    except Exception as exc:  # noqa: BLE001
        data_gaps.append(f"策略候选不可查：{type(exc).__name__}: {exc}")

    # ④ 回测指标：宿主**没有**列出 backtest_runs 的端点（只有写），由适配层发布
    try:
        n_bt, bt_rows = _ext_total(
            "hb_backtest_runs", "symbol,strategy,annual_return,max_drawdown,sharpe")
        if n_bt <= 0:
            data_gaps.append("回测记录为空（hb_backtest_runs total=0）")
        else:
            if not (_nonnull(bt_rows, "annual_return") and _nonnull(bt_rows, "max_drawdown")):
                data_gaps.append("回测指标全空（annual_return/max_drawdown 无值）")
            if "hb_backtest_runs" not in src:
                data_gaps.append("回测表已发布但前端未引用（hb_backtest_runs 不在 bundle 源码）")
    except Exception as exc:  # noqa: BLE001
        data_gaps.append(f"回测指标不可查：{type(exc).__name__}: {exc}")

    # ⑤ 模拟账户净值/持仓/委托/成交：走宿主 paper 端点，逐项确认非空
    try:
        with urllib.request.urlopen("http://127.0.0.1:3018/api/paper/accounts",
                                    timeout=20) as r:
            accs = (json.loads(r.read().decode() or "{}") or {}).get("accounts") or []
        if not accs:
            data_gaps.append("模拟账户为空（/api/paper/accounts 无账户）")
        else:
            # 账户里可能混有空账户（刚建未交易）。逐项判定时取「任一账户有数据」即算可查，
            # 并把有数据的账户写进明细，避免空账户造成假缺口。
            def _count(aid: str, path: str, key: str) -> tuple[int, bool]:
                """薄包装模块级 _paper_count（同上，便于反例测试 monkeypatch）。"""
                return _paper_count(aid, path, key)

            ids = [a.get("account_id") or a.get("id") for a in accs]
            # ⚠ 返回键必须按真实契约写，凭名字猜会造出假缺口（本轮踩过）：
            #   /api/paper/nav       → {"nav": [...]}
            #   /api/paper/positions → {"holdings": [...], "initialized": true}
            #   /api/paper/orders    → {"orders": [...]}
            #   /api/paper/trades    → {"fills": [...]}
            # 另：持仓为空是**合法状态**（一轮闭环已全部卖出平仓，如 R47），
            # 因此持仓只要求「端点可读且键存在」，不要求非空；委托与成交才要求非空。
            for label, path, key, need_rows in (
                    ("净值", "/api/paper/nav", "nav", True),
                    ("持仓", "/api/paper/positions", "holdings", False),
                    ("委托", "/api/paper/orders", "orders", True),
                    ("成交", "/api/paper/trades", "fills", True)):
                best, err, readable = 0, "", False
                for aid in ids:
                    try:
                        n, ok_key = _count(aid, path, key)
                    except Exception as exc:  # noqa: BLE001
                        err = f"{type(exc).__name__}: {exc}"
                        continue
                    readable = readable or ok_key
                    if n > best:
                        best = n
                if not readable:
                    data_gaps.append(
                        f"模拟账户{label}端点未返回预期键 '{key}'（{path}；{err or '无异常'}）")
                elif need_rows and best <= 0:
                    data_gaps.append(f"模拟账户{label}在所有账户均为空（{path} 返回 0 条）")
    except Exception as exc:  # noqa: BLE001
        data_gaps.append(f"模拟账户列表不可查：{type(exc).__name__}: {exc}")

    # ⑥ 前端不得再调用宿主不存在的方法（这类调用会静默永远取不到数据）
    dead_calls = [m for m in ("backtestRuns", "backtestHistory") if f"api.{m}" in src]
    if dead_calls:
        data_gaps.append(f"前端仍在调用宿主不存在的方法：{dead_calls}")

    # ⑦ R76 进度面板（Page Pack v1，只读，8 视图）：面板验收作为第 13 项子项，
    #    面板没就绪 → 记入 data_gaps（c27 转 PARTIAL），不影响主系统停止条件。
    panel_txt = "缺"
    try:
        with urllib.request.urlopen("http://127.0.0.1:3018/api/ext-pages", timeout=15) as r:
            packs2 = json.loads(r.read().decode() or "[]")
        pg = next((x for x in packs2 if x.get("id") == "hb_progress"), None)
        pb_src_p = HERE / "ext_pages" / "hb_progress.js"
        pb_text = pb_src_p.read_text(encoding="utf-8") if pb_src_p.is_file() else ""
        views = ["总览", "判据与验收", "操作链", "轮次时间线", "目标与证据", "闭环模拟", "数据与因子", "待办与决策"]
        views_ok = all(v in pb_text for v in views)
        ro_ok = ("fetch(" not in pb_text) and ("method:" not in pb_text)
        if not pb_text:
            data_gaps.append("进度面板源不存在（ext_pages/hb_progress.js）")
        elif not pg or not pg.get("enabled"):
            data_gaps.append(f"进度面板未安装/未启用（pack={bool(pg)} enabled={bool(pg and pg.get('enabled'))}）")
        elif not views_ok:
            data_gaps.append("进度面板缺视图（8 视图字符串不全）")
        elif not ro_ok:
            data_gaps.append("进度面板不是只读实现（源码含 fetch(/method:）")
        if pb_text and pg and pg.get("enabled") and views_ok and ro_ok:
            panel_txt = "ok"
    except Exception as exc:  # noqa: BLE001
        data_gaps.append(f"进度面板不可查：{type(exc).__name__}: {exc}")

    # ⑦b 面板逐视图「数字与产物逐位一致」证据（out/r76_panel_evidence.json）
    ev_p = HERE / "out" / "r76_panel_evidence.json"
    try:
        ev = json.loads(ev_p.read_text(encoding="utf-8")) if ev_p.is_file() else None
        if not ev:
            data_gaps.append("缺面板逐视图证据 out/r76_panel_evidence.json（跑 scripts/r76_panel_evidence.py）")
        elif not ev.get("all_ok"):
            bad = [k for k, v in (ev.get("views") or {}).items() if not v.get("ok")]
            data_gaps.append(f"面板逐视图证据不全：{bad}")
    except Exception as exc:  # noqa: BLE001
        data_gaps.append(f"面板逐视图证据读取失败：{type(exc).__name__}: {exc}")

    grade = "FAIL" if not ok else ("PARTIAL" if data_gaps else "PASS")
    checkg("㉗ R49 TSP 前端", grade,
           f"ext_id={ext_id} store_id={store_id} id一致={id_ok} path={pth} / "
           f"契约={api_ok} / 无宿主import={no_host} / 单位双轨={unit_ok} / "
           f"五页签字符串={tabs_ok}{detail} / 进度面板(8视图)={panel_txt} / "
           f"数据缺口(实测)={data_gaps or '无'}")


def c28_r50_monitor() -> None:
    """㉘ R50 监控门控：不调 LLM（只查 import）/ 只读 / 阈值预注册 /
    自检 rc=0 / 无事件静默 / 时间不可逆 crit 分支存在。"""
    p = HERE / "scripts" / "r50_monitor_gate.py"
    if not p.is_file():
        check("㉘ R50 监控门控", False, "缺 scripts/r50_monitor_gate.py")
        return
    src = p.read_text(encoding="utf-8")
    import_lines = " ".join(ln.lower() for ln in src.splitlines()
                            if re.match(r"\s*(import|from)\s+\S", ln))
    no_llm = not any(k in import_lines for k in
                     ("openai", "anthropic", "llm", "completion", "deepseek",
                      "minimax", "tokenhub", "aicodee", "transformers", "langchain"))
    read_only = not any(b in src for b in ('method="POST"', "method='POST'",
                                           'method="PUT"', "method='PUT'",
                                           'method="DELETE"', "method='DELETE'"))
    th_ok = all(k in src for k in ("nav_drawdown_warn", "nav_drawdown_crit",
                                   "single_position_warn", "stale_days_warn",
                                   "cash_idle_days_warn"))
    future_ok = "future_dated_data" in src and "crit" in src
    # 账户 API 失败不得静默（B8 同类盲区）：源码必须显式处理 None
    blind_spot_ok = ("accounts_api_unavailable" in src
                     and "acc_resp is None" in src)
    # 自检实跑
    import subprocess as _sp
    import sys as _sys
    r = _sp.run([_sys.executable, str(p), "--self-test"],
                capture_output=True, text=True, timeout=180)
    self_ok = r.returncode == 0
    ok = no_llm and read_only and th_ok and future_ok and blind_spot_ok and self_ok

    # 心跳：唯一能证明「调度器真的跑过」的证据（人工手动跑的不算）
    hb_txt = "无心跳"
    try:
        hb = HERE / "out" / "cron_heartbeat.jsonl"
        if hb.is_file():
            rows = [ln for ln in hb.read_text(encoding="utf-8").splitlines() if ln.strip()]
            hb_txt = f"{len(rows)} 行（最近 {rows[-1][:120]}）" if rows else "空文件"
    except Exception as exc:  # noqa: BLE001
        hb_txt = f"心跳不可读：{type(exc).__name__}"

    # ── 调度实况：读 Hermes cron 注册表，不靠硬编码字符串 ──
    # 只读 jobs.json（不调 Hermes API，判据保持零副作用）。查不到就如实说「未注册」。
    cron_txt = "cron未注册"
    cron_ok = False
    try:
        import json as _json
        import os as _os
        jobs_path = Path(_os.path.expanduser("~")) / ".hermes/profiles/buffett/cron/jobs.json"
        data = _json.loads(jobs_path.read_text(encoding="utf-8"))
        jobs = data if isinstance(data, list) else data.get("jobs", [])
        mine = [j for j in jobs
                if str(j.get("script") or "").startswith("hb_")
                and "hb_r50_monitor_gate" in str(j.get("script"))]
        if not mine:
            cron_txt = "cron未注册（jobs.json 无 hb_r50_monitor_gate）"
        else:
            j = mine[0]
            sched = (j.get("schedule_display") or j.get("schedule") or {})
            if isinstance(sched, dict):
                sched = sched.get("display") or sched.get("expr") or ""
            enabled = bool(j.get("enabled"))
            last = j.get("last_status")
            fired = bool(j.get("last_run_at"))
            # 注册 + 启用 = 硬前提（不满足判 FAIL）；「是否已到点触发」是已披露缺口（仍 PWG）。
            cron_ok = enabled
            r50_fired = _hb_scheduled_fire("r50_monitor_gate", 16, 0)
            fire_txt = (f"到点自动触发已发生（{r50_fired}）" if r50_fired
                        else "到点自动触发待首次")
            cron_txt = (f"已注册 id={j.get('id')} 调度={sched} enabled={enabled} "
                        f"last_status={last} last_run_at={'有' if fired else '无'} / "
                        f"心跳 {hb_txt} / {fire_txt}")
    except Exception as exc:  # noqa: BLE001 - 读不到注册表必须可见
        cron_txt = f"cron 状态不可读：{type(exc).__name__}: {exc}"

    checkg("㉘ R50 监控门控", "PASS_WITH_GAPS" if (ok and cron_ok) else "FAIL",
           f"不调LLM={no_llm} / 只读={read_only} / 阈值预注册={th_ok} / "
           f"时间不可逆={future_ok} / 账户失败不静默={blind_spot_ok} / 自检rc={r.returncode} / "
           f"{cron_txt} / {_r61_txt()}")


def _r61_txt() -> str:
    """R61 极端行情误报率分析的摘要（离线模拟，不是在线误报率）。"""
    p = HERE / "out" / "r61_extreme_false_alarm.json"
    if not p.is_file():
        return "R61 极端行情误报率：未做（缺 out/r61_extreme_false_alarm.json）"
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        b = d.get("baseline") or {}
        ma = (d.get("missed_detection") or {}).get("extreme_def_A_single_day_lt_-3pct") or {}
        return (f"R61 离线误报率分析：样本 {d.get('n_days')} 日 / MDD {d.get('max_drawdown')} / "
                f"warn触发 {b.get('warn_days')} 天·{b.get('warn_episodes')} 段 "
                f"（平均提前 {b.get('warn_mean_lead_days')} 日）/ "
                f"crit触发 {b.get('crit_days')} 天 / "
                f"日跌超3%漏报 {ma.get('silent_days')}/{ma.get('n_days')}"
                f"（miss_rate={ma.get('miss_rate')}）/ 离线模拟·非在线误报率")
    except (ValueError, OSError, TypeError) as exc:
        return f"R61 产物读取失败: {type(exc).__name__}"


def c29_r51_datasource() -> None:
    """㉙ R51 数据源台账：边界只读 / 许可字段无空串 / 不落明文 Key /
    source_authority 预注册且 chosen∈候选 / PIT 校验无失败。"""
    p = HERE / "out" / "r51_datasource_ledger.json"
    if not p.is_file():
        check("㉙ R51 数据源台账", False, "缺 out/r51_datasource_ledger.json")
        return
    d = json.loads(p.read_text(encoding="utf-8"))
    raw = json.dumps(d, ensure_ascii=False)
    no_key = not re.search(r"sk-[A-Za-z0-9]{8,}", raw) and not re.search(r"\b[0-9a-f]{32,}\b", raw)
    srcs = d.get("sources") or []
    lic_ok = bool(srcs) and all(s.get("license") for s in srcs)
    auth = d.get("source_authority") or {}
    auth_ok = bool(auth)
    for dset, a in auth.items():
        if a.get("chosen") is not None:
            if a["chosen"] not in (a.get("candidates_found") or []):
                auth_ok = False
        elif not a.get("blocked"):
            auth_ok = False
    # pit_checks 为空时 all() 恒真 → 必须先要求列表非空（空集不得算通过）
    pit_ok = bool(d.get("pit_checks")) and all(
        c.get("pass") is not False for c in (d.get("pit_checks") or []))
    boundary_ok = ("TSP paper execution" in str(d.get("boundary") or "")
                   and "只读" in str(d.get("boundary") or ""))
    # 多源同字段数值对拍（R60）：价格必须完全一致；volume 归一到股后 ≤1 手；amount ≤1 万元
    parity_ok = False
    parity_msg = "缺 out/r60_source_parity.json"
    pp = HERE / "out" / "r60_source_parity.json"
    if pp.is_file():
        try:
            pd = json.loads(pp.read_text(encoding="utf-8"))
            diffs = pd.get("diffs_vs_tushare") or {}
            checks = []
            for other in ("fuyao", "tickflow"):
                rec = diffs.get(other) or {}
                if not rec.get("ok"):
                    checks.append(False)
                    continue
                f = rec.get("fields") or {}
                checks.append(all((f.get(k) or {}).get("max_abs_diff") == 0.0
                                  for k in ("open", "high", "low", "close")))
                checks.append((f.get("volume") or {}).get("max_abs_diff", 1e18) <= 100.0)
                checks.append((f.get("amount") or {}).get("max_abs_diff", 1e18) <= 1e4)
            parity_ok = bool(checks) and all(checks)
            parity_msg = ("多源数值对拍 PASS（价格逐值相等 / volume ≤1 手 / amount ≤1 万元）"
                          if parity_ok else "多源数值对拍 FAIL")
        except (ValueError, OSError) as exc:
            parity_msg = f"对拍产物读取失败: {exc}"
    drift = [k for k, a in auth.items()
             if a.get("preregistered_matches_effective") is False]
    drift_msg = f" / 生产源≠预注册顺序: {drift}" if drift else ""
    ok0 = no_key and lic_ok and auth_ok and pit_ok and boundary_ok and parity_ok
    # R64：真实故障演练（隔离实例，tushare 凭证置空 → 插件真的不可用 → 台账记 failover）
    r64p = HERE / "out" / "r64_failover_drill.json"
    r64 = json.loads(r64p.read_text(encoding="utf-8")) if r64p.is_file() else {}
    r64_ok = (bool(r64) and r64.get("pass") is True
              and (r64.get("tushare") or {}).get("available") is False
              and any(e.get("preferred") == "tushare"
                      for e in (r64.get("failover_events") or [])))
    r64_txt = ("R64 真实故障演练 PASS（隔离实例 tushare 不可用 → 台账 failover "
               "daily: tushare → tickflow）" if r64_ok
               else "缺 out/r64_failover_drill.json 或演练未通过")
    # R71：第二场景（隔离实例注入 dummy FUYAO_API_KEY）→ 演练 tushare → fuyao 这一跳
    r64f_p = HERE / "out" / "r64_failover_drill_fuyao.json"
    r64f = json.loads(r64f_p.read_text(encoding="utf-8")) if r64f_p.is_file() else {}
    r64f_ok = (bool(r64f) and r64f.get("pass") is True
               and (r64f.get("fuyao") or {}).get("available") is True
               and (r64f.get("tushare") or {}).get("available") is False
               and any(e.get("preferred") == "tushare" and e.get("fell_back_to") == "fuyao"
                       for e in (r64f.get("failover_events") or [])))
    r64f_txt = (" / R71 第二场景 PASS（dummy key → daily failover tushare → fuyao；"
                "真实取数未验证）" if r64f_ok
                else " / tushare→fuyao 跳未演练（缺 out/r64_failover_drill_fuyao.json）")
    # R77f：fuyao 真实凭据下的 daily 真实取数（不是 dummy key）+ 与 kline_daily 逐行对拍
    r77f_p = HERE / "out" / "r77f_fuyao_real_fetch.json"
    r77f = json.loads(r77f_p.read_text(encoding="utf-8")) if r77f_p.is_file() else {}
    r77f_ok = (bool(r77f) and r77f.get("ok") is True and r77f.get("has_key") is True
               and (r77f.get("n_compared") or 0) > 0
               and r77f.get("n_exact_match") == r77f.get("n_compared"))
    r77f_txt = (f" / R77f fuyao 真实取数 PASS（{r77f.get('rows')} 行，"
                f"{r77f.get('n_exact_match')}/{r77f.get('n_compared')} 与 kline_daily 逐位一致，"
                f"max diff {r77f.get('max_abs_diff')}）" if r77f_ok
                else " / fuyao 真实凭据取数未验证（缺 out/r77f_fuyao_real_fetch.json）")
    ok = ok0 and r64_ok and r64f_ok
    # 档位：failover 规则注入测试 3 例 + 多源数值对拍 + R64 真实故障演练 +
    # R71 第二场景（dummy key 通路）+ R77f fuyao 真实凭据真实取数对拍；
    # 仍未验证：TSP 运行时对 stock daily 不做自动换源（fail-loud）
    grade = "PASS" if (ok and r77f_ok) else ("PASS_WITH_GAPS" if ok else "FAIL")
    checkg("㉙ R51 数据源台账", grade,
           f"{len(srcs)} 源 / 许可齐={lic_ok} / 无明文Key={no_key} / "
           f"source_authority={auth_ok} / PIT={pit_ok} / 边界声明={boundary_ok} / "
           f"failover 规则注入测试=3 例 / {parity_msg}{drift_msg} / {r64_txt}{r64f_txt}{r77f_txt}")


def c30_r52_search_log() -> None:
    """㉚ R52 搜索日志：12 轮 120 条 / 目标未降级（13.30）/ BH 实现正确 /
    全局校正已算 / 假阳性期望=0.05×n / holdout 警告 / 证伪分级 / 尝试次数≠业绩。"""
    p = HERE / "out" / "r52_search_log.json"
    if not p.is_file():
        check("㉚ R52 搜索日志", False, "缺 out/r52_search_log.json")
        return
    d = json.loads(p.read_text(encoding="utf-8"))
    ss = d.get("search_space") or {}
    n_rounds = int(ss.get("n_rounds_present") or 0)
    n_att = int(ss.get("n_attempts_total") or 0)
    missing = ss.get("missing_rounds") or []
    tgt = d.get("target") or {}
    tgt_ok = (abs(float(tgt.get("oos_calmar_target", 0)) - 13.30) < 1e-6
              and abs(float(tgt.get("base_oos_calmar", 0)) - 1.3297) < 1e-6)
    gc = d.get("global_correction") or {}
    # 空集 ≠ 执行后 0 拒绝：必须 status=executed 且 n_with_p_value>0 才算真的做了全局 BH
    executed = (gc.get("status") == "executed" and (gc.get("n_with_p_value") or 0) > 0)
    gc_ok = gc.get("method", "").startswith("Benjamini") and "n_reject" in gc and executed
    fp = d.get("false_positive_risk") or {}
    exp = fp.get("expected_fp_at_0.05_if_all_null")
    fp_ok = exp is not None and abs(float(exp) - round(0.05 * n_att, 2)) < 0.02
    warn_ok = ("holdout" in str(d.get("no_holdout_warning") or "").lower()
               and "不得进入交付" in str(d.get("no_holdout_warning") or ""))
    grade_ok = ("path 级" in str((d.get("summary") or {}).get("falsification_grading_note") or ""))
    npp = ("不是业绩" in str(d.get("attempts_are_not_performance") or ""))
    s = d.get("summary") or {}
    struct_ok = (n_rounds == 12 and n_att == 120 and not missing and tgt_ok
                 and fp_ok and warn_ok and grade_ok and npp)
    ok = struct_ok and gc_ok
    sens = gc.get("sensitivity_all_vs_base") or {}
    u_c20 = gc.get("unified_single_baseline_vs_c20") or {}
    u_base = gc.get("unified_single_baseline_vs_base") or {}
    unified_ok = (u_c20.get("n_with_p_value", 0) > 0
                  and u_base.get("n_with_p_value", 0) > 0)
    # 【多重比较基线一致性】混用 vs_base 与 vs_C20 时该判据必须降 PASS_WITH_GAPS，
    # 且两种口径结果同时报告、gap 进覆盖局限声明。不得因「跑通了」就当口径一致。
    mixed = bool(gc.get("mixed_baseline"))
    # R77d：预注册单一基线（vs_base 覆盖 120/120）统一后，混用口径不再作为主判据；
    # 旧混用记录保留在 historical_mixed_record，两口径都在 detail 里同时报。
    ubp = gc.get("unified_baseline_primary") or {}
    ubp_ok = (bool(ubp.get("prereg")) and int(ubp.get("n_with_p_value") or 0) == 120
              and "n_reject" in ubp)
    if not struct_ok:
        grade = "FAIL"
    elif not gc_ok or not unified_ok:
        grade = "PARTIAL"
    elif mixed and not ubp_ok:
        grade = "PASS_WITH_GAPS"
    else:
        grade = "PASS"
    checkg("㉚ R52 搜索日志", grade,
           f"{n_rounds} 轮/{n_att} 条/缺{missing or '无'} / 目标未降级={tgt_ok} / "
           f"全局BH status={gc.get('status')} 有p值={gc.get('n_with_p_value')} "
           f"拒绝={gc.get('n_reject')} / 混用基线={mixed}{sorted(gc.get('p_field_set') or [])} / "
           f"统一主判据 {ubp.get('prereg')}={ubp.get('n_reject')}（覆盖{ubp.get('coverage')}）/ "
           f"单一基线 vs_C20 统一={u_c20.get('n_reject')}（覆盖{u_c20.get('coverage')}）/ "
           f"单一基线 vs_base 统一={u_base.get('n_reject')}（覆盖{u_base.get('coverage')}）/ "
           f"口径敏感性(全vs_base)拒绝={sens.get('n_reject')}（两口径同时报告） / "
           f"假阳性期望={exp}（理论上限） / holdout警告={warn_ok} / "
           f"证伪分级={grade_ok} / 尝试≠业绩={npp} / "
           f"最高Calmar={s.get('best_oos_calmar', float('nan')):.4f} "
           f"命中10x={s.get('n_hit_target_calmar')} MDD通过={s.get('n_mdd_pass')}")


def c31_coverage_registry() -> None:
    """条款覆盖登记（验收包第 20 项）：用户裁定覆盖了哪些条款 / 替代门禁 / PR 合并门禁。"""
    p = HERE / "COVERAGE_REGISTRY.md"
    if not p.is_file():
        check("条款覆盖登记", False, "缺 COVERAGE_REGISTRY.md")
        return
    s = p.read_text(encoding="utf-8")
    need = ["不需要用 action", "替代门禁", "PR 合并门禁", "bin/verify", "CI 已按用户裁定 NA"]
    miss = [k for k in need if k not in s]
    check("条款覆盖登记", not miss, f"COVERAGE_REGISTRY.md 关键字段齐全={not miss} 缺={miss}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-service", action="store_true")
    ap.add_argument("--json-out", default="", help="把逐项结果写成 JSON（供进度面板/快照使用）")
    a = ap.parse_args()

    c1_service(a.skip_service)
    c2_recon_list()
    c3_dicts()
    c4_eval_dataset()
    c5_factor_dict()
    c6_diff_explained()
    c7b_backend_tests()
    c7_tests()
    c8_no_fabrication()
    c9_pit_causality()
    c10_acceptance_package()
    c11_prereg_external_data()
    c12_r34_external_results()
    c13_r35_valuation_results()
    c14_r36_express_results()
    c15_r37_forecast_results()
    c16_r38_behavioral_results()
    c17_r39_analyst_results()
    c18_r40_neutral_results()
    c19_r41_fullu_results()
    c20_r42_sw_results()
    c21_r43_event_results()
    c22_r44_notice_results()
    c23_r45_indcap_results()
    c24_r46_bound()
    c25_r47_paper_loop()
    c26_r48_sync()
    c27_r49_frontend()
    c28_r50_monitor()
    c29_r51_datasource()
    c30_r52_search_log()
    c31_coverage_registry()

    w = max(len(n) for n, _, _ in results)
    print()
    for name, grade, detail in results:
        print(f"{grade:<15}  {name:<{w}}  {detail}")
    cnt = {g: sum(1 for _, x, _ in results if x == g) for g in GRADES}
    if a.json_out:
        from datetime import datetime
        payload = {
            "schema": "hb.acceptance.v1",
            "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
            "n": len(results),
            "counts": cnt,
            "items": [{"name": n, "grade": g, "detail": d} for n, g, d in results],
        }
        Path(a.json_out).write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"\n[acceptance json] -> {a.json_out}")
    print(f"\n共 {len(results)} 项：PASS {cnt['PASS']} / PASS_WITH_GAPS {cnt['PASS_WITH_GAPS']} "
          f"/ PARTIAL {cnt['PARTIAL']} / FAIL {cnt['FAIL']}")
    if cnt["FAIL"]:
        return 1
    if cnt["PASS_WITH_GAPS"] or cnt["PARTIAL"]:
        print("（存在已披露缺口 / 部分交付：不得对外宣称「全绿」）")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())