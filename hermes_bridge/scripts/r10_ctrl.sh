#!/usr/bin/env bash
# R10：M=100 的隔离验证。
#
# 发现：IS 上 M=100 Calmar 均值 0.887 > 等权 M=50 的 0.66，但暴露也从 0.387 掉到 0.196。
# 必须排除「只是仓位减半」这个混淆：对照组 M=50 + max_exposure_pct=0.5（同量级暴露）。
#   若 M=50/exp0.5 也能拿到 ~0.88 Calmar → 是仓位缩放（纯风险标量），M=100 无特殊价值。
#   若 M=50/exp0.5 仍停在 ~0.66 → 改善来自 1% 粒度，是真实机制。
set -u
OUT="/media/felix/f/quant/tsp/tick-stock-panel/hermes_bridge/out/r10_ctrl"
mkdir -p "$OUT"
H="http://127.0.0.1:3018"

wait_ready() {
  for _ in $(seq 1 60); do
    if curl -s -m 3 -o /dev/null -w '%{http_code}' "$H/health" | grep -q 200; then sleep 2; return 0; fi
    sleep 3
  done
  echo "backend 未就绪"; return 1
}

run() {
  local tag="$1" body="$2"
  local f="$OUT/${tag}.json"
  [ -s "$f" ] && { echo "skip $tag"; return 0; }
  wait_ready || return 1
  local code
  code=$(curl -s -o "$f" -w '%{http_code}' -X POST "$H/api/backtest/strategy/run" \
    -H 'Content-Type: application/json' --max-time 900 -d "$body")
  if [ "$code" != "200" ]; then echo "$tag http=$code FAILED"; rm -f "$f"; sleep 10; return 1; fi
  python3 - "$f" "$tag" <<'PY'
import json, sys
s = json.load(open(sys.argv[1])).get("stats") or {}
print(sys.argv[2], {k: round(s[k], 4) for k in
      ("annual_return", "max_drawdown", "sharpe", "calmar", "n_trades", "avg_exposure")
      if s.get(k) is not None})
PY
}

# 1) 对照组：M=50 但 exposure 上限 0.5（同量级暴露，2% 粒度）
for c in "2020-01-13:2021-12-31:2020_2021" "2022-01-01:2023-12-31:2022_2023" "2024-01-01:2024-12-31:2024"; do
  IFS=':' read -r from to t <<<"$c"
  run "ctrlM50e05_${t}" "{\"strategy_id\":\"custom_hb_r7_full\",\"start\":\"$from\",\"end\":\"$to\",\"fees_pct\":0.0002,\"slippage_bps\":5.0,\"max_positions\":50,\"max_exposure_pct\":0.5,\"initial_capital\":1000000.0,\"asset_type\":\"stock\",\"mode\":\"position\",\"holding_days\":20,\"matching\":\"open_t+1\",\"force\":true}"
done

# 2) M=100 的 OOS 判定（只跑一次，参数已由 IS 选定）
run "m100_oos" '{"strategy_id":"custom_hb_r7_full","start":"2025-01-01","end":"2026-12-11","fees_pct":0.0002,"slippage_bps":5.0,"max_positions":100,"initial_capital":1000000.0,"asset_type":"stock","mode":"position","holding_days":20,"matching":"open_t+1","force":true}'

# 3) 同口径对照：M=50 exposure 0.5 的 OOS（判断 M=100 的 OOS 是否也只是缩放）
run "ctrlM50e05_oos" '{"strategy_id":"custom_hb_r7_full","start":"2025-01-01","end":"2026-12-11","fees_pct":0.0002,"slippage_bps":5.0,"max_positions":50,"max_exposure_pct":0.5,"initial_capital":1000000.0,"asset_type":"stock","mode":"position","holding_days":20,"matching":"open_t+1","force":true}'
echo CTRL_DONE
