#!/usr/bin/env bash
# R10 IS 补充：equal（无 position policy）三段，用于判断 invvol 是否在 IS 上有增量。
set -u
OUTDIR="/media/felix/f/quant/tsp/tick-stock-panel/hermes_bridge/out/r10_is"
H="http://127.0.0.1:3018"

wait_ready() {
  for _ in $(seq 1 60); do
    if curl -s -m 3 -o /dev/null -w '%{http_code}' "$H/health" | grep -q 200; then sleep 2; return 0; fi
    sleep 3
  done
  return 1
}

for c in "2020-01-13:2021-12-31:2020_2021" "2022-01-01:2023-12-31:2022_2023" "2024-01-01:2024-12-31:2024"; do
  IFS=':' read -r from to tag <<<"$c"
  out="$OUTDIR/eq_${tag}.json"
  [ -s "$out" ] && { echo "skip eq_$tag"; continue; }
  wait_ready || exit 1
  code=$(curl -s -o "$out" -w '%{http_code}' -X POST "$H/api/backtest/strategy/run" \
    -H 'Content-Type: application/json' --max-time 900 \
    -d "{\"strategy_id\":\"custom_hb_r7_full\",\"start\":\"$from\",\"end\":\"$to\",\"fees_pct\":0.0002,\"slippage_bps\":5.0,\"max_positions\":50,\"initial_capital\":1000000.0,\"asset_type\":\"stock\",\"mode\":\"position\",\"holding_days\":20,\"matching\":\"open_t+1\",\"force\":true}")
  if [ "$code" != "200" ]; then echo "eq_$tag http=$code FAILED"; rm -f "$out"; sleep 10; continue; fi
  python3 - "$out" "eq_$tag" <<'PY'
import json, sys
s = json.load(open(sys.argv[1])).get("stats") or {}
print(sys.argv[2], {k: round(s[k], 4) for k in
      ("annual_return", "max_drawdown", "sharpe", "calmar", "n_trades", "avg_exposure")
      if s.get(k) is not None})
PY
done
echo EQ_DONE
