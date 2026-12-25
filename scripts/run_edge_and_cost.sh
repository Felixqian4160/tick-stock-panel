#!/usr/bin/env bash
# 边界检验: K/L 越小越好是否持续? 补 K5L10 / K10L5。
set -e
cd "$(dirname "$0")/.."

for cfg in "5 10" "10 5"; do
  set -- $cfg
  K=$1; L=$2; id="w60_K${K}L${L}"
  echo "=== score $id ==="
  TOP_K=$K IC_L=$L OFFSET=0 backend/.venv/bin/python scripts/w60_phase2_score.py 2>&1 | tail -2
  backend/.venv/bin/python scripts/dyn_ic_phase6_write_direct.py \
    "data/research/window_panels_20261215/score_w60_daily_K${K}_L${L}_o0.parquet" "$id" 2>&1 | tail -2 | head -1
  sed -e "s/custom_w60_icv_composite/custom_${id}/g" \
      -e "s/ext_w60_icv_score/ext_${id}_score/g" \
      -e "s/^MAX_HOLD_DAYS = 20/MAX_HOLD_DAYS = 15/" \
      data/strategies/custom/custom_w60_icv_composite.py \
      > "data/strategies/custom/custom_${id}.py"
  echo "=== bt $id ==="
  curl -s -m 580 -X POST localhost:3018/api/backtest/strategy/run \
    -H "Content-Type: application/json" \
    -d "{\"strategy_id\":\"custom_${id}\",\"start\":\"2019-04-01\",\"end\":\"2024-12-31\",\"max_positions\":30,\"holding_days\":15,\"fees_pct\":0.0003,\"slippage_bps\":5.0,\"initial_capital\":1000000,\"entry_fill\":\"open_t+1\",\"exit_fill\":\"close_t\",\"matching\":\"open_t+1\",\"price_basis\":\"qfq\",\"position_sizing\":\"equal\",\"mode\":\"position\",\"asset_type\":\"stock\"}" \
    -o "data/research/window_panels_20261215/bt/grid/${id}.json" \
    -w "HTTP %{http_code} %{size_download}B\n"
done

# 成本敏感性: 对最优两个候选做 2x / 4x 成本
for id in w60_K10L20 w60_K15L10; do
  for costs in "0.0006 10 2x" "0.001 15 4x"; do
    set -- $costs; f=$1; s=$2; lab=$3
    echo "=== $id cost $lab ==="
    curl -s -m 580 -X POST localhost:3018/api/backtest/strategy/run \
      -H "Content-Type: application/json" \
      -d "{\"strategy_id\":\"custom_${id}\",\"start\":\"2019-04-01\",\"end\":\"2024-12-31\",\"max_positions\":30,\"holding_days\":15,\"fees_pct\":${f},\"slippage_bps\":${s},\"initial_capital\":1000000,\"entry_fill\":\"open_t+1\",\"exit_fill\":\"close_t\",\"matching\":\"open_t+1\",\"price_basis\":\"qfq\",\"position_sizing\":\"equal\",\"mode\":\"position\",\"asset_type\":\"stock\"}" \
      -o "data/research/window_panels_20261215/bt/grid/${id}_cost_${f}.json" \
      -w "HTTP %{http_code} %{size_download}B\n"
  done
done
echo "DONE"
