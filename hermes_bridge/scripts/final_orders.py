"""定稿策略 → 最新调仓日的建议指令（只输出，不下单）。

契约与桥接器一致：symbol / action / qty_ratio / signal_source / strategy_version / timestamp。
qty_ratio = 目标组合权重（w_regime × 1/M），空仓部分留现金。

**配置必须与审计口径一致（R11 修复 D3）**：
  旧版本用 `icw_small` 分数 + 单闸门（breadth 0.55/0.40），OOS 实测
  +11.12% / MDD −13.47% / Calmar 0.826 —— 与审计宣称的 −6.80% / 2.285 差一倍。
  现在改为直接调用 `audit_r7.gate_indep`（双闸门 0.65/0.20/l1=0.30）+ w20 分数，
  从构造上保证「生产 == 被审计」，并有 `tests/test_r11_prod_audit_parity.py` 锁死。

运行: ../backend/.venv/bin/python scripts/final_orders.py
"""
from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

BRIDGE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BRIDGE / "scripts"))

import audit_r7 as audit  # noqa: E402
from adaptive_lab import HOLD, OUT, load_all  # noqa: E402

# 与审计完全一致的定稿配置（任何漂移都会被 test_r11_prod_audit_parity 抓到）
FINAL_SCORE = "_score_icw_w20.npy"
FINAL_M = audit.M_POS
FINAL_B_HI, FINAL_B_LO, FINAL_L1 = audit.B_HI, audit.B_LO, audit.L1


def main() -> int:
    _ret, dates, _mkt, breadth = load_all()
    symbols = list(np.load(OUT / "_cache_symbols.npy"))
    sc = np.load(OUT / FINAL_SCORE)
    mom60 = np.load(OUT / "_r5_mom60.npy")

    # ── D4 stale 检查：最新有效打分日之后若有超过 HOLD 个交易日，说明数据没更新 ──
    valid_days = np.flatnonzero(np.isfinite(sc).any(axis=1))
    t_last_valid = int(valid_days[-1])
    t_end = sc.shape[0] - 1
    lag_days = t_end - t_last_valid
    if lag_days > HOLD:
        raise SystemExit(
            f"[orders] STALE：最新有效打分 {str(dates[t_last_valid])[:10]}，"
            f"面板末 {str(dates[t_end])[:10]}，落后 {lag_days} 个交易日 > HOLD={HOLD}。"
            f"请先重算 score（scripts/build_score.py）再出指令。")

    # 用 offset=0 的最新调仓日作为「下一次调仓」示例
    t_last = max(t for t in range(sc.shape[0]) if (t - 0) % HOLD == 0 and np.any(~np.isnan(sc[t])))
    row = sc[t_last]
    ok = np.flatnonzero(~np.isnan(row))
    top = ok[np.argsort(-row[ok])[: FINAL_M]]

    # 因果暴露度：与审计**同一个函数**（gate_indep 已内含 1 日滞后）
    w_all = audit.gate_indep(breadth, mom60, l1=FINAL_L1)
    w = float(w_all[t_last])
    if not np.isfinite(w):
        w = 0.0

    per = w / len(top) if len(top) else 0.0
    ts = datetime.now(UTC).astimezone().isoformat()
    ver = (f"r11/w20+dual_gate({FINAL_B_HI}/{FINAL_B_LO}/l1={FINAL_L1})"
           f"@m{FINAL_M}/{ts[:10]}")
    ins = [{"symbol": symbols[j], "action": "buy", "qty_ratio": round(per, 6),
            "signal_source": "tsp:factor:icw_w20_top50",
            "strategy_version": ver, "timestamp": ts, "score": round(float(row[j]), 6)}
           for j in top]
    cash = round(max(0.0, 1.0 - w), 6)
    payload = {
        "rebalance_date": str(dates[t_last]),
        "regime_exposure": round(w, 4),
        "cash_ratio": cash,
        "n_positions": len(ins),
        "per_position_ratio": round(per, 6),
        "instructions": ins,
        "note": "仅建议指令，不自动下单；qty_ratio 为组合权重，现金部分不下单",
    }
    (OUT / "final_instructions.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[orders] {dates[t_last]} | 暴露 {w:.2f} 现金 {cash:.2f} | {len(ins)} 只 × {per:.4f}")
    print("[orders] 首 3 条: " + ", ".join(f"{i['symbol']}({i['qty_ratio']})" for i in ins[:3]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())