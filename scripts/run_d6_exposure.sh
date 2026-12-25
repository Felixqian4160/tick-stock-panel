#!/usr/bin/env bash
# D6 仓位复测 - 新池 K12, 完整数据代, mh21, 2015-2026
set -e
cd /media/felix/f/quant/tsp/tick-stock-panel
POOLS=data/research/multiperiod_funnel_20261121/l3_opt_thr07_k12_pools_2014_2026_full_data.json
for EXP in 0.85 0.70; do
  echo "===== EXP${EXP} =====" >> /tmp/d6_exposure.log
  systemd-run --user --scope -p MemoryMax=6G backend/.venv/bin/python scripts/run_lk12_tsp_backtest.py \
    --pools-file "$POOLS" --tag "D6_EXP${EXP}_20261123" \
    --max-positions 20 --max-hold-days 21 --max-exposure $EXP --save-nav \
    >> /tmp/d6_exposure.log 2>&1
done
echo "D6_ALL_DONE" >> /tmp/d6_exposure.log