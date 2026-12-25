#!/usr/bin/env bash
set -e
cd /media/felix/f/quant/tsp/tick-stock-panel
PY=/media/felix/f/quant/tsp/tick-stock-panel/backend/.venv/bin/python

echo "=== PHASE 1: rebuild factor_values with warmup (2014-2026) ==="
for y in 2014 2015 2016 2017 2018 2019 2020 2021 2022 2023 2024 2025 2026; do
  echo "--- $y ---"
  $PY scripts/build_factor_values_one.py $y 2>&1 | tail -2
done

echo "=== PHASE 2: rebuild lb libs (2016-2026; 2015 now has warmup so keep 2015 too) ==="
for y in 2015 2016 2017 2018 2019 2020 2021 2022 2023 2024 2025 2026; do
  echo "--- $y ---"
  rm -rf data/research/factor_matrix_lb/$y
  $PY scripts/build_lookback_value_libs.py $y 2>&1 | tail -4
done

echo "ALL_DONE"