#!/usr/bin/env bash
# R10 IS 补充：逆波动加权窗口 vol_window ∈ {20, 120}（对照 60 基线）
# 严格串行、每段 ≤2 年（3 年段实测 OOM）。IS 只选参，OOS 不参与。
set -u
OUTDIR="/media/felix/f/quant/tsp/tick-stock-panel/hermes_bridge/out/r10_is"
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
  local vw="$1" from="$2" to="$3" tag="$4"
  local out="$OUTDIR/${tag}.json"
  [ -s "$out" ] && { echo "skip $tag"; return 0; }
  wait_ready || return 1
  local body
  body=$(cat <<EOF
{"strategy_id":"custom_hb_r7_full","start":"$from","end":"$to",
 "fees_pct":0.0002,"slippage_bps":5.0,"max_positions":50,"initial_capital":1000000.0,
 "asset_type":"stock","mode":"position","holding_days":20,"matching":"open_t+1",
 "position_sizing":"policy","position_policy":"up_invvol60",
 "position_policy_params":{"vol_window":$vw,"min_obs":20},
 "force":true}
EOF
)
  local code
  code=$(curl -s -o "$out" -w '%{http_code}' -X POST "$H/api/backtest/strategy/run" \
         -H 'Content-Type: application/json' -d "$body" --max-time 900)
  if [ "$code" != "200" ]; then echo "$tag http=$code FAILED"; rm -f "$out"; sleep 10; return 1; fi
  python3 - "$out" "$tag" <<'PY'
import json, sys
d = json.load(open(sys.argv[1])); s = d.get("stats") or {}
print(sys.argv[2], {k: round(s[k], 4) for k in
      ("annual_return", "max_drawdown", "sharpe", "calmar", "n_trades", "avg_exposure")
      if s.get(k) is not None})
PY
}

CHUNKS=("2020-01-13:2021-12-31:2020_2021" "2022-01-01:2023-12-31:2022_2023" "2024-01-01:2024-12-31:2024")
for vw in 20 120; do
  for c in "${CHUNKS[@]}"; do
    IFS=':' read -r from to tag <<<"$c"
    run_one "$vw" "$from" "$to" "vw${vw}_${tag}"
  done
done
echo VW_DONE
