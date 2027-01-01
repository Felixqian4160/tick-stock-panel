#!/usr/bin/env bash
# 用法: bash scripts/run_one_cfg.sh <cfg> <cap> <tag_prefix> [区间列表]
set -u
cd /media/felix/f/quant/tsp/tick-stock-panel || exit 1
CFG=$1; CAP=$2; PRE=$3
mkdir -p /tmp/seg

run() {
  local s=$1 e=$2 tag=$3
  curl -s -m 550 -X POST localhost:3018/api/backtest/strategy/run \
    -H 'Content-Type: application/json' \
    -d "{\"strategy_id\":\"custom_${CFG}_rank_m30\",\"start\":\"${s}\",\"end\":\"${e}\",\"max_positions\":30,\"holding_days\":20,\"fees_pct\":0.0003,\"slippage_bps\":5.0,\"initial_capital\":1000000,\"entry_fill\":\"open_t+1\",\"exit_fill\":\"open_t+1\",\"matching\":\"open_t+1\",\"price_basis\":\"qfq\",\"position_sizing\":\"policy\",\"position_policy\":\"up_rank_weight\",\"position_policy_params\":{\"power\":1.0,\"max_position_pct\":${CAP}},\"mode\":\"position\",\"asset_type\":\"stock\",\"force\":true}" \
    -o "/tmp/seg/${PRE}_${tag}.json" -w "${PRE} ${tag} HTTP %{http_code} %{size_download}B\n"
}

for seg in "2019-01-01 2020-12-31 s1920" "2021-01-01 2022-12-31 s2122" "2023-01-01 2024-12-31 s2324" "2025-01-01 2026-12-31 s2526"; do
  set -- $seg
  run "$1" "$2" "$3"
done
