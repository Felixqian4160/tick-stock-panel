#!/bin/bash
# 用法: drive_rule.sh <parquet> <tag>  → 注入并跑 6 年回测, 落盘 /tmp/<tag>_<year>.json
set -e
cd /media/felix/f/quant/tsp/tick-stock-panel
PARQ=$1; TAG=$2; M=${3:-30}
backend/.venv/bin/python scripts/dyn_ic_phase6_write_direct.py "$PARQ" dyn_ic_score > /dev/null 2>&1
echo "[$TAG] 注入完成"
for y in 2020 2021 2022 2023 2024 2025; do
  curl -s -m 55 -X POST "http://127.0.0.1:3018/api/backtest/strategy/run" \
    -H "Content-Type: application/json" \
    -d "{\"strategy_id\":\"custom_dyn_ic_composite\",\"start\":\"$y-01-01\",\"end\":\"$y-12-31\",\"max_positions\":$M,\"holding_days\":20,\"initial_capital\":1000000,\"mode\":\"position\",\"entry_fill\":\"open_t+1\",\"exit_fill\":\"close_t\",\"fees_pct\":0.0003,\"slippage_bps\":5}" \
    -o /tmp/${TAG}_${y}.json -w "" 2>/dev/null
  printf "%s " "$y"
done
echo "[$TAG] 6年回测完成"
