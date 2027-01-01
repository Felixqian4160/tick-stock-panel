# 审计 + 扩大适用性 + TSP 复现（v2，已按评审意见重排）

> 计划路径：`.hermes/plans/2026-12-18_090000-audit-expand-applicability-tsp-profit-v2.md`
> 工作目录（下文所有相对路径以此为根）：`/media/felix/f/quant/tsp/tick-stock-panel/hermes_bridge/`
> TSP 仓库根：`/media/felix/f/quant/tsp/tick-stock-panel/`　解释器：`../backend/.venv/bin/python`
> 基线 commit：`ef7a9c9c`（v0.4.4）

---

## 本轮对 v1 的修订（逐条对应评审）

| # | v1 问题 | v2 修正 |
|---|---|---|
| 1 | 把「审计」做成适用性审计，漏掉结论复核 | 新增 **Phase 0.5**，产出 `AUDIT_REPRO.md`：独立重跑定稿数字、逐相位达标判定、双超 (b) 敏感性（成本 ±20% / OOS 切三段 / 5 相位分别比） |
| 2 | Phase 2 先造 1900 分区才验证假设 | 新增 **T2.0 最小探针**：只用 TSP 已有的 `ext_regime_score`（4114 分区，零新写）验证 `entry_filters` 是否被求值，确认后才造全量 |
| 3 | Goal 没写清 TSP 复现是近似 | Goal 明确：TSP 侧复现 **打分腿 + 闸门 + 等权**，逆波动加权不可表达，标注「近似」；并要求报告不得宣称定稿策略被完整验证 |
| 4 | 硬约束与写 `data/ext_data/` 自相矛盾 | 硬约束新增白名单：**仅允许写 `data/ext_data/hb_r7_gate/`**，其余 TSP 数据目录只读 |
| 5 | `r8_turnover.py` 成本双重计数 | 公式改为 `ann_turn * COST_RT`（`COST_RT` 已是往返），并加断言 `one_way=1.0, hold=20 → 1.764%` |
| 6 | `r8_gate_ext.py` 代码与注释矛盾（未 `.drop("date")`） | 抽出 `write_partition()`，代码里就不构造 date 列；测试改为**读回磁盘文件**断言列名 |
| 7 | 没做「继续优化迭代」 | 新增 **Phase 3**：R8-A 相位一致性（目标 5/5 相位单独达标）、R8-B 暴露形状变体冲 B 档 |

**评审中提到但需更正的几点（有实测依据，不是辩护）**：

- 「T0.2 期望 73 PASS 是错的，应为 55 PASS」→ 刚实测：`bash bin/verify` = **73 PASS / 0 FAIL / 0 SKIPED**。55 是 R7 之前的值，R7 与适用性检查已把它推到 73。v2 仍不写死数字，改为把基线输出存盘后 diff。
- 「`r7_tsp_nogate.json` 是否存在」→ 存在，结构是 `{"stats": {...}, "trades": [...]}`，`n_trades` 在 **`stats` 里**（值 1150）。v1 的 verify 片段读错层级，v2 修正。
- 「`entry_filters` 结构未验证」→ 已验证：`EntryFilters`（`extra="forbid"`）= `market: list[ExtensionEntryCondition]`，条件字段为 `table_id / field / op / value`，`op ∈ {>,>=,<,<=,==,!=,contains}`，`value` 必须是**字符串**。v1 的结构正确。
- 「`market_level` 字段名未验证」→ 已验证：`data/ext_data/ext_regime_score/config.json` 里确有 `"market_level": true`。
- 「`r7_phase.gate/smooth`、`build_score.load_close_mv`、`r7_capacity.load_adtv` 签名」→ 已核对：`smooth(x, n)`、`gate(b20, mom, l1=L1)`、`load_close_mv(dates, symbols)`、`load_adtv(dates, syms)`。v1 调用正确。
- 「`holding_days` 语义」→ 请求参数 `holding_days` 对 custom 策略**无效**，生效的是策略文件里的 `MAX_HOLD_DAYS`（`custom_hb_r7_full.py:28 = 20`）。v2 明确不再传这个参数。
- 「`t % 20 == 0` 含义」→ `t` 是 score 矩阵的**行索引**（= 交易日索引）；矩阵 `(1927, 1337)`，日期 `2019-01-02 ~ 2026-12-11`；宽度是 **1337 列**（不是 813），宇宙靠 score 非 NaN 隐式表达。5 个相位的调仓条件是 `(t - offset) % 20 == 0`。

---

## Goal

三件事，缺一不算完成：

1. **审计**：独立重算核验上一轮结论（`AUDIT_REPRO.md`），并审计真实资金下的可用边界（`AUDIT_R8.md`）。
2. **继续优化**：至少尝试提高相位一致性（目标 5/5 相位单独达标）与重试 B 档，每轮只改一维、逐轮判定。
3. **TSP 复现（近似口径）**：把「打分腿 + 双闸门」跑进 TSP 原生回测。

> ⚠️ **口径声明（写进所有报告）**：TSP 侧复现的是 **打分腿 + 闸门 + 等权** 版本。
> **逆波动加权在 TSP 不可表达**（`simulator.py:2536` 把单票金额钳在 `equity*max_exposure/max_positions`，
> 仓库无 `max_position_pct`），因此 TSP 复现对应的是定稿策略的**消融版本**（R7 中 Calmar 2.198 vs 2.285）。
> 任何报告**不得**写「TSP 已验证定稿策略」。

---

## Current context / assumptions

**定稿策略口径（R7-1，冻结，不参与本轮调参）**

| 组件 | 取值 |
|---|---|
| 打分 | `out/_score_icw_w20.npy`，shape `(1927, 1337)`，w20 / K25 / L120 / lag21 的 \|IC\| 加权复合分 |
| 宇宙 | score 非 NaN（最小市值 150 ∩ 813 池），候选 26~149，中位 46 |
| 持仓 | M=50，**逆波动 1/vol60 加权**，持有 20 交易日 |
| 暴露 | `w = min(breadth20 阶梯, mom60 阶梯)`，l1=0.30 → `{0, 0.3, 1.0}`，均值 0.342 |
| 组合 | 相位分散：5 个 offset 各 1/5 资金，收益序列合并 |
| 成本 | `COST_RATE = (0.0002 + 0.0005) * 2 = 0.0014`（往返，已含双边） |
| 基准成绩 | OOS(2025-01-01~2026-12-11) +15.53% / −6.23% / Sharpe 1.459 / Calmar 2.492 |

**已核实的 TSP 现状**

- ✅ `hb_r7_score` 已在 TSP（1656 分区，`market_level: false`），`custom_hb_r7_full` 在用；
  无闸门消融 TSP 22.94%/−23.81%（1150 笔）vs 模拟器 b1 20.41%/−24.10%。
- ❌ 逆波动加权：不可表达（同上）。
- ❌ 每日暴露缩放：`_apply_position_policy` 只在买入时调用，已有持仓不减仓。
- ⚠️ **闸门通道**：`entry_filters` 是 `StrategyBacktestRequest` 的正式字段（`api/backtest.py:380`）；
  我们的 custom 策略声明了 `filter_history` → 走 **panel 路径** →
  `strategy.py:2114` 处 `panel_entry_filter(...)` 会被调用；`market_pass` 用
  `calendar().previous_date` 取 **T-1**（`entry_inputs.py:196-208`）。
  **静态读代码看起来通，但必须实测（T2.0）。**

**硬约束（违反即回滚）**

- 纯多头、无杠杆、允许现金 0~100%；IS(2020-01-01~2024-12-31) 只选参、OOS(2025-01-01~2026-12-11) 只判定；
  5-offset 取均值不取最优。
- 只改 `hermes_bridge/` 内文件；**不写 `~/.hermes/`**。
- **TSP 写入白名单（本轮唯一新增权限）**：仅允许写 `data/ext_data/hb_r7_gate/`（T2.0 探针**不写**，用已有表）。
  其余 TSP 数据目录一律只读；`backend/app`、`backend/tests` 已跟踪文件零改动。
- 禁止真实下单、禁止接券商；paper 账户写入**默认代码级拒绝**，须 `--commit` + `--i-understand-irreversible` 双开关。

---

## Architecture

先证明「结论是真的」，再证明「能执行」，最后才投入全量数据与优化。

```
Phase 0   基线快照（防改坏）
Phase 0.5 结论复核审计  → AUDIT_REPRO.md      ← v2 新增，回答"上一轮的达标是真的吗"
Phase 1   适用性审计    → AUDIT_R8.md          ← 回答"真金白银能跑多大"
Phase 2   TSP 闸门：2.0 探针 → 2.1 全量 → 2.2 接线 → 2.3 对照
Phase 3   继续优化：3.A 相位一致性 / 3.B B 档重试
Phase 4   落地：整手感知指令 + paper 影子（dry-run）
Phase 5   文档与验收
```

**顺序铁律**：Phase 0.5 出结论前不动 Phase 2；T2.0 出结论前不写全量分区；Phase 3 只在 Phase 0.5 判定为「均值达标」后才允许做。

---

## Step-by-step tasks

### Phase 0 — 基线快照

**T0.1 指纹 + 验收基线**

```bash
cd /media/felix/f/quant/tsp/tick-stock-panel/hermes_bridge
mkdir -p out/snapshots
sha256sum out/_score_icw_w20.npy out/_cache_ret.npy out/_r5_breadth_raw.npy out/_r5_mom60.npy \
  > out/snapshots/r8_baseline_$(date +%Y%m%d_%H%M).sha256
git -C .. rev-parse HEAD
bash bin/verify 2>&1 | tail -3 | tee out/snapshots/r8_verify_baseline.txt
```

期望：4 行 sha256、commit `ef7a9c9c...`、`0 FAIL` + `验收通过 ✓`。
**不要写死 PASS 数字**——把实际输出存进 `out/snapshots/r8_verify_baseline.txt`，后续用 diff 对比。

---

### Phase 0.5 — 结论复核审计（v2 新增，产出 `AUDIT_REPRO.md`）

> 目的：回答「上一轮说的 A 档、双超、5 相位，到底是不是真的」。
> **复用** `scripts/audit_r7.py` 的独立实现（`simulate_indep` / `build_weight_matrix` / `gate_indep` /
> `exposure_indep` / `load_breadth_mom_indep`），**不要重写**——那是已经验证过与主实现差 ~1e-14 的第二实现。

#### T0.5.1 重跑独立审计（不改代码，只确认结论仍成立）

```bash
../backend/.venv/bin/python scripts/audit_r7.py 2>&1 | tail -20
```

期望关键行（与 R7 时一致）：
- `[A1] 重建 rc=0 bitwise=True`
- `[A2] 独立 OOS +0.1554/-0.0680 C=2.285 | 报告 +0.1554/-0.0680`
- `逐相位通过 A 档 1/5`
- `[A3] 边际 Calmar +0.107 / CAGR +0.27pp | 成本敏感性 [...] | 分段 [...]`

**若 `[A2]` 与报告不一致** → 立刻停，说明基线漂移，写进 `AUDIT_REPRO.md` 的「基线漂移」章节。

#### T0.5.2 相位一致性判定（写死判据）

**新增** `scripts/r8_repro_phase.py`（TDD）：

先写 `tests/test_r8_repro_phase.py`：

```python
"""R8：相位一致性判定必须是「5 相位各自达标」而不是「均值达标」。"""
from __future__ import annotations

import sys
from pathlib import Path

BRIDGE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BRIDGE / "scripts"))


def test_phase_pass_requires_all_five():
    from r8_repro_phase import judge_phases

    ok = [{"cagr": 0.16, "mdd": -0.07}] * 5
    assert judge_phases(ok, cagr_min=0.15, mdd_max=0.08)["all_pass"] is True
    # 只有均值达标、个别相位不达标 → 必须判 False
    mixed = ok[:4] + [{"cagr": 0.1285, "mdd": -0.0614}]
    v = judge_phases(mixed, cagr_min=0.15, mdd_max=0.08)
    assert v["all_pass"] is False
    assert v["n_pass"] == 4
    assert v["failed_offsets"] == [4]
    assert v["verdict"] == "均值达标，非全相位达标"


def test_verdict_labels_are_exhaustive():
    from r8_repro_phase import judge_phases

    assert judge_phases([{"cagr": 0.2, "mdd": -0.05}] * 5, 0.15, 0.08)["verdict"] == "全相位达标"
    assert judge_phases([{"cagr": 0.01, "mdd": -0.05}] * 5, 0.15, 0.08)["verdict"] == "全相位不达标"
```

实现 `scripts/r8_repro_phase.py`：

```python
"""R8 审计①（结论复核）：逐相位是否各自满足 A 档（CAGR>=15% 且 |MDD|<=8%）。

输出 out/r8_repro_phase.json，供 AUDIT_REPRO.md 引用。
用法：../backend/.venv/bin/python scripts/r8_repro_phase.py
"""
from __future__ import annotations

import json
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "out"
A_CAGR, A_MDD = 0.15, 0.08


def judge_phases(rows: list[dict], cagr_min: float, mdd_max: float) -> dict:
    """rows: [{'cagr': x, 'mdd': y(负数)}, ...]，按 offset 顺序。"""
    passed = [abs(r["mdd"]) <= mdd_max and r["cagr"] >= cagr_min for r in rows]
    n_pass = int(sum(passed))
    failed = [i for i, p in enumerate(passed) if not p]
    if n_pass == len(rows):
        verdict = "全相位达标"
    elif n_pass == 0:
        verdict = "全相位不达标"
    else:
        verdict = "均值达标，非全相位达标"
    return {"n_phases": len(rows), "n_pass": n_pass, "all_pass": n_pass == len(rows),
            "failed_offsets": failed, "verdict": verdict,
            "per_phase": [{"offset": i, **r, "pass": bool(p)}
                          for i, (r, p) in enumerate(zip(rows, passed, strict=True))]}


def main() -> int:
    src = json.loads((OUT / "r7_phase.json").read_text(encoding="utf-8"))
    rows = [{"cagr": p["cagr"], "mdd": p["mdd"]}
            for p in src["old_indep_mean"]["per_offset"]]
    v = judge_phases(rows, A_CAGR, A_MDD)
    (OUT / "r8_repro_phase.json").write_text(
        json.dumps(v, ensure_ascii=False, indent=2, default=float), encoding="utf-8")
    for p in v["per_phase"]:
        print(f"  offset{p['offset']}: CAGR {p['cagr']:+.2%} / MDD {p['mdd']:+.2%}"
              f" → {'达标' if p['pass'] else '不达标'}", flush=True)
    print(f"[判定] {v['verdict']}（{v['n_pass']}/{v['n_phases']}）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

**`out/r7_phase.json` 的实际结构（已核实，照抄）**：顶层键为
`round / change / phase_corr_mean / phase_corr_min / old_indep_mean / new_blend / leave_one_phase /
loo_all_above_old / bench_a / ablation_equal_weight_blend / beats_a / beats_b / fitness_old /
fitness_new / improved / verdict`。逐相位数组在 **`old_indep_mean.per_offset`**（5 个元素，
字段 `offset / cagr / mdd / sharpe / calmar`），**不是**顶层 `per_offset`。

**预期输出（已按现有 json 预先算好，实现正确即应逐字吻合）**：

```
  offset0: CAGR +15.57% / MDD -6.44% → 达标
  offset1: CAGR +22.32% / MDD -8.15% → 不达标      ← MDD 超 8%
  offset2: CAGR +13.69% / MDD -6.69% → 不达标      ← CAGR 低于 15%
  offset3: CAGR +12.85% / MDD -6.14% → 不达标
  offset4: CAGR +13.26% / MDD -6.58% → 不达标
[判定] 均值达标，非全相位达标（1/5）
```

验证：`../backend/.venv/bin/python -m pytest tests/test_r8_repro_phase.py -q` → `2 passed`。

#### T0.5.3 双超 (b) 敏感性测试

**新增** `scripts/r8_repro_dual.py`，做三组敏感性，全部**只判定不改参**：

1. **成本 ±20%**：`COST_RATE ∈ {0.00112, 0.0014, 0.00168}` 下，定稿 vs 等权消融的 Calmar 差是否仍 > 0。
2. **OOS 切三段**：`2025-01-01~2025-06-30` / `2025-07-01~2025-12-31` / `2026-01-01~2026-12-11`，逐段比。
3. **5 相位各自比**：每个 offset 单独算「定稿 Calmar − 消融 Calmar」，看是否 5/5 都为正。

判据（写死）：

```python
STABLE = (all_cost_positive and all_phase_positive and n_segments_positive >= 2)
verdict = "双超稳健" if STABLE else "双超不稳健"
```

复用 `audit_r7.py` 的 `eval_full(mode="invvol")` vs `eval_full(mode="equal")`。

验证：

```bash
../backend/.venv/bin/python scripts/r8_repro_dual.py
```

期望输出形如：

```
[成本 ±20%] 边际 Calmar: +0.108 / +0.107 / +0.106  → 同号 3/3
[OOS 三段]  边际 Calmar: +0.21 / -0.05 / +0.14     → 正 2/3
[逐相位]    5 相位边际: +0.09/+0.03/+0.11/+0.06/+0.08 → 正 5/5
[判定] 双超不稳健（分段 2/3，边际薄）
```

（具体数字以实测为准；**若逐相位出现负值，必须原文记录，不许取平均掩盖**。）

#### T0.5.4 写 `AUDIT_REPRO.md`

五节：① 基线指纹与 commit；② 定稿数字独立重算（bitwise 判定）；③ 相位一致性判定（引 `r8_repro_phase.json`）；
④ 双超 (b) 敏感性（引 `r8_repro_dual.json`，逐项列数字）；⑤ 结论——**必须出现以下三选一的明确表述**：

- 「A 档：**均值达标，非全相位达标**（1/5 相位单独达标）」——按 R7 已知结果，这是预期判定；
- 「双超 (b)：**不稳健**（分段 / 逐相位存在反转）」或「稳健（三项全正）」；
- 「暴露层 TSP 未验证 → 由 Phase 2 处理，本轮未完成前不得宣称 A 档已在生产引擎验证」。

提交：`git commit -m "R8 audit: independent re-verification of R7 conclusions (phase consistency + dual-superiority sensitivity)"`

---

### Phase 1 — 适用性审计

#### T1.1 整手可行性（TDD）

**测试** `tests/test_r8_lot.py`：

```python
"""R8 适用性①：整手约束下的真实可执行性。"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")

BRIDGE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BRIDGE / "scripts"))


def test_lot_shares_floors_to_100():
    from r8_lot_audit import lot_shares

    assert lot_shares(3420.0, 50.0) == 0        # 68 股 → 0
    assert lot_shares(3420.0, 20.0) == 100      # 171 股 → 100
    assert lot_shares(10000.0, 9.99) == 1000    # 1001 股 → 1000
    assert lot_shares(0.0, 10.0) == 0
    assert lot_shares(1000.0, float("nan")) == 0
    assert lot_shares(1000.0, 0.0) == 0


def test_effective_exposure_counts_unaffordable():
    from r8_lot_audit import effective_exposure

    a = effective_exposure(500_000.0, 0.342, 50, np.full(50, 50.0))
    assert a["n_unaffordable"] == 50 and a["achieved_w"] == 0.0
    b = effective_exposure(500_000.0, 0.342, 50, np.full(50, 1.0))
    assert b["n_unaffordable"] == 0 and 0.30 < b["achieved_w"] <= 0.342
```

实现 `scripts/r8_lot_audit.py`（核心函数，`main()` 扫 6 档资金 50万/100万/300万/500万/1000万/2000万 ×
全部调仓日，输出 `out/r8_lot.json`）：

```python
def lot_shares(target_value: float, price: float) -> int:
    """100 股整手向下取整；买不起返回 0。"""
    if not (np.isfinite(price) and price > 0 and np.isfinite(target_value) and target_value > 0):
        return 0
    return int(np.floor(target_value / price / 100.0)) * 100


def effective_exposure(capital: float, target_w: float, m_pos: int, prices: np.ndarray) -> dict:
    per = capital * target_w / m_pos
    px = np.where(np.isfinite(prices) & (prices > 0), prices, np.nan)
    shares = np.array([lot_shares(per, p) for p in px], dtype=float)
    value = float(np.nansum(shares * px))
    return {"achieved_w": value / capital if capital > 0 else 0.0,
            "n_unaffordable": int((shares == 0).sum()), "n_total": int(px.size),
            "min_ticket": float(per)}
```

**判读**：若 50 万档 `achieved_w_mean / nominal_w_mean < 0.85` → **「50 万可跑」不成立**，
立即改写 `APPLICABILITY.md` 资金下界（不许调参掩盖）。

#### T1.2 容量（真实 ADTV）

`scripts/r8_capacity2.py`：复用 `r7_capacity.load_adtv`（已核实签名 `load_adtv(dates, syms)`，
返回 20 日均额、滞后 1 日），按单笔占 ADTV 5%/10%/20% × **25 分位**反解可承载资金，输出 `out/r8_capacity2.json`。
报告必须写明用的是 25 分位（与中位相差约 1.7 倍）。

#### T1.3 换手与成本（v1 公式已修正）

**测试** `tests/test_r8_turnover.py`（新增一条锁定成本不双算）：

```python
def test_annual_cost_drag_uses_round_trip_rate_directly():
    from r8_turnover import annual_cost_drag

    # 100% 换手、20 日持有、COST_RT=0.0014（已是往返）→ 12.6 × 0.0014 = 1.764%
    assert abs(annual_cost_drag(one_way=1.0, hold=20, cost_rt=0.0014) - 0.01764) < 1e-9
    assert abs(annual_cost_drag(one_way=0.5, hold=20, cost_rt=0.0014) - 0.00882) < 1e-9
```

实现 `scripts/r8_turnover.py`：

```python
def annual_cost_drag(one_way: float, hold: int, cost_rt: float) -> float:
    """年化成本拖累。cost_rt 是往返成本，one_way 是单次换仓换掉的仓位比例。"""
    return (252.0 / hold) * one_way * cost_rt
```

并从 score 矩阵实测 `one_way`（相邻调仓期 top-50 的更换比例），输出 `out/r8_turnover.json`，
含 `one_way_mean`、`annual_one_way_turnover`、`annual_cost_drag`，以及与
「回测里无条件按 100% 换手扣 `COST_RATE`」的口径差异（**回测更保守**，要写清楚）。

验证：`../backend/.venv/bin/python -m pytest tests/test_r8_turnover.py -q` → passed；
跑 `scripts/r8_turnover.py` → 打印一行换手 + 成本拖累。

---

### Phase 2 — TSP 闸门（先探针，后全量）

#### T2.0 最小探针：`entry_filters` 到底会不会被求值（**零新写 TSP 数据**）

用**已有的** `ext_regime_score`（4114 分区，`market_level: true`，字段 `regime_score` float）做两个对照：

- **探针 A（恒假）**：`{"table_id": "ext_regime_score", "field": "regime_score", "op": "<", "value": "-1e9"}`
- **探针 B（恒真）**：`{"table_id": "ext_regime_score", "field": "regime_score", "op": ">", "value": "-1e9"}`

写 `scripts/r8_probe_entry_filter.py`：同一策略 `custom_hb_r7_full`、同一区间（取 `2026-01-01~2026-12-11`）、
只改 `entry_filters`，`force=true`，打印 `n_trades` / `error`。

判定表（**这就是本任务的全部产出**）：

| 探针 A（恒假） | 探针 B（恒真） | 结论 |
|---|---|---|
| `error` 含「未产生买入信号」或 `n_trades == 0` | `n_trades > 0` | ✅ **通路打通**，可进 T2.1 |
| `n_trades > 0`（与 B 相同） | `n_trades > 0` | ❌ **未求值**，退路见下 |
| 都报错 | — | ⚠️ 参数/表名错，先修请求再判 |

期望：命中第 1 行。产物 `out/r8_probe_entry_filter.json`。

**退路（若未求值）**：改用 `filter_history` 内按日期掩码（只挡新买，语义弱于闸门），
并把「TSP 无法表达暴露层闸门」写进 `AUDIT_R8.md`，**不许假装成功**。

#### T2.1 全量 ext 表（只在 T2.0 判为「通路打通」后才做）

**测试** `tests/test_r8_gate_ext.py`（关键：测**写出的磁盘文件**，不是测 DataFrame）：

```python
"""R8：market 级 gate 表必须无 date 列，且 allow 只对 gate>=0.999 为 y。"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

pl = pytest.importorskip("polars")

BRIDGE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BRIDGE / "scripts"))


def test_config_is_market_level():
    from r8_gate_ext import gate_config

    cfg = gate_config()
    assert cfg["market_level"] is True
    assert [f["name"] for f in cfg["fields"]] == ["gate", "allow"]


def test_written_partition_has_no_date_column(tmp_path):
    from r8_gate_ext import write_partition

    p = write_partition(tmp_path, "2026-12-11", 1.0)
    df = pl.read_parquet(p)
    assert set(df.columns) == {"gate", "allow"}
    assert df.height == 1
    assert df["allow"][0] == "y"


def test_allow_three_levels(tmp_path):
    from r8_gate_ext import write_partition

    assert pl.read_parquet(write_partition(tmp_path, "2026-12-11", 0.0))["allow"][0] == "n"
    assert pl.read_parquet(write_partition(tmp_path, "2026-12-11", 0.3))["allow"][0] == "n"
    assert pl.read_parquet(write_partition(tmp_path, "2026-12-11", 1.0))["allow"][0] == "y"
```

实现 `scripts/r8_gate_ext.py`：

```python
def gate_config() -> dict:
    return {
        "id": "hb_r7_gate", "label": "R7 双闸门暴露（market 级，T-1 语义）",
        "mode": "timeseries",
        "fields": [{"name": "gate", "dtype": "float", "label": "暴露档位 0/0.3/1.0"},
                   {"name": "allow", "dtype": "string", "label": "是否允许开新仓 y/n"}],
        "description": "hermes_bridge R7 双闸门（breadth20 ∩ mom60，l1=0.30）",
        "symbol_map": {}, "code_map": {}, "market_level": True,
    }


def write_partition(root: Path, date_str: str, gate_value: float) -> Path:
    """写一个 market 级分区；返回文件路径。"""
    d = root / "timeseries" / f"date={date_str}"
    d.mkdir(parents=True, exist_ok=True)
    df = pl.DataFrame({
        "gate": [float(gate_value)],
        "allow": ["y" if float(gate_value) >= 0.999 else "n"],
    })
    p = d / "part.parquet"
    df.write_parquet(p)
    return p
```

`main()`：清空 `EXT_DIR` → 写 `config.json` → 遍历 `dates`（跳过非有限 gate）逐个 `write_partition` → 打印分区数。

验证：

```bash
../backend/.venv/bin/python -m pytest tests/test_r8_gate_ext.py -q          # 3 passed
../backend/.venv/bin/python scripts/r8_gate_ext.py                          # [ext] hb_r7_gate: ~1900 分区
../backend/.venv/bin/python -c "
import polars as pl;print(pl.read_parquet('../data/ext_data/hb_r7_gate/timeseries/date=2026-12-11/part.parquet'))"
```

期望 schema：`gate: Float64, allow: String`，**无 date 列**。

#### T2.2 接线 + T2.3 对照

`scripts/r8_tsp_gate_run.py`：在 `r7_tsp_run.py` 请求体上加 `entry_filters`（结构已核实）：

```python
ENTRY_FILTERS = {"market": [{"table_id": "hb_r7_gate", "field": "allow", "op": "==", "value": "y"}],
                 "stocks": []}
```

**不要传 `holding_days`**（对 custom 策略无效，生效的是策略文件 `MAX_HOLD_DAYS=20`）。
必须带 `force=True`（缓存键含 `entry_filters`，但改 ext 数据不会自动失效）。

判定：`out/r8_tsp_gate.json["stats"]["n_trades"]`（注意在 `stats` 里）必须
**< 0.9 × `out/r7_tsp_nogate.json["stats"]["n_trades"]`（=1150）**。

`scripts/r8_gate_compare.py` 输出三行对照（无闸门 / 候选截断 / ext 闸门）+ 相对差 → `out/r8_gate_compare.{md,json}`。

---

### Phase 3 — 继续优化（v2 新增；**仅在 Phase 0.5 判定「均值达标、非全相位」后执行**）

规则沿用：每轮只改一维、IS 只选参、OOS 只判定、5-offset 均值、每轮写 `ITERATIONS.md`、连续 5 轮无提升即停。

#### R8-A 相位一致性（目标：5/5 相位单独满足 CAGR≥15% 且 MDD≤8%）

**问题**：OOS 逐相位 CAGR 15.57 / 22.32 / 13.69 / 12.85 / 13.26 —— 3 个相位差 1.3~2.2pp。
**单变量候选（每次只试一个，IS 上选，OOS 上验）**：

| 轮 | 单变量 | 取值 | 机制假设 |
|---|---|---|---|
| A1 | `M_POS` | 30 / 40 / 50 / 60 | 更宽的持仓降低相位间随机性 |
| A2 | `hold` | 20 / 25 / 30 | 更长持有降低调仓噪声 |
| A3 | `l1`（防御档位） | 0.20 / 0.30 / 0.40 | 改变暴露形状对弱市的敏感度 |
| A4 | `K_FAC` | 20 / 25 / 30 | 因子数对打分的稳定度 |

**禁止**：在 OOS 上挑相位最优值（那是数据窥探）。判据写进脚本：
`judge_phases(oos_rows)["all_pass"] is True and is_calmar >= baseline_is_calmar` —— 两个都要满足才算改进，
否则记「未达成」，写 `ITERATIONS.md` 并存 `out/r8_a{n}.json`。

#### R8-B B 档重试（不同暴露形状，非只扫 l1）

上一轮 IS 否决的是 **l1=0.60 单阶梯**。本轮换**形状**：

- B1：暴露连续化 `w = clip(0.5 + 3*(breadth20 - 0.5), 0, 1)`（去掉三档台阶）
- B2：二维斜坡 `w = clip(breadth20, 0, 1) * clip(mom60*5, 0, 1)`
- B3：加入第三闸门 `turnover` 或 `mkt_vol` 的乘积

判据：**IS MDD ≤ 12% 且 IS Calmar ≥ 0.973** 才进入 OOS 判定；否则记「IS 否决」。
若三轮全否决 → 重申 B 档结论并给出「IS MDD 下限」的实测分布（不许只写一句不可达）。

---

### Phase 4 — 落地（整手感知指令 + paper dry-run）

#### T4.1 指令生成器（TDD）

测试 `tests/test_r8_orders.py`：

```python
def test_orders_are_100_share_lots_and_cash_non_negative():
    from r8_orders import build_orders

    out = build_orders(capital=500_000.0, exposure=1.0,
                       picks=[("000001.SZ", 10.0), ("600000.SH", 50.0)], invvol=[0.6, 0.4])
    assert all(o["qty"] % 100 == 0 for o in out["instructions"])
    assert out["cash_after"] >= 0


def test_unaffordable_names_are_dropped_and_counted():
    from r8_orders import build_orders

    out = build_orders(capital=20_000.0, exposure=1.0, picks=[("600519.SH", 1500.0)], invvol=[1.0])
    assert out["instructions"] == []
    assert out["n_dropped"] == 1


def test_weights_normalized_when_invvol_not_summing_to_one():
    from r8_orders import build_orders

    a = build_orders(1_000_000.0, 1.0, [("A", 10.0), ("B", 20.0)], [1.0, 1.0])
    b = build_orders(1_000_000.0, 1.0, [("A", 10.0), ("B", 20.0)], [5.0, 5.0])
    assert [o["value"] for o in a["instructions"]] == [o["value"] for o in b["instructions"]]
    # 全零/全 NaN 权重 → 退回等权
    c = build_orders(1_000_000.0, 1.0, [("A", 10.0), ("B", 20.0)], [0.0, 0.0])
    assert len(c["instructions"]) == 2
```

实现要点（必须写进代码，不许留文字承诺）：
- `w = invvol / invvol.sum()`；非有限或和 ≤0 → 等权。
- `qty = floor(value/price/100)*100`；`qty == 0` → 计入 `n_dropped`，不生成指令。
- `cash_after = capital*(1-exposure) + Σ(目标金额 − 实际金额)`。

#### T4.2 最新调仓日清单

`--date latest`：取**最近**满足 `(t - offset) % 20 == 0`（任一 offset 命中即可，说明取哪个 offset）且
`score` 行有非 NaN 的 `t`；`t` 是**行索引**，用 `dates[t]` 报告日期。
输出 `out/r8_orders_latest.json` + 打印：

```
[orders] <date> | gate 0.30 | 目标 <n> 只 | 现金 <x>% | 最小单笔 <y> 元 | 买不起剔除 <k> 只
```

#### T4.3 paper 影子（代码级拦截）

`scripts/r8_paper_sync.py`：默认只 `GET /api/paper/account?account=default` 与 `GET /api/paper/positions`
做差异表。**提交订单必须同时满足两个开关**：

```python
if args.commit and not args.i_understand_irreversible:
    raise SystemExit("拒绝写入：paper 订单不可撤销，需同时传 --i-understand-irreversible")
if not args.commit:
    print("[dry-run] 仅打印差异，未提交任何订单")
```

---

### Phase 5 — 文档与验收

- `AUDIT_REPRO.md`（Phase 0.5 五节）
- `AUDIT_R8.md`（适用性四表 + TSP 闸门探针结论，每条标 成立/部分成立/不成立/无法验证）
- `APPLICABILITY.md` 更新（资金下界/容量/换手改实测；新增「TSP 侧可执行性」节，写明闸门可用、逆波动不可表达、复现为近似口径）
- `RESULT.md` 增「R8」节，**第一句**写明 TSP 复现是近似版本
- `ITERATIONS.md` 记 R8-A/R8-B 每轮；`STOP_REASON.md` 记停因
- `bin/verify` 追加 `[13] R8` 段

`bin/verify` 片段（注意 `n_trades` 在 `stats` 下）：

```bash
echo "[13] R8 审计 / TSP 闸门 / 整手指令"
for f in r8_repro_phase.json r8_repro_dual.json r8_lot.json r8_capacity2.json \
         r8_turnover.json r8_probe_entry_filter.json r8_orders_latest.json; do
  if [ -s "$HERE/out/$f" ]; then ok "out/$f 存在"; else no "out/$f 缺失或为空"; fi
done
ck "R8 核心测试（结论复核 / 整手 / gate 表 / 成本公式 / 指令）" \
  bash -c "'$BPY' -m pytest tests/test_r8_repro_phase.py tests/test_r8_lot.py tests/test_r8_gate_ext.py tests/test_r8_turnover.py tests/test_r8_orders.py -q 2>&1 | tail -1 | grep -q passed"
ck "R8 闸门在 TSP 侧确实减少成交" "$BPY" - <<'PYEOF'
import json
g = json.load(open("out/r8_tsp_gate.json", encoding="utf-8"))["stats"]["n_trades"]
n = json.load(open("out/r7_tsp_nogate.json", encoding="utf-8"))["stats"]["n_trades"]
assert g < n * 0.9, f"闸门未生效: gate={g} nogate={n}"
print(f"闸门生效: {g} < {n}")
PYEOF
ck "R8 合规：无下单 / 未改 TSP 源码" bash -c "
  ! grep -rnE 'orders?/submit|/api/paper/order' '$HERE/scripts' 2>/dev/null \
  && [ -z \"\$(git -C '$HERE/..' status --porcelain -- backend/app backend/tests 2>/dev/null | grep -v '^??')\" ]"
```

---

## Tests / validation

| 检查 | 命令 | 期望 |
|---|---|---|
| 结论复核独立重算 | `../backend/.venv/bin/python scripts/audit_r7.py 2>&1 \| tail -20` | `[A2]` 与报告一致，`bitwise=True` |
| 相位判定 | `scripts/r8_repro_phase.py` | `[判定] 均值达标，非全相位达标（1/5）` |
| 双超敏感性 | `scripts/r8_repro_dual.py` | 打印三组边际 + 明确 `[判定]` |
| 闸门探针 | `scripts/r8_probe_entry_filter.py` | 恒假→0 笔/报错，恒真→>0 笔 |
| 闸门真生效 | verify 里的断言 | `gate_trades < 0.9 × 1150` |
| 成本公式 | `pytest tests/test_r8_turnover.py` | `1.764%` 精确匹配 |
| 单元测试 | `../backend/.venv/bin/python -m pytest tests -q` | 全 passed |
| 全量验收 | `bash bin/verify` | `0 FAIL` + `验收通过 ✓` |
| Lint | `ruff check --config ../backend/pyproject.toml scripts tests` | `All checks passed!` |
| TSP 源码未改 | `git -C .. status --porcelain -- backend/app backend/tests \| grep -v '^??'` | 空 |
| 可复现 | 连跑两次 `r8_gate_ext.py`，`sha256sum` 分区一致 | 一致 |

TDD 节奏：**先写测试 → 跑红 → 最小实现 → 跑绿 → commit**。禁止先实现后补测试。

---

## Risks / open questions

1. **`entry_filters` 对 panel 路径是否真被求值** —— 静态读码显示会（`strategy.py:2114`），但**未实测**。T2.0 是硬门禁，探针不出结论不许写全量分区。
2. **`allow` 只允许 gate=1.0 开新仓**，与模拟器「0.3 档也建仓但只投 30%」不等价。T2.3 必须量化差异；>20% 则标注「近似实现」。
3. **逆波动加权不可表达** —— 已写进 Goal，任何报告不得宣称定稿策略被 TSP 完整验证。
4. **Phase 3 有数据窥探风险** —— 相位一致性目标容易诱导在 OOS 上挑参数。脚本里用 `judge_phases` + IS 判据双闸门，且每轮只改一维。
5. **容量对 ADTV 分位敏感**（25 分位 vs 中位差 ~1.7×），报告必须写明分位。
6. **整手取整使实际暴露系统性偏低**，是真实拖累，不允许改用向上取整或假设可买零股。
7. **`out/r7_phase.json` 键名已核实**（`old_indep_mean.per_offset`），预期输出已预先算好写进 T0.5.2，实现不符即为 bug。
8. **paper 账户写入不可逆** —— 代码级双开关，且 verify 会 grep 出任何 `/api/paper/order` 调用点。
