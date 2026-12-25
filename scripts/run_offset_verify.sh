#!/usr/bin/env bash
# K10L20 的 5 offset 相位验证 (2021-2024, 含 2022 熊市)。
# offset 只改调仓相位, 用于获得无偏预期 (单相位是 winner's curse)。
set -e
cd "$(dirname "$0")/.."

for O in 1 2 3 4; do
  id="w60_K10L20_o${O}"
  echo "=== score $id ==="
  TOP_K=10 IC_L=20 OFFSET=$O OUT="data/research/window_panels_20261215/score_w60_daily_K10_L20_o${O}.parquet" \
    backend/.venv/bin/python scripts/w60_phase2_score.py 2>&1 | tail -2
  backend/.venv/bin/python scripts/dyn_ic_phase6_write_direct.py \
    "data/research/window_panels_20261215/score_w60_daily_K10_L20_o${O}.parquet" "$id" 2>&1 | tail -2 | head -1
  sed -e "s/custom_w60_icv_composite/custom_${id}/g" \
      -e "s/ext_w60_icv_score/ext_${id}_score/g" \
      -e "s/^MAX_HOLD_DAYS = 20/MAX_HOLD_DAYS = 15/" \
      data/strategies/custom/custom_w60_icv_composite.py \
      > "data/strategies/custom/custom_${id}.py"
  echo "=== bt $id ==="
  curl -s -m 580 -X POST localhost:3018/api/backtest/strategy/run \
    -H "Content-Type: application/json" \
    -d "{\"strategy_id\":\"custom_${id}\",\"start\":\"2021-01-01\",\"end\":\"2024-12-31\",\"max_positions\":30,\"holding_days\":15,\"fees_pct\":0.0003,\"slippage_bps\":5.0,\"initial_capital\":1000000,\"entry_fill\":\"open_t+1\",\"exit_fill\":\"close_t\",\"matching\":\"open_t+1\",\"price_basis\":\"qfq\",\"position_sizing\":\"equal\",\"mode\":\"position\",\"asset_type\":\"stock\"}" \
    -o "data/research/window_panels_20261215/bt/grid/${id}_2124.json" \
    -w "HTTP %{http_code} %{size_download}B\n"
  sleep 4
done
echo "DONE"
