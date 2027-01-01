#!/usr/bin/env python
# ruff: noqa: N806
"""R43 诊断 2（v2）：C20 那 3 天 MDD 的标的集中度 —— 完全复刻 simulate 的 cohort 逻辑。

**v1 已作废**：v1 用「等权 + 无暴露 + 只累加区间内 5 日」重算，得到 total_contrib = +0.0104
（正数、49 正 1 负），与实际 −6.35% 完全不符 —— 它没复刻 simulate 的
`acc[t+1:end] += (blk @ w) * e` / `out = acc / cnt` cohort 平均机制。
作废记录见 PREREG_EVENT_R43.md §11。

v2 逐行镜像 simulate：对每个 offset 跑完整历史 cohort，把 `(blk @ w)` 拆成 Σ_k w_k·blk[:,k]，
逐标的累加「权重 × 收益 × 暴露」，再按 cnt 同构归一，最后在目标区间内比较各标的贡献占比。

只读产物，不改任何基线。

用法：
  TICK_HEAVY_MIN_AVAILABLE_BYTES=0 ../backend/.venv/bin/python scripts/r43_dd_concentration.py
输出：hermes_bridge/out/r43_dd_concentration.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parents[1]
OUT = HERE / "out"

sys.path.insert(0, str(HERE / "scripts"))

from r29_candidates import (  # noqa: E402
    HOLD,
    M_POS,
    OFFSETS,
    causal_ladder,
    vol_matrix,
)
from r34_external_lab import pct_rank  # noqa: E402
from r35_valuation_lab import restrict  # noqa: E402
from r41_fullu_lab import load_log_float_mv  # noqa: E402
from r42_swlab import build_sw_industry  # noqa: E402

SPAN = ("2025-09-01", "2025-09-04")   # §11 更正后的真实峰谷（nav 索引 ↔ rp 索引 −1）
EXPECTED_SPAN_RET = -0.063484         # 用于自检复刻是否正确


def main() -> int:
    ret = np.load(OUT / "_cache_ret.npy")
    dates = np.load(OUT / "_cache_dates.npy").astype(str)
    syms = np.load(OUT / "_cache_symbols.npy").astype(str)
    u0 = np.load(OUT / "_score_icw_w20_u0.npy")
    breadth = np.load(OUT / "_r5_breadth.npy")
    mom60 = np.load(OUT / "_r5_mom60.npy")
    T, N = ret.shape
    vol = vol_matrix(ret, 60)
    exp = np.minimum(causal_ladder(breadth, 0.65, 0.20), causal_ladder(mom60, 0.00, -0.10))
    logmv = load_log_float_mv(dates, syms)
    u0r, mvr = pct_rank(u0), pct_rank(logmv)
    c20 = restrict(u0r - mvr, np.isfinite(u0r) & np.isfinite(mvr))

    m = np.flatnonzero((dates >= SPAN[0]) & (dates <= SPAN[1]))
    if m.size < 2:
        print("区间内无交易日")
        return 1
    # 峰值在 SPAN[0] 收盘 → 亏损日是 m[1:]（不含峰值日自身）
    loss_days = set(m[1:].tolist())

    x = np.nan_to_num(ret, nan=0.0)
    contrib = np.zeros(N)      # Σ_loss_days Σ_offsets w_k·r·e / cnt   （与组合日收益同单位）
    port_by_day = np.zeros(T)

    for off in OFFSETS:
        # ── pass 1：算该 offset 的 cnt[d]（只与调仓网格有关，与收益无关）
        cnt = np.zeros(T)
        held: list[int] = []
        cohorts: list[tuple[int, np.ndarray, np.ndarray]] = []   # (t, top, w)
        for t in range(0, T - 1):
            if (t - off) % HOLD != 0:
                continue
            row = c20[t]
            ok = np.flatnonzero(~np.isnan(row))
            if ok.size == 0:
                continue
            order = ok[np.argsort(-row[ok])]
            keep_pool = set(order[:M_POS].tolist())
            keep = [s for s in held if s in keep_pool]
            for s in order[: min(M_POS, order.size)]:
                if len(keep) >= M_POS:
                    break
                if s not in keep:
                    keep.append(s)
            held = keep
            top = np.array(keep[:M_POS], dtype="int64")
            if top.size == 0:
                continue
            v = vol[t][top]
            w = np.where(np.isfinite(v) & (v > 0), 1.0 / np.maximum(v, 1e-9), np.nan)
            w = np.where(np.isfinite(w), w,
                         np.nanmedian(w) if np.isfinite(w).any() else 1.0)
            sw = w.sum()
            if not np.isfinite(sw) or sw <= 0:
                continue
            w = w / sw
            end = min(t + 1 + HOLD, T)
            cnt[t + 1:end] += 1
            cohorts.append((t, top, w))

        # ── pass 2：按 cnt 归一，只累加亏损日
        for (t, top, w) in cohorts:
            end = min(t + 1 + HOLD, T)
            e = exp[t + 1:end]
            for di, d in enumerate(range(t + 1, end)):
                if d not in loss_days:
                    continue
                nd = cnt[d]
                if nd <= 0:
                    continue
                ed = e[di]
                for k, s in enumerate(top):
                    if not np.isfinite(w[k]):
                        continue
                    contrib[s] += float(w[k] * x[d, s] * ed) / nd
                port_by_day[d] += float((x[d, top] @ w) * ed) / nd / len(OFFSETS)

    port_span = float(np.prod(1 + port_by_day[m[1:]]) - 1)
    recon_ok = bool(abs(port_span - EXPECTED_SPAN_RET) < 0.004)

    per_sym = contrib   # contrib 已按 cnt 归一，与组合日收益同单位，无需再除
    order = np.argsort(contrib)
    tot = float(contrib.sum())
    top5 = float(contrib[order[:5]].sum() / tot) if tot != 0 else float("nan")

    ind, _ = build_sw_industry(dates, syms)
    ind_of = ind[int(m[m.size // 2])]
    by_ind: dict[str, float] = {}
    for i in range(N):
        if abs(contrib[i]) < 1e-12:
            continue
        k = int(ind_of[i]) if np.isfinite(ind_of[i]) else -1
        by_ind[f"ind_{k}"] = by_ind.get(f"ind_{k}", 0.0) + float(contrib[i])
    worst_ind = sorted(by_ind.items(), key=lambda z: z[1])[:5]

    verdict = ("少数标的集中（可做个股层）" if top5 == top5 and top5 >= 0.50
               else "分散同跌（个股层抓不到，须动暴露）")

    out = {
        "target": "C20 (= R41·H01)", "span": list(SPAN), "n_days": int(m.size),
        "recon_port_span_return": port_span,
        "recon_check_ok": recon_ok,
        "recon_expected": EXPECTED_SPAN_RET,
        "total_contrib": tot,
        "n_negative": int((contrib < 0).sum()), "n_positive": int((contrib > 0).sum()),
        "top5_share_of_loss": top5,
        "top_contributors": [{"symbol": str(syms[i]),
                              "contrib_pp": round(float(contrib[i] * 100), 4),
                              "per_day_pp": round(float(per_sym[i] * 100), 4)}
                             for i in order[:12]],
        "worst_industries": [{"industry": k, "contrib_pp": round(v * 100, 4)}
                             for k, v in worst_ind],
        "verdict": verdict,
        "threshold": "前 5 只 ≥50% 总跌幅 → 集中度问题；否则分散同跌",
        "caveat": ("区间仅 3 日，单标的贡献方差大；已复刻 invvol 权重/暴露/入场成本，"
                   "未复刻 exposure 变动成本项"),
    }
    (OUT / "r43_dd_concentration.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
