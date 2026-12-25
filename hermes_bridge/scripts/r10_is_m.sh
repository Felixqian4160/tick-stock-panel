#!/usr/bin/env bash
# R10 IS：max_positions 单变量扫描。
#
# 假设：闸门用「候选数 round(gate*M)」表达暴露，粒度 = 1/M。
#       M=50 → 2% 粒度；M=100 → 1% 粒度，更接近模拟器的连续暴露缩放。
#       若差距来自粒度，M 越大 TSP 越接近模拟器，IS Calmar 应单调改善。
# 纪律：IS = 2020-01-13 ~ 2024-12-31（3 段 ≤2 年，避免 OOM），OOS 不参与。
set -u
OUTDIR="/media/felix/f/quant/tsp/tick-stock-panel/hermes_bridge/out/r10_ism"
mkdir -p "$OUTDIR"
H="http://127.0.0.1:3018"

wait_ready() {
  for _ in $(seq 1 60); do
    if curl -s -m 3 -o /dev/null -w '%{http_code}' "$H/health" | grep -q 200; then sleep 2; return 0; fi
    sleep 3
  done
  echo "backend 未就绪"; return 1
}

for M in 30 100; do
  for c in "2020-01-13:2021-12-31:2020_2021" "2022-01-01:2023-12-31:2022_2023" "2024-01-01:2024-12-31:2024"; do
    IFS=':' read -r from to tag <<<"$c"
    out="$OUTDIR/m${M}_${tag}.json"
    [ -s "$out" ] && { echo "skip m$M $tag"; continue; }
    wait_ready || exit 1
    code=$(curl -s -o "$out" -w '%{http_code}' -X POST "$H/api/backtest/strategy/run" \
      -H 'Content-Type: application/json' --max-time 900 \
      -d "{\"strategy_id\":\"custom_hb_r7_full\",\"start\":\"$from\",\"end\":\"$to\",\"fees_pct\":0.0002,\"slippage_bps\":5.0,\"max_positions\":$M,\"initial_capital\":1000000.0,\"asset_type\":\"stock\",\"mode\":\"position\",\"holding_days\":20,\"matching\":\"open_t+1\",\"force\":true}")
    if [ "$code" != "200" ]; then echo "m$M $tag http=$code FAILED"; rm -f "$out"; sleep 10; continue; fi
    python3 - "$out" "m$M $tag" <<'PY'
import json, sys
s = json.load(open(sys.argv[1])).get("stats") or {}
print(sys.argv[2], {k: round(s[k], 4) for k in
      ("annual_return", "max_drawdown", "sharpe", "calmar", "n_trades", "avg_exposure")
      if s.get(k) is not None})
PY
  done
done
echo M_DONE
