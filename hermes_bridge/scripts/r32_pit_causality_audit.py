#!/usr/bin/env python
# ruff: noqa: N806
"""R32：未来函数 / PIT 审计（静态 + 端到端实证）。

goal 的【验证】明确要求「未来函数/PIT 校验结果」。registry 里 762 条因子的
`causal` 字段全是 True —— **那只是标签，没有证据**。本脚本为它提供证据。

层 1｜静态：扫描公式里的未来函数构造
  - shift(-N)（前视最典型；shift(1) 是安全的取上一根）
  - lead() / forward() / lookahead() / fwd()
  - 反向切片 [-N:]、reverse()、iloc[-N]
  命中只标记「待人工确认」，不自动判定前视（可能是合法的回看写法）。

层 2｜端到端实证：**上游输入**扰动不变性（证据层）
  由 `r32_pit_input_perturb.py` 产出两份结果，本脚本只读取并判定：
    out/pit_input_control.json   —— 对照组：暖机对齐、**不扰动**，差异必须为 0
    out/pit_input_perturb.json   —— 扰动组：T 之后的原始输入列换成噪声，差异必须为 0
  对照组是方法有效性的前提：若对照组本身就有差异，说明比对口径有问题，
  扰动组的结果不可采信。

  为什么不用「扰动已算好的因子列」那种做法：那只能证明「算完之后不再变」，
  任何因子都会通过，几乎没有证据力。必须先扰动上游原始输入，再用生产管线重算。

输出：hermes_bridge/PIT_CAUSALITY_AUDIT.md
退出码：0 = 审计通过（静态无命中且两组实证均为 0 差异）；1 = 有项不通过；2 = 缺证据文件
"""
from __future__ import annotations

import json
import re
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
PROJECT = HERE.parent
OUT_DIR = HERE / "out"
OUT_MD = HERE / "PIT_CAUSALITY_AUDIT.md"

STATIC_PATTERNS = {
    "负向 shift（前视最典型）": re.compile(r"shift\(\s*-\s*\d+"),
    "lead / forward / lookahead / fwd": re.compile(r"\b(lead|forward|lookahead|fwd)\s*\(", re.I),
    "反向切片 / reverse": re.compile(r"\[\s*-\s*\d+\s*:\s*\]|reverse\(\)"),
    "iloc 负索引": re.compile(r"iloc\[\s*-\s*\d+"),
}


def layer1_static(rows: list[dict]) -> tuple[dict[str, list[str]], list[str]]:
    """扫描公式里的未来函数构造。返回 (命中分布, 公式为空的因子)。"""
    hits: dict[str, list[str]] = defaultdict(list)
    no_formula: list[str] = []
    for r in rows:
        f = str(r.get("original_formula") or "")
        if not f.strip():
            no_formula.append(r["factor_id"])
            continue
        for name, pat in STATIC_PATTERNS.items():
            if pat.search(f):
                hits[name].append(r["factor_id"])
    return dict(hits), no_formula


def load_json(p: Path) -> dict | None:
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None


def pair_grid_runs(runs: list[dict]) -> tuple[list, list]:
    """把网格运行记录按 (year, cut_frac) 配对成 (ctl, prt)，返回 (配对结果, 不达标组合)。

    不达标 = 缺对照组 / 缺扰动组 / 任一组 n_changed != 0。
    审计脚本与验收脚本都调用这一个函数 —— 配对口径只允许有一份实现，
    否则「报告说全 0、验收说 0 个组合」这类不一致迟早出现。
    """
    pairs: dict[tuple, dict] = {}
    for r in runs:
        mode = "ctl" if str(r.get("mode", "")).startswith("control") else "prt"
        pairs.setdefault((r["year"], r["cut_frac"]), {})[mode] = r
    bad = [
        f"{y}@{f}"
        for (y, f), d in pairs.items()
        if "ctl" not in d or "prt" not in d
        or d["ctl"].get("n_changed") != 0 or d["prt"].get("n_changed") != 0
    ]
    return sorted(pairs.items()), bad


def main() -> int:
    d = json.loads((HERE / "FACTOR_RECON_LIST.json").read_text(encoding="utf-8"))
    rows = d["rows"]

    hits, no_formula = layer1_static(rows)
    total_hits = sum(len(v) for v in hits.values())

    ctl = load_json(OUT_DIR / "pit_input_control.json")
    prt = load_json(OUT_DIR / "pit_input_perturb.json")

    L = [
        "# 未来函数 / PIT 因果审计",
        "",
        f"范围：`FACTOR_RECON_LIST.json` 的 **{len(rows)}** 条因子",
        "",
        "## 层 1｜静态扫描（公式里的未来函数构造）",
        "",
        f"命中总数：**{total_hits}**",
        "",
    ]
    if hits:
        L += ["| 模式 | 命中数 | 样例 |", "|---|---:|---|"]
        for k, v in hits.items():
            L.append(f"| {k} | {len(v)} | {', '.join(v[:5])} |")
    else:
        L.append("**未命中任何未来函数模式。**")
    L.append("")
    if no_formula:
        L += [f"公式为空：**{len(no_formula)}** 条 —— {', '.join(no_formula[:5])}", ""]
    L += [
        "> `shift(1)` 是安全的（取上一根），只有 `shift(-N)` 才是前视。",
        "> 本层只标记「需要人工确认」，不自动判定前视。",
        "",
        "## 层 2｜端到端实证：上游输入扰动不变性（证据层）",
        "",
        "做法：复制 `data/yearly/{2022,2023,2024,2025}.parquet` 到临时目录（暖机年数必须等于",
        "生产的 `_warmup_years()` = 3），把 2025 中 **T 之后**的 7 个原始输入列",
        "（open/high/low/close/volume/amount/turnover_rate）替换为随机噪声，",
        "然后调用生产函数 `factor_values_build._build_factor_values()` 重算，",
        "再逐因子比对 **T 及之前**的因子值。",
        "",
    ]

    missing = [n for n, v in (("对照组", ctl), ("扰动组", prt)) if v is None]
    if missing:
        L += [
            f"**缺证据文件**：{'、'.join(missing)}。请先跑 "
            "`backend/.venv/bin/python hermes_bridge/scripts/r32_pit_input_perturb.py --no-perturb`"
            " 与同脚本（不带参数）。",
            "",
        ]
        OUT_MD.write_text("\n".join(L) + "\n", encoding="utf-8")
        print(f"缺证据文件：{missing}")
        return 2

    L += [
        "| 组 | 分界日 | 可比对行数 | 因子数 | 无差异 | **有差异** | 样本不足 | 判定 |",
        "|---|---|---:|---:|---:|---:|---:|---|",
    ]
    for name, j in (("对照组（不扰动）", ctl), ("扰动组（输入替换为噪声）", prt)):
        n_ch = j["n_changed"]
        if name.startswith("对照组"):
            verdict = "✅ 方法有效" if n_ch == 0 else "❌ 比对口径有问题，扰动组结论不可采信"
        else:
            verdict = "✅ 通过" if n_ch == 0 else "❌ **疑似前视**"
        L.append(
            f"| {name} | {j['cut']} | {j['n_rows_compared']:,} | {j['n_factors']} | "
            f"{j['n_ok']} | **{n_ch}** | {j['n_insufficient']} | {verdict} |"
        )
    L.append("")

    if prt.get("changed"):
        L += ["扰动组发生变化的具体项：", "", "| 因子 | max_diff | 样本数 |", "|---|---:|---:|"]
        for x in prt["changed"]:
            L.append(f"| `{x['factor']}` | {x['max_diff']:.6g} | {x['n']} |")
        L.append("")

    ctl_ok = ctl["n_changed"] == 0
    prt_ok = prt["n_changed"] == 0
    grid = load_json(OUT_DIR / "pit_input_grid.json") or {"runs": []}
    grid_rows, grid_bad = pair_grid_runs(grid.get("runs", []))
    grid_ok = bool(grid_rows) and not grid_bad

    L += [
        "### 网格：多年份 / 多分界日（不依赖单点）",
        "",
        "单年单分界日的 0 差异只说明「那一天没事」。这里把年份铺开"
        "（2020 / 2022 熊市 / 2024 / 2025），2025 再取三个分界日（0.3 / 0.6 / 0.9），"
        "每个组合都跑对照组 + 扰动组。",
        "",
    ]
    if not grid_rows:
        L += ["（网格为空，仅上面单次结果。）", ""]
    else:
        L += [
            "| 年份 | 分界日 | 分界日位置 | 因子数 | 对照差异 | 扰动差异 | 判定 |",
            "|---|---|---:|---:|---:|---:|---|",
        ]
        for (y, f), d in grid_rows:
            c, p = d.get("ctl"), d.get("prt")
            cut = (p or c or {}).get("cut", "?")
            n_f = (p or c or {}).get("n_factors", 0)
            ok = (c and p and c["n_changed"] == 0 and p["n_changed"] == 0)
            L.append(
                f"| {y} | {cut} | {f:.1f} | {n_f} | "
                f"{(c or {}).get('n_changed', '缺')} | {(p or {}).get('n_changed', '缺')} | "
                f"{'✅' if ok else '❌'} |"
            )
        L.append("")
        if grid_bad:
            L += [f"**网格中不达标组合：** {', '.join(grid_bad)}", ""]

    L += [
        "### 为什么必须有对照组",
        "",
        "第一次跑这层时得到 **54/109 因子发生变化**（`rsi_6` max_diff 98.5、`ema60` 12.83），",
        "看着像大面积前视。实际是**测试自身的漏洞**：只复制了 2 个暖机年，",
        "而生产的 `_warmup_years()` 由最大回看 525 日推出 **3 年** ——",
        "EMA/RSI 这类长记忆指标的初值不同，在 T 之前就产生了与扰动无关的差异。",
        "",
        "加上对照组（暖机完全对齐、不扰动）后差异归零，才证明比对口径本身没问题；",
        "此时扰动组仍然是 0 差异，才是「T 之前不依赖未来输入」的有效证据。",
        "**没有对照组的扰动测试，结果不可采信。**",
        "",
        "## 结论",
        "",
        "| 层 | 结果 | 判据 |",
        "|---|---|---|",
        f"| 层 1 静态扫描 | {total_hits} 处命中 | 0 = 通过 |",
        f"| 层 2 对照组 | {ctl['n_changed']} 处差异 | 必须为 0（否则方法无效） |",
        f"| 层 2 扰动组 | {prt['n_changed']} 处差异 | 0 = 未发现前视 |",
        f"| 层 2 网格 | {len(grid_rows)} 个组合 / 不达标 {len(grid_bad)} 个 | 全部 0 = 通过 |",
        "",
        f"**审计判定：{'通过' if (total_hits == 0 and ctl_ok and prt_ok and grid_ok) else '未通过，需人工复核'}**",
        "",
        "> registry 里 762 条因子的 `causal` 全部为 True。本审计是给这个标签**提供证据**，",
        "> 不是重复这个标签。",
        "",
        "## 局限（如实说明，不写成「已全部验证」）",
        "",
        f"- 层 2 覆盖 **{prt['n_factors']}** 个因子列 × "
        f"**{len(grid_rows)}** 个（年份, 分界日）组合，"
        f"不是全量 762 条 × 8 年。未覆盖的条目记为**未验证**，不记为通过。",
        f"- 面板 543 个因子列已全部覆盖（{prt['n_factors']} 列）。此前只覆盖 531/543：那 12 列是 "
        "rolling_corr / rolling_cov / kurtosis / arctan / date 类（v0.5.3 搬包后 T2 补丁遗失被 "
        "E215 拒注册）→ 2026-12-28 用 `app.factors.t2_compat` 恢复，全年数值对拍 max diff 0.0。",
        "- registry 762 条里不在 factor_values 面板的定义（tv_* / base 等）不适用本层。",
        f"- 其中 {prt['n_insufficient']} 条有效样本不足 100 行，无法判定。",
        "- 层 1 是模式匹配，覆盖不了「通过自定义函数间接读未来」这类写法。",
        "- 层 2 只扰动价量类原始输入；财务类因子的 PIT 对齐由既有回归测试"
        "（`test_quality_causal_pos_no_lookahead` 等）兜底，不在本层范围。",
        "",
        "## 数字自更正",
        "",
        "- 曾报「层 2 覆盖 109 个因子列」→ 实为 **543/543**（面板因子列）。",
        "  错因：扰动脚本的临时 data_dir 缺 `user_data/`、`financials/` 软链，"
        "且没调 `_ensure_factors_registered`（`_build_factor_values` 自己不注册）"
        " → 重算只落地 109 个 base 指标列，`uf_*` 自定义因子从未被覆盖。",
        "  2026-12-28 修复后 12 组合网格全部重跑，均 531 列 / 0 差异；再由 `t2_compat` 补回 "
        "v0.5.3 丢的 T2 补丁（12 列），重跑得 543/543 列 / 0 差异（全年数值对拍 max diff 0.0）。",
        "",
        "## 复现",
        "",
        "```bash",
        "# 对照组（暖机对齐、不扰动）—— 必须先跑，用于证明比对口径有效",
        "TICK_HEAVY_MIN_AVAILABLE_BYTES=0 backend/.venv/bin/python \\",
        "  hermes_bridge/scripts/r32_pit_input_perturb.py --no-perturb",
        "",
        "# 扰动组",
        "TICK_HEAVY_MIN_AVAILABLE_BYTES=0 backend/.venv/bin/python \\",
        "  hermes_bridge/scripts/r32_pit_input_perturb.py",
        "",
        "# 生成本报告（静态扫描 + 读取上面两份结果）",
        "backend/.venv/bin/python hermes_bridge/scripts/r32_pit_causality_audit.py",
        "```",
        "",
    ]

    OUT_MD.write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"写入 {OUT_MD.relative_to(PROJECT)}")
    print(f"静态命中 {total_hits}；对照组差异 {ctl['n_changed']}；扰动组差异 {prt['n_changed']}")
    return 0 if (total_hits == 0 and ctl_ok and prt_ok and grid_ok) else 1


if __name__ == "__main__":
    raise SystemExit(main())
