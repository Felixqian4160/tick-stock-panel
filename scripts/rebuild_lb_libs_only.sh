#!/usr/bin/env bash
set -e
cd /media/felix/f/quant/tsp/tick-stock-panel
PY=/media/felix/f/quant/tsp/tick-stock-panel/backend/.venv/bin/python

echo "=== REBUILD lb libs with 70% min_samples (2015-2026) ==="
for y in 2015 2016 2017 2018 2019 2020 2021 2022 2023 2024 2025 2026; do
  echo "--- $y ---"
  rm -rf data/research/factor_matrix_lb/$y
  $PY scripts/build_lookback_value_libs.py $y 2>&1 | tail -4
done
echo "ALL_DONE"