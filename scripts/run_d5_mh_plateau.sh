#!/usr/bin/env bash
# D5 mh19-23 平台复测 - 新池 K12, 完整数据代, 2015-2026
set -e
cd /media/felix/f/quant/tsp/tick-stock-panel
POOLS=data/research/multiperiod_funnel_20261121/l3_opt_thr07_k12_pools_2014_2026_full_data.json
for MH in 19 20 21 22 23; do
  echo "===== MH${MH} =====" 2>&1 | tee -a /tmp/d5_mh_plateau.log
  systemd-run --user --scope -p MemoryMax=6G backend/.venv/bin/python scripts/run_lk12_tsp_backtest.py \
    --pools-file "$POOLS" --tag "D5_MH${MH}_20261123" \
    --max-positions 20 --max-hold-days $MH --max-exposure 0.95 \
    >> /tmp/d5_mh_plateau.log 2>&1
done
echo "D5_ALL_DONE" >> /tmp/d5_mh_plateau.log