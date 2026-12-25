# 审计 + 扩大适用性：让这套策略真的能在 TSP 上赚钱

> 计划路径：`/media/felix/f/quant/tsp/tick-stock-panel/hermes_bridge/.hermes/plans/2026-12-18_082504-audit-expand-applicability-tsp-profit.md`
> 工作目录（下文所有相对路径以此为根）：`/media/felix/f/quant/tsp/tick-stock-panel/hermes_bridge/`
> TSP 仓库根：`/media/felix/f/quant/tsp/tick-stock-panel/`　解释器：`../backend/.venv/bin/python`

---

## Goal

用**独立重算**审计出这套策略在真实资金下的可用边界（整手约束 / 容量 / 换手成本 / 闸门可执行性），
再用 **TSP 原生机制**（market 级 ext 表 + `entry_filters`、整手感知的仓位、paper 账户）把可用区间从
「回测好看」扩到「能在 TSP 里按日跑起来并产生可执行指令」。

---

## Current context / assumptions

**已定稿的策略口径（R7-1，勿改）**

| 组件 | 取值 |
|---|---|
| 打分 | `out/_score_icw_w20.npy`（w20、K25、L120、lag21 的 \|IC\| 加权复合分） |
| 宇宙 | 打分非空的标的（面板 1337 内最小市值 150 ∩ 813 池，候选 26~149，中位 46） |
| 持仓 | M=50，逆波动 1/vol60 加权，持有 20 交易日 |
| 暴露 | `w = min(breadth20 阶梯, mom60 阶梯)`，l1=0.30，取值 ∈ {0, 0.3, 1.0}，均值 0.342 |
| 组合方式 | 相位分散：5 个 offset 各 1/5 资金，收益序列合并 |
| 成本 | 0.0014 往返（fees 0.0002 + slip 5bps 双边） |
| 基准成绩 | OOS(2025-01-01~2026-12-11) +15.53% / −6.23% / Sharpe 1.459 / Calmar 2.492 |

**已确认的 TSP 能力与缺口（本轮全部要在 TSP 源码里复核，不许凭记忆）**

- ✅ 打分腿：`data/ext_data/hb_r7_score/`（1656 分区）已被 `custom_hb_r7_full` 使用，无闸门消融
  22.94%/−23.81% 与模拟器 b1 20.41%/−24.10% 同量级。
- ❌ **逆波动加权无法表达**：`packages/tivelo-backtest/src/tivelo_backtest/legacy/simulator.py:2536`
  `target_position_value = equity*max_exposure_pct/max_positions` 把单票金额钳死；仓库内
  `grep -rn max_position_pct packages/ backend/app` → **0 命中**。
- ❌ **暴露层无法每日缩放**：`_apply_position_policy` 只在买入时调用（`simulator.py:2552/2563`），
  已有持仓不会被减仓。
- ✅ **但存在一条未试过的原生通道**：`backend/app/backtest/entry_filtering.py:110 market_pass`
  支持 **market 级 ext 表**条件，且用 `calendar().previous_date` 取 **T-1** 的值
  （`entry_inputs.py:196-208`）。→ 可以用一张 market 级表把 `gate` 送进 TSP，
  在 gate=0 的日子**禁止新买入**。这是本轮要验证的核心假设。

**已知的适用性痛点（来自 APPLICABILITY.md，本轮要量化而不是复述）**

1. 资金 50 万时、暴露 0.342、M=50 ⇒ 单只约 3,420 元，**很多标的一手都不够**（真实成交可行性未知）。
2. 平均持仓 17.5 只、每 4 个交易日一次换仓、年成本拖累约 1.76% —— 手工执行压力未量化。
3. 容量上限 2.4 亿是**估算**，未与整手约束、真实 ADTV 联合验证。

**硬约束（违反即回滚）**

- 纯多头、无杠杆、允许现金 0~100%；成本 0.0002 + 5bps 往返；5-offset 取均值不取最优；
  IS(2020-01-01~2024-12-31) 只选参、OOS(2025-01-01~2026-12-11) 只判定。
- 只改 `hermes_bridge/` 内文件；**不写 `~/.hermes/`**；不改 TSP 已跟踪源码
  （`git status --porcelain -- backend/app backend/tests` 必须只剩 `??`）。
- 允许 GET 数据/信号/指数、POST 回测与 TSP 自有写盘、策略/因子接口、自定义策略保存；
  **禁止真实下单、禁止接券商**。paper 账户只用于影子跟踪，且默认 `--dry-run`。

---

## Architecture / proposed approach

三条腿并行推进，互不阻塞：

1. **审计腿**（纯离线，读 `out/*.npy`）：把「整手可行性、容量、换手成本」用独立脚本重算成三张表，
   回答「多少钱能跑、多少只真能买、成本吃掉多少」。
2. **扩展腿**（写 TSP ext 表 + 改自定义策略）：把 `gate` 落成 market 级 ext 表 `hb_r7_gate`，
   用回测请求的 `entry_filters.market` 在 T-1 语义下挡住新买入，**在不改 TSP 源码的前提下**
   让 TSP 侧第一次拥有闸门。
3. **落地腿**：整手感知的指令生成器 + TSP paper 账户影子跟踪，把「回测」变成「每天能照着下单的清单」。

判据：每一腿都必须有**可复现的命令 + 明确的期望输出**；任何「看起来对」的结论一律不算数。

---

## Step-by-step tasks

### Phase 0 — 基线快照（5 分钟，先做，防止后面改坏无从回滚）

**T0.1 记录基线指纹**

```bash
cd /media/felix/f/quant/tsp/tick-stock-panel/hermes_bridge
mkdir -p out/snapshots
sha256sum out/_score_icw_w20.npy out/_cache_ret.npy out/_r5_breadth_raw.npy out/_r5_mom60.npy \
  > out/snapshots/r8_baseline_$(date +%Y%m%d_%H%M).sha256
cat out/snapshots/r8_baseline_*.sha256 | tail -4
git -C .. rev-parse HEAD
```

期望：打印 4 行 sha256 + 一行 commit（应为 `ef7a9c9c...`）。

**T0.2 确认验收基线全绿**

```bash
cd /media/felix/f/quant/tsp/tick-stock-panel/hermes_bridge && bash bin/verify 2>&1 | tail -3
```

期望：`汇总: 73 PASS / 0 FAIL / 0 SKIPED` + `验收通过 ✓`。
若不为 0 FAIL，**停止**并先修基线，不要继续。

---

### Phase 1 — 审计腿（三张表，纯离线）

#### T1.1 整手可行性审计（TDD）

**先写测试** `tests/test_r8_lot.py`：

```python
"""R8 整手可行性：给定资金/暴露/M，多少标的连一手都买不起。"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")

BRIDGE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BRIDGE / "scripts"))


def test_lot_count_floor():
    from r8_lot_audit import lot_shares

    assert lot_shares(target_value=3420.0, price=50.0) == 0      # 3420/50=68 股 → 0 手
    assert lot_shares(target_value=3420.0, price=20.0) == 1      # 171 股 → 1 手(100)
    assert lot_shares(target_value=10000.0, price=9.99) == 10    # 1001 股 → 10 手
    assert lot_shares(target_value=0.0, price=10.0) == 0
    assert lot_shares(target_value=1000.0, price=float("nan")) == 0


def test_effective_exposure_never_exceeds_target():
    from r8_lot_audit import effective_exposure

    # 目标暴露 0.342、M=50、资金 50 万、全部价格 50 元 → 一手都买不起
    got = effective_exposure(capital=500_000.0, target_w=0.342, m_pos=50,
                             prices=np.full(50, 50.0))
    assert got["achieved_w"] == 0.0
    assert got["n_unaffordable"] == 50
    # 价格 1 元 → 全部买得起，实际暴露应接近目标（受整手向下取整影响略低）
    got2 = effective_exposure(capital=500_000.0, target_w=0.342, m_pos=50,
                              prices=np.full(50, 1.0))
    assert got2["n_unaffordable"] == 0
    assert 0.30 < got2["achieved_w"] <= 0.342
```

运行，确认**失败**：

```bash
cd /media/felix/f/quant/tsp/tick-stock-panel/hermes_bridge
../backend/.venv/bin/python -m pytest tests/test_r8_lot.py -q
```

期望：`ModuleNotFoundError: No module named 'r8_lot_audit'`（收集阶段失败即算失败）。

**再实现** `scripts/r8_lot_audit.py`：

```python
"""R8 审计①：整手约束下的真实可执行性。

回答：给定资金 C、暴露 w、持仓数 M，多少个标的连一手都买不起；实际暴露是多少。
同时扫全历史调仓日，给出「真实可成交暴露 vs 名义暴露」的差距。

用法：../backend/.venv/bin/python scripts/r8_lot_audit.py
产物：out/r8_lot.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

BRIDGE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BRIDGE / "scripts"))

from r7_phase import gate, smooth  # noqa: E402
from build_score import load_close_mv  # noqa: E402

OUT = BRIDGE / "out"
HOLD, M_POS, L1 = 20, 50, 0.30
CAPITALS = [500_000.0, 1_000_000.0, 3_000_000.0, 5_000_000.0, 10_000_000.0, 20_000_000.0]


def lot_shares(target_value: float, price: float) -> int:
    """按 100 股整手向下取整的股数（0 表示买不起）。"""
    if not np.isfinite(price) or price <= 0 or not np.isfinite(target_value) or target_value <= 0:
        return 0
    return int(np.floor(target_value / price / 100.0)) * 100


def effective_exposure(capital: float, target_w: float, m_pos: int, prices: np.ndarray) -> dict:
    """每只目标市值 = C*w/m_pos，按整手取整后统计实际暴露。"""
    per = capital * target_w / m_pos
    shares = np.array([lot_shares(per, p) for p in prices], dtype=float)
    unaff = int((shares == 0).sum())
    value = float((shares * np.where(np.isfinite(prices), prices, 0.0)).sum())
    return {"achieved_w": value / capital if capital > 0 else 0.0,
            "n_unaffordable": unaff, "n_total": int(prices.size),
            "min_ticket": float(per)}


def main() -> int:
    ret = np.load(OUT / "_cache_ret.npy")
    dates = np.load(OUT / "_cache_dates.npy")
    syms = [str(s) for s in np.load(OUT / "_cache_symbols.npy")]
    score = np.load(OUT / "_score_icw_w20.npy")
    raw_b = np.load(OUT / "_r5_breadth_raw.npy")
    close, _mv = load_close_mv(dates, syms)

    b20 = np.r_[np.nan, smooth(raw_b, 20)[:-1]]
    mom = np.r_[np.nan, np.load(OUT / "_r5_mom60.npy")[:-1]]
    w = gate(b20, mom, L1)

    rows = []
    for cap in CAPITALS:
        achieved, unaff, nominal = [], [], []
        for t in range(0, dates.size - 1):
            if t % HOLD or not np.isfinite(w[t]):
                continue
            row = score[t]
            ok = np.flatnonzero(~np.isnan(row))
            if ok.size == 0:
                continue
            top = ok[np.argsort(-row[ok])[:M_POS]]
            px = close[t][top]
            px = px[np.isfinite(px)]
            if px.size < 10:
                continue
            e = effective_exposure(cap, float(w[t]), M_POS, px)
            achieved.append(e["achieved_w"])
            unaff.append(e["n_unaffordable"] / max(1, px.size))
            nominal.append(float(w[t]))
        rows.append({
            "capital": cap,
            "nominal_w_mean": float(np.mean(nominal)) if nominal else None,
            "achieved_w_mean": float(np.mean(achieved)) if achieved else None,
            "achieved_over_nominal": (float(np.mean(achieved) / np.mean(nominal))
                                      if nominal and np.mean(nominal) > 0 else None),
            "unaffordable_ratio_mean": float(np.mean(unaff)) if unaff else None,
            "n_rebalance_days": len(achieved),
        })
        r = rows[-1]
        print(f"  资金 {cap/1e4:>6.0f}万: 名义 {r['nominal_w_mean']:.3f} → 实际 {r['achieved_w_mean']:.3f}"
              f"（达成 {r['achieved_over_nominal']:.1%}）｜买不起比例 {r['unaffordable_ratio_mean']:.1%}",
              flush=True)

    (OUT / "r8_lot.json").write_text(json.dumps({"rows": rows}, ensure_ascii=False, indent=2,
                                                default=float), encoding="utf-8")
    print(f"[out] {OUT / 'r8_lot.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

运行测试，确认**通过**：

```bash
../backend/.venv/bin/python -m pytest tests/test_r8_lot.py -q
```

期望：`2 passed`。

运行审计，看真实数字：

```bash
../backend/.venv/bin/python scripts/r8_lot_audit.py
```

期望：6 行「资金 XX万: 名义 … → 实际 …」+ `[out] .../out/r8_lot.json`。
**判读规则**：若 50 万行的 `achieved_over_nominal` < 0.85，则「50 万可跑」这个结论**不成立**，
必须改写 APPLICABILITY.md 的资金下界（这是本轮审计最重要的可能发现）。

提交：

```bash
git add scripts/r8_lot_audit.py tests/test_r8_lot.py out/r8_lot.json
git commit -m "R8 audit: lot-size feasibility of the M=50 book across capital levels"
```

#### T1.2 容量审计（用真实 ADTV，不用估算）

**写** `scripts/r8_capacity2.py`（复用 `r7_capacity.load_adtv`，不要重写）：

```python
"""R8 审计②：容量上限用「整手 + ADTV 冲击」双约束重算。

单笔金额上限取 ADTV×k（k=5%/10%），结合 M=50 与整手，反解可承载资金 C。
产物：out/r8_capacity2.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

BRIDGE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BRIDGE / "scripts"))

from r7_capacity import load_adtv  # noqa: E402
from r7_phase import gate, smooth  # noqa: E402

OUT = BRIDGE / "out"
HOLD, M_POS, L1 = 20, 50, 0.30


def main() -> int:
    dates = np.load(OUT / "_cache_dates.npy")
    syms = [str(s) for s in np.load(OUT / "_cache_symbols.npy")]
    score = np.load(OUT / "_score_icw_w20.npy")
    raw_b = np.load(OUT / "_r5_breadth_raw.npy")
    b20 = np.r_[np.nan, smooth(raw_b, 20)[:-1]]
    mom = np.r_[np.nan, np.load(OUT / "_r5_mom60.npy")[:-1]]
    w = gate(b20, mom, L1)
    adtv = load_adtv(dates, syms)

    # 每个调仓日：实际持仓标的的 ADTV 分位 → 该日可承载资金
    caps = {0.05: [], 0.10: [], 0.20: []}
    n_days = 0
    for t in range(0, dates.size - 1):
        if t % HOLD or not np.isfinite(w[t]):
            continue
        row = score[t]
        ok = np.flatnonzero(~np.isnan(row))
        if ok.size == 0:
            continue
        top = ok[np.argsort(-row[ok])[:M_POS]]
        a = adtv[t][top]
        a = a[np.isfinite(a) & (a > 0)]
        if a.size < 10:
            continue
        n_days += 1
        per_name_cap = np.percentile(a, 25)      # 保守：25 分位
        for k in caps:
            # 单只金额 = C*w/M ⇒ C = per_name_cap*k*M/w
            caps[k].append(float(per_name_cap * k * M_POS / max(w[t], 1e-9)))

    out = {"n_rebalance_days": n_days,
           "capacity_by_adtv_share": {f"{int(k*100)}pct": {
               "median": float(np.median(v)) if v else None,
               "p25": float(np.percentile(v, 25)) if v else None} for k, v in caps.items()}}
    (OUT / "r8_capacity2.json").write_text(json.dumps(out, ensure_ascii=False, indent=2,
                                                      default=float), encoding="utf-8")
    for k, v in caps.items():
        if v:
            print(f"  单笔占 ADTV {k:.0%}: 可承载资金中位 {np.median(v)/1e8:.2f} 亿"
                  f"（25 分位 {np.percentile(v,25)/1e8:.2f} 亿）")
    print(f"[out] {OUT / 'r8_capacity2.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

验证：

```bash
../backend/.venv/bin/python scripts/r8_capacity2.py
```

期望：3 行「单笔占 ADTV 5%/10%/20%: 可承载资金中位 X 亿」，与 R7 的 2.4 亿 / 4.8 亿同量级
（若差 >50%，在 `AUDIT.md` 里记录两口径差异原因，不要静默改结论）。

提交：`git commit -m "R8 audit: capacity ceiling under ADTV + lot constraints"`

#### T1.3 换手与成本拖累实测

**写** `scripts/r8_turnover.py`：从 5 个 offset 的持仓矩阵算**相邻调仓期的标的更换率**与年化换手。

```python
"""R8 审计③：真实换手率与成本拖累（按标的更换率算，不用理论值）。产物 out/r8_turnover.json"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

BRIDGE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BRIDGE / "scripts"))
OUT = BRIDGE / "out"
HOLD, M_POS, COST = 20, 50, 0.0014


def main() -> int:
    dates = np.load(OUT / "_cache_dates.npy")
    score = np.load(OUT / "_score_icw_w20.npy")
    turns = []
    prev = None
    for t in range(0, dates.size - 1, HOLD):
        row = score[t]
        ok = np.flatnonzero(~np.isnan(row))
        if ok.size == 0:
            continue
        top = set(ok[np.argsort(-row[ok])[:M_POS]].tolist())
        if prev is not None:
            turns.append(len(top - prev) / M_POS)
        prev = top
    n_rebal = len(turns)
    one_way = float(np.mean(turns)) if turns else 0.0
    # 5 个相位错开 ⇒ 每年 cohort 换仓次数 = 252/HOLD*5；每次换掉 one_way 比例的仓位
    ann_turn = (252 / HOLD) * one_way
    out = {"n_rebalances": n_rebal, "one_way_turnover_per_rebalance": one_way,
           "annual_one_way_turnover": ann_turn, "annual_cost_drag": ann_turn * COST * 2}
    (OUT / "r8_turnover.json").write_text(json.dumps(out, ensure_ascii=False, indent=2,
                                                     default=float), encoding="utf-8")
    print(f"  每次调仓更换 {one_way:.1%} 的持仓 → 年单边换手 {ann_turn:.1f}× → "
          f"年成本拖累 {ann_turn * COST * 2:.2%}")
    print(f"[out] {OUT / 'r8_turnover.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

验证：`../backend/.venv/bin/python scripts/r8_turnover.py` → 打印一行换手 + 成本拖累，
应与 `APPLICABILITY.md` 的「约 1.76%/年」同量级（差 >0.5pp 要写明原因）。

提交：`git commit -m "R8 audit: realized turnover and cost drag"`

---

### Phase 2 — 扩展腿（把闸门装进 TSP，不碰 TSP 源码）

#### T2.1 生成 market 级 ext 表 `hb_r7_gate`（TDD）

**先写测试** `tests/test_r8_gate_ext.py`：

```python
"""R8：market 级 gate ext 表必须是 T-1 语义、且只写 0/0.3/1.0 三档。"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

pl = pytest.importorskip("polars")

BRIDGE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BRIDGE / "scripts"))


def test_gate_config_is_market_level():
    from r8_gate_ext import gate_config

    cfg = gate_config()
    assert cfg["market_level"] is True
    assert [f["name"] for f in cfg["fields"]] == ["gate", "allow"]


def test_gate_values_are_three_levels(tmp_path):
    from r8_gate_ext import gate_frame

    dates = ["2026-12-09", "2026-12-10", "2026-12-11"]
    w = [0.0, 0.3, 1.0]
    df = gate_frame(dates, w)
    assert df.height == 3
    assert set(df["gate"].to_list()) == {0.0, 0.3, 1.0}
    # allow 只允许 1.0 的日子开新仓（保守：0.3 不开新仓）
    assert df["allow"].to_list() == ["n", "n", "y"]
```

运行确认失败 → 实现 `scripts/r8_gate_ext.py`：

```python
"""R8 扩展①：把双闸门暴露落成 TSP market 级 ext 表（不改 TSP 源码）。

TSP 侧用法：回测请求 entry_filters.market 指向 hb_r7_gate.allow == "y"，
market_pass 会按 calendar().previous_date 取 **T-1** 的值 → 因果正确。

产物：data/ext_data/hb_r7_gate/{config.json, timeseries/date=YYYY-MM-DD/part.parquet}
用法：../backend/.venv/bin/python scripts/r8_gate_ext.py
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import numpy as np
import polars as pl

BRIDGE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BRIDGE / "scripts"))
OUT = BRIDGE / "out"
PROJECT = BRIDGE.parent
EXT_ID = "hb_r7_gate"
EXT_DIR = PROJECT / "data" / "ext_data" / EXT_ID


def gate_config() -> dict:
    return {
        "id": EXT_ID,
        "label": "R7 双闸门暴露（market 级，T-1 语义）",
        "mode": "timeseries",
        "fields": [
            {"name": "gate", "dtype": "float", "label": "暴露档位 0/0.3/1.0"},
            {"name": "allow", "dtype": "string", "label": "是否允许开新仓 y/n"},
        ],
        "description": "hermes_bridge R7 双闸门（breadth20 阶梯 ∩ mom60 阶梯，l1=0.30）",
        "symbol_map": {}, "code_map": {},
        "market_level": True,
    }


def gate_frame(dates: list[str], w: list[float]) -> pl.DataFrame:
    return pl.DataFrame({
        "date": dates,
        "gate": [float(x) for x in w],
        "allow": ["y" if float(x) >= 0.999 else "n" for x in w],
    }).select(["gate", "allow"]).with_columns(
        pl.Series("date", dates)
    ).select(["date", "gate", "allow"])


def main() -> int:
    from r7_phase import gate, smooth

    dates = np.load(OUT / "_cache_dates.npy")
    raw_b = np.load(OUT / "_r5_breadth_raw.npy")
    b20 = np.r_[np.nan, smooth(raw_b, 20)[:-1]]
    mom = np.r_[np.nan, np.load(OUT / "_r5_mom60.npy")[:-1]]
    w = gate(b20, mom, 0.30)

    if EXT_DIR.exists():
        shutil.rmtree(EXT_DIR)
    (EXT_DIR / "timeseries").mkdir(parents=True, exist_ok=True)
    (EXT_DIR / "config.json").write_text(json.dumps(gate_config(), ensure_ascii=False, indent=2),
                                         encoding="utf-8")

    n = 0
    for d, x in zip(dates, w, strict=False):
        if not np.isfinite(x):
            continue
        df = gate_frame([str(d)], [float(x)])
        p = EXT_DIR / "timeseries" / f"date={d}"
        p.mkdir(parents=True, exist_ok=True)
        df.write_parquet(p / "part.parquet")
        n += 1
    print(f"[ext] {EXT_ID}: {n} 分区")
    print(f"[ext] {EXT_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

注意：`gate_frame` 里 `date` 列不能写进 parquet（market 级表无 date 列，分区名即日期），
因此 `main` 中必须 `df = gate_frame(...).drop("date")` 后再 `write_parquet`。**这是本任务最容易踩的坑，
测试里要加一条断言：**

```python
def test_gate_partition_has_no_date_column(tmp_path):
    from r8_gate_ext import gate_frame

    df = gate_frame(["2026-12-11"], [1.0]).drop("date")
    assert set(df.columns) == {"gate", "allow"}
```

运行测试 + 脚本：

```bash
../backend/.venv/bin/python -m pytest tests/test_r8_gate_ext.py -q     # 期望 3 passed
../backend/.venv/bin/python scripts/r8_gate_ext.py                     # 期望 [ext] hb_r7_gate: ~1900 分区
../backend/.venv/bin/python -c "
import polars as pl
d=pl.read_parquet('../data/ext_data/hb_r7_gate/timeseries/date=2026-12-11/part.parquet')
print(d.schema, d)"
```

期望 schema：`{'gate': Float64, 'allow': String}`，一行。

提交：`git commit -m "R8 ext: market-level dual-gate table hb_r7_gate"`

#### T2.2 用 `entry_filters.market` 把闸门接进 TSP 回测

**写** `scripts/r8_tsp_gate_run.py`：在 `scripts/r7_tsp_run.py` 的请求体上**只加一个字段**
`entry_filters`，其余不变。

```python
"""R8 扩展②：TSP 回测启用 market 级 gate 过滤（T-1 语义），验证「挡新买」是否生效。

与 r7_tsp_run.py 的差异仅一处：请求体增加 entry_filters.market。
产物：out/r8_tsp_gate.json
用法：../backend/.venv/bin/python scripts/r8_tsp_gate_run.py
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

BRIDGE = Path(__file__).resolve().parents[1]
OUT = BRIDGE / "out"
BASE = "http://127.0.0.1:3018"
SID = "custom_hb_r7_full"

ENTRY_FILTERS = {"market": [{"table_id": "hb_r7_gate", "field": "allow",
                             "op": "==", "value": "y"}], "stocks": []}


def call(path: str, body: dict | None = None, timeout: int = 2400):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method="POST" if data else "GET",
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def main() -> int:
    syms = [str(x) for x in np.load(OUT / "_cache_symbols.npy")]
    body = {"strategy_id": SID, "start": "2025-01-01", "end": "2026-12-11", "symbols": syms,
            "fees_pct": 0.0002, "slippage_bps": 5.0, "max_positions": 50,
            "initial_capital": 1_000_000.0, "asset_type": "stock", "mode": "position",
            "holding_days": 20, "matching": "open_t+1", "entry_filters": ENTRY_FILTERS}
    try:
        res = call("/api/backtest/strategy/run", body)
    except urllib.error.HTTPError as e:
        print("[gate] http", e.code, e.read().decode()[:600])
        return 2
    out = {"generated_at": datetime.now(UTC).astimezone().isoformat(), "request": body,
           "stats": res.get("stats"), "n_trades": len(res.get("trades") or [])}
    (OUT / "r8_tsp_gate.json").write_text(json.dumps(out, ensure_ascii=False, indent=2,
                                                     default=float), encoding="utf-8")
    s = res.get("stats") or {}
    print({k: s.get(k) for k in ("annual_return", "max_drawdown", "sharpe", "calmar",
                                 "n_trades", "avg_exposure")})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

验证（**关键**：闸门必须真的减少成交，否则等于没接上）：

```bash
../backend/.venv/bin/python scripts/r8_tsp_gate_run.py
```

期望：`n_trades` **显著小于** R7 无闸门版的 1150 笔（约 600~800），
且 `avg_exposure` 低于 0.9045。若 `n_trades` 仍是 1150，说明 `entry_filters` 未生效 →
用 `python -c "import json;d=json.load(open('out/r8_tsp_gate.json'));print(d['stats']['execution'])"`
检查 `buy_score_filter` / `entry_trigger_filtered` 计数，并把排查结论写进 `AUDIT.md`。

提交：`git commit -m "R8 ext: wire dual gate into TSP via entry_filters.market"`

#### T2.3 闸门效果对照表

**写** `scripts/r8_gate_compare.py`：读 `out/r7_tsp_nogate.json`、`out/r7_tsp_backtest.json`、
`out/r8_tsp_gate.json`，输出三行表（无闸门 / 候选截断 / ext 闸门）+ 相对差，
写 `out/r8_gate_compare.md` 与 `.json`。

验证：`../backend/.venv/bin/python scripts/r8_gate_compare.py` → 打印 3 行表。

提交：`git commit -m "R8 ext: gate ablation comparison table"`

---

### Phase 3 — 落地腿（把回测变成能照着做的清单）

#### T3.1 整手感知的指令生成器（TDD）

**测试** `tests/test_r8_orders.py`：

```python
def test_orders_respect_100_share_lots():
    from r8_orders import build_orders

    out = build_orders(capital=500_000.0, exposure=1.0,
                       picks=[("000001.SZ", 10.0), ("600000.SH", 50.0)], invvol=[0.6, 0.4])
    for o in out["instructions"]:
        assert o["qty"] % 100 == 0
    assert out["cash_after"] >= 0


def test_orders_drop_unaffordable_names():
    from r8_orders import build_orders

    out = build_orders(capital=20_000.0, exposure=1.0,
                       picks=[("600519.SH", 1500.0)], invvol=[1.0])
    assert out["instructions"] == []
    assert out["n_dropped"] == 1
```

实现 `scripts/r8_orders.py`：输出契约沿用桥接器字段
`symbol / action / qty / qty_ratio / signal_source / strategy_version / timestamp`，
额外带 `price_ref / value / dropped`。

验证：`../backend/.venv/bin/python -m pytest tests/test_r8_orders.py -q` → `2 passed`。

#### T3.2 最新调仓日的可执行清单

`scripts/r8_orders.py` 增加 `--date latest` 模式：读 `out/_score_icw_w20.npy` 与
`out/_r5_breadth_raw.npy`，取最近一个 `t % 20 == 0` 且有分的一天，输出
`out/r8_orders_latest.json`，并打印：

```
[orders] 2026-12-11 | gate 0.30 | 目标持仓 15 只 | 现金 70.0% | 最小单笔 3,420 元
[orders] 买不起而剔除 3 只（价格 > 34.2 元）
```

验证：命令输出包含上面 2 行；JSON 中 `instructions` 每条 `qty % 100 == 0`。

#### T3.3 TSP paper 影子跟踪（默认 dry-run）

`scripts/r8_paper_sync.py`：把 `out/r8_orders_latest.json` 与 TSP `GET /api/paper/positions`
对比，打印差异表（应买/已持/应卖）。**默认不提交任何订单**；`--commit` 才 `POST /api/paper/orders`
（且只对 paper 账户，`account=default`）。**本任务默认不执行 `--commit`。**

验证：

```bash
curl -s "http://127.0.0.1:3018/api/paper/account?account=default" | head -c 300
../backend/.venv/bin/python scripts/r8_paper_sync.py        # 期望：只打印差异，不写
```

---

### Phase 4 — 文档与验收

#### T4.1 写 `AUDIT_R8.md`

必须包含：整手可行性表（`out/r8_lot.json`）、容量表（`out/r8_capacity2.json`）、
换手表（`out/r8_turnover.json`）、TSP 闸门对照（`out/r8_gate_compare.md`），
每条结论标 **成立 / 部分成立 / 不成立 / 无法验证**。

#### T4.2 更新 `APPLICABILITY.md`

把「资金下界 50 万」改成 T1.1 实测值；把「容量 2.4 亿」改成 T1.2 实测值；
新增一节「TSP 侧可执行性」写明：闸门可通过 `entry_filters.market` 表达（T-1），
逆波动仍不可表达。

#### T4.3 扩展 `bin/verify`

在 `[12]` 段之后追加 `[13] R8 审计与 TSP 闸门`：

```bash
echo "[13] R8 审计 / TSP 闸门 / 整手指令"
for f in r8_lot.json r8_capacity2.json r8_turnover.json r8_tsp_gate.json \
         r8_gate_compare.json r8_gate_compare.md r8_orders_latest.json; do
  if [ -s "$HERE/out/$f" ]; then ok "out/$f 存在"; else no "out/$f 缺失或为空"; fi
done
ck "R8 核心测试（整手 / gate 表 / 指令）" \
  bash -c "'$BPY' -m pytest tests/test_r8_lot.py tests/test_r8_gate_ext.py tests/test_r8_orders.py -q 2>&1 | tail -1 | grep -q passed"
ck "R8 闸门在 TSP 侧确实减少了成交" "$PY" - <<'PYEOF'
import json
g = json.load(open("out/r8_tsp_gate.json", encoding="utf-8"))["n_trades"]
n = json.load(open("out/r7_tsp_nogate.json", encoding="utf-8"))["stats"]["n_trades"]
assert g < n * 0.9, f"闸门未生效: gate={g} nogate={n}"
print(f"闸门生效: {g} < {n}")
PYEOF
```

验证：`bash bin/verify 2>&1 | tail -3` → `0 FAIL` + `验收通过 ✓`。

#### T4.4 收尾

```bash
ruff check --config ../backend/pyproject.toml scripts tests     # 期望 All checks passed!
../backend/.venv/bin/python -m pytest tests -q -m 'not need_tsp'  # 期望 全部 passed
git status --porcelain -- ../backend/app ../backend/tests | grep -v '^??' ; echo "空 = 未改 TSP 源码"
git add -A . && git commit -m "R8: audit lot/capacity/turnover + TSP gate via entry_filters + executable orders"
```

---

## Tests / validation

| 检查 | 命令 | 期望 |
|---|---|---|
| 单元测试 | `../backend/.venv/bin/python -m pytest tests -q -m 'not need_tsp'` | 全 passed（现有 71 + 新增 ≥7） |
| 全量验收 | `bash bin/verify` | `0 FAIL` + `验收通过 ✓` |
| Lint | `ruff check --config ../backend/pyproject.toml scripts tests` | `All checks passed!` |
| TSP 源码未改 | `git -C .. status --porcelain -- backend/app backend/tests \| grep -v '^??'` | 空输出 |
| 闸门真生效 | `out/r8_tsp_gate.json.n_trades < 0.9 × out/r7_tsp_nogate.json.stats.n_trades` | 成立 |
| 可复现性 | 连续两次跑 `scripts/r8_gate_ext.py`，`sha256sum` 分区文件一致 | 一致 |

TDD 节奏：**每个脚本任务先写测试 → 跑出红色 → 写最小实现 → 跑出绿色 → commit**。
禁止先写实现再补测试。

---

## Risks, tradeoffs, and open questions

1. **`entry_filters` 是否对 `python_history_legacy` 后端生效，未经验证**。
   代码里 `apply_matrix_entry_filter` 只在矩阵路径调用（`strategy.py:1876/2033/2113`），
   `panel_entry_filter` 是另一条路径。**T2.2 的第一件事就是用 `n_trades` 判定它到底走没走**；
   若没走，退路是 `filter_history` 里按 gate 掩码日期（只挡新买，语义更弱），
   结论写进 `AUDIT.md`，不要假装成功。

2. **`allow` 只允许 gate=1.0 开新仓**（保守口径），与模拟器「0.3 档也建仓但只投 30%」不等价。
   T2.3 必须给出两者差异；若差异 >20%，在报告里明确「TSP 侧闸门是近似实现」。

3. **逆波动加权仍然无解**。若 T2.2 证明闸门可用，剩下的唯一差异是组合内权重。
   评估是否值得为它去改 TSP（**本轮禁止**）——默认结论是「不改，接受等权」。

4. **paper 账户写入是不可逆的**（会污染 TSP 的 paper 历史）。默认 dry-run，
   只有用户明确同意才 `--commit`。

5. **容量结论对 ADTV 分位敏感**：25 分位 vs 中位相差 ~1.7 倍。报告必须写清用了哪个分位。

6. **T1.1 可能推翻「50 万可跑」**。如果实测达成率 <85%，这是本轮最有价值的负面发现，
   必须立刻改写 APPLICABILITY.md，而不是调参掩盖。

7. **整手取整会让实际暴露系统性偏低**（向下取整 + 现金沉淀），
   这本身是真实拖累，不允许「为了好看」改用向上取整或零股假设。
