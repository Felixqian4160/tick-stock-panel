#!/usr/bin/env bash
# R10 IS 选参网格（严格串行，每段 ≤2 年 —— 3 年区间实测把 TSP worker 打到 OOM，峰值 25.7G）。
#
# 纪律：IS = 2020-01-13 ~ 2024-12-31，只用于选 dd_span；
#       OOS = 2025-01-01 ~ 2026-12-11，只在选完后判一次。
# 目的：判断「回撤预算缩放」相对纯 invvol 基线在 IS 上是否真有增量。
set -u
OUTDIR="/media/felix/f/quant/tsp/tick-stock-panel/hermes_bridge/out/r10_is"
mkdir -p "$OUTDIR"
H="http://127.0.0.1:3018"

wait_ready() {
  for _ in $(seq 1 60); do
    if curl -s -m 3 -o /dev/null -w '%{http_code}' "$H/health" | grep -q 200; then
      sleep 2; return 0
    fi
    sleep 3
  done
  echo "backend 未就绪"; return 1
}

run_one() {
  local policy="$1" params="$2" from="$3" to="$4" tag="$5"
  local out="$OUTDIR/${tag}.json"
  [ -s "$out" ] && { echo "skip $tag"; return 0; }
  wait_ready || return 1
  local body
  body=$(cat <<EOF
{"strategy_id":"custom_hb_r7_full","start":"$from","end":"$to",
 "fees_pct":0.0002,"slippage_bps":5.0,"max_positions":50,"initial_capital":1000000.0,
 "asset_type":"stock","mode":"position","holding_days":20,"matching":"open_t+1",
 "position_sizing":"policy","position_policy":"$policy","position_policy_params":$params,
 "force":true}
EOF
)
  local code
  code=$(curl -s -o "$out" -w '%{http_code}' -X POST "$H/api/backtest/strategy/run" \
         -H 'Content-Type: application/json' -d "$body" --max-time 900)
  if [ "$code" != "200" ]; then
    echo "$tag http=$code FAILED"; rm -f "$out"; sleep 10; return 1
  fi
  python3 - "$out" "$tag" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
s = d.get("stats") or {}
if not s:
    print(sys.argv[2], "NO_STATS"); raise SystemExit(0)
print(sys.argv[2], {k: round(s[k], 4) for k in
      ("annual_return", "max_drawdown", "sharpe", "calmar", "n_trades", "avg_exposure")
      if s.get(k) is not None})
PY
}

CHUNKS=("2020-01-13:2021-12-31:2020_2021" "2022-01-01:2023-12-31:2022_2023" "2024-01-01:2024-12-31:2024")

for span in 0.10 0.15 0.20; do
  for c in "${CHUNKS[@]}"; do
    IFS=':' read -r from to tag <<<"$c"
    run_one up_invvol_dd "{\"vol_window\":60,\"min_obs\":20,\"dd_span\":$span,\"floor\":0.30}" \
      "$from" "$to" "dd${span}_${tag}"
  done
done

for c in "${CHUNKS[@]}"; do
  IFS=':' read -r from to tag <<<"$c"
  run_one up_invvol60 '{"vol_window":60,"min_obs":20}' "$from" "$to" "base_${tag}"
done
echo IS_DONE
