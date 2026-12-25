#!/usr/bin/env bash
# 分段回测：4 个两年区间 × 固定配置（W60 K15 L250 M30, 排名退出 + 排名加权）
set -u
cd /media/felix/f/quant/tsp/tick-stock-panel || exit 1
OUTDIR=/tmp/seg
mkdir -p "$OUTDIR"

run() {
  local s=$1 e=$2 tag=$3 cap=$4
  local body
  if [ "$cap" = "none" ]; then
    body=$(printf '{"strategy_id":"custom_w60_K15L250_o0_rank_m30","start":"%s","end":"%s","max_positions":30,"holding_days":20,"fees_pct":0.0003,"slippage_bps":5.0,"initial_capital":1000000,"entry_fill":"open_t+1","exit_fill":"open_t+1","matching":"open_t+1","price_basis":"qfq","position_sizing":"policy","position_policy":"up_rank_weight","position_policy_params":{"power":1.0},"mode":"position","asset_type":"stock","force":true}' "$s" "$e")
  else
    body=$(printf '{"strategy_id":"custom_w60_K15L250_o0_rank_m30","start":"%s","end":"%s","max_positions":30,"holding_days":20,"fees_pct":0.0003,"slippage_bps":5.0,"initial_capital":1000000,"entry_fill":"open_t+1","exit_fill":"open_t+1","matching":"open_t+1","price_basis":"qfq","position_sizing":"policy","position_policy":"up_rank_weight","position_policy_params":{"power":1.0,"max_position_pct":%s},"mode":"position","asset_type":"stock","force":true}' "$s" "$e" "$cap")
  fi
  curl -s -m 550 -X POST localhost:3018/api/backtest/strategy/run \
    -H 'Content-Type: application/json' -d "$body" \
    -o "$OUTDIR/${tag}_${cap}.json" \
    -w "${tag} cap=${cap} HTTP %{http_code} %{size_download}B\n"
}

for seg in "2019-01-01 2020-12-31 s1920" "2021-01-01 2022-12-31 s2122" "2023-01-01 2024-12-31 s2324" "2025-01-01 2026-12-31 s2526"; do
  set -- $seg
  run "$1" "$2" "$3" "0.08"
done
