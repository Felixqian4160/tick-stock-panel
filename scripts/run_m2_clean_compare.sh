#!/usr/bin/env bash
# M2 多周期干净对比 - 同规则同K12同合同(mh21/20只/exp0.95)
set -e
cd /media/felix/f/quant/tsp/tick-stock-panel
PD=data/research/multiperiod_funnel_20261121/L3_multi_period_pools_20261123
for LB in 6 9 12; do
  echo "===== L${LB} =====" >> /tmp/m2_clean_compare.log
  systemd-run --user --scope -p MemoryMax=6G backend/.venv/bin/python scripts/run_lk12_tsp_backtest.py \
    --pools-file "$PD/lb${LB}_k12_pools.json" \
    --tag "M2_L${LB}_K12_20261123" \
    --max-positions 20 --max-hold-days 21 --max-exposure 0.95 --save-nav \
    >> /tmp/m2_clean_compare.log 2>&1
done
echo "M2_ALL_DONE" >> /tmp/m2_clean_compare.log