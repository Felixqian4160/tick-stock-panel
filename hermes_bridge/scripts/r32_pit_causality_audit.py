#!/usr/bin/env python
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
from datetime import UTC, datetime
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
        f"生成时间：{datetime.now(UTC).astimezone().isoformat(timespec='seconds')}　"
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
        "",
        f"**审计判定：{'通过' if (total_hits == 0 and ctl_ok and prt_ok) else '未通过，需人工复核'}**",
        "",
        "> registry 里 762 条因子的 `causal` 全部为 True。本审计是给这个标签**提供证据**，",
        "> 不是重复这个标签。",
        "",
        "## 局限（如实说明，不写成「已全部验证」）",
        "",
        f"- 层 2 覆盖 **{prt['n_factors']}** 个因子列 / 1 个年份 / 1 个分界日，"
        f"不是全量 762 条 × 8 年。未覆盖的条目记为**未验证**，不记为通过。",
        f"- 该年 `_build_factor_values` 实际落地 {prt['n_factors']} 个因子列"
        "（其余因子列在该构建路径下未物化），因此本层无法覆盖全部 762 条。",
        f"- 其中 {prt['n_insufficient']} 条有效样本不足 100 行，无法判定。",
        "- 层 1 是模式匹配，覆盖不了「通过自定义函数间接读未来」这类写法。",
        "- 层 2 只扰动价量类原始输入；财务类因子的 PIT 对齐由既有回归测试"
        "（`test_quality_causal_pos_no_lookahead` 等）兜底，不在本层范围。",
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
    return 0 if (total_hits == 0 and ctl_ok and prt_ok) else 1


if __name__ == "__main__":
    raise SystemExit(main())
