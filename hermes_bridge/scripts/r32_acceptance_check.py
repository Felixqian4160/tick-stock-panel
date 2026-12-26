#!/usr/bin/env python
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
import json
import re
import sys
import urllib.request
from pathlib import Path

import polars as pl

HERE = Path(__file__).resolve().parents[1]
PROJECT = HERE.parent

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str) -> None:
    results.append((name, bool(ok), detail))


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
    ok = m["n_tables"] == 19 and m["n_fields"] > 700 and val.get("ok") is True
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
    import subprocess
    r = subprocess.run(
        [sys.executable, "-m", "pytest", "hermes_bridge/tests", "-q", "-p", "no:cacheprovider"],
        cwd=PROJECT, capture_output=True, text=True, timeout=900,
        env={**__import__("os").environ, "TICK_HEAVY_MIN_AVAILABLE_BYTES": "0"},
    )
    tail = (r.stdout or "").strip().splitlines()[-1] if r.stdout else ""
    m = re.search(r"(\d+) passed", tail)
    npass = int(m.group(1)) if m else 0
    ok = r.returncode == 0 and npass >= 1300
    check("⑦ 核心功能未破坏", ok, tail or r.stderr[-200:])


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
    from r32_pit_causality_audit import pair_grid_runs  # noqa: E402

    grid_p = HERE / "out" / "pit_input_grid.json"
    grid = json.loads(grid_p.read_text(encoding="utf-8")) if grid_p.is_file() else {"runs": []}
    pairs, bad = pair_grid_runs(grid.get("runs", []))
    grid_ok = bool(pairs) and not bad

    check("⑨ 未来函数/PIT", static_ok and ctl_ok and prt_ok and grid_ok,
          f"静态命中 0={static_ok}；基准对照 {ctl['n_changed']}/扰动 {prt['n_changed']}；"
          f"网格 {len(pairs)} 组合全 0={grid_ok}（不达标 {bad or 0}）；"
          f"覆盖 {prt['n_factors']} 个因子列（非全量 762，报告已注明）")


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
    names = ("ACCEPTANCE_PACKAGE_R33.md", "ACCEPTANCE_PACKAGE_R35.md",
             "ACCEPTANCE_PACKAGE_R36.md", "ACCEPTANCE_PACKAGE_R37.md",
             "ACCEPTANCE_PACKAGE_R38.md", "ACCEPTANCE_PACKAGE_R39.md",
             "ACCEPTANCE_PACKAGE_R40.md", "ACCEPTANCE_PACKAGE_R41.md",
             "ACCEPTANCE_PACKAGE_R42.md", "ACCEPTANCE_PACKAGE_R43.md",
             "ACCEPTANCE_PACKAGE_R44.md",
             "ACCEPTANCE_PACKAGE_R45.md",
             "ACCEPTANCE_PACKAGE_R46.md")
    details, ok = [], True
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


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-service", action="store_true")
    a = ap.parse_args()

    c1_service(a.skip_service)
    c2_recon_list()
    c3_dicts()
    c4_eval_dataset()
    c5_factor_dict()
    c6_diff_explained()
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

    w = max(len(n) for n, _, _ in results)
    print()
    for name, ok, detail in results:
        print(f"{'PASS' if ok else 'FAIL'}  {name:<{w}}  {detail}")
    nfail = sum(1 for _, ok, _ in results if not ok)
    print(f"\n{len(results) - nfail}/{len(results)} 项通过")
    return 0 if nfail == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
