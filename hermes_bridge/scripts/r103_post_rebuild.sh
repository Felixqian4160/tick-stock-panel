#!/usr/bin/env bash
# R103 —— post-rebuild 补列钩子（GAP-D18 的 B 方案）。
#
# 背景：TSP 的 rebuild_latest_year() 重建 2026 factor_values 时，只物化「注册表里能算出」的因子。
# 我们加的 6 列（uf_val_ep/bp/sp/dy、uf_fin_ocf_ratio、uf_fin_accrual_inv）需要
# pe_ttm/ps_ttm/dv_ratio/net_operating_cash_flow/revenue/net_income/total_assets 这些输入，
# 而 TSP 因子引擎没有这些列 → 已试 1-A（登记进 data/user_data/custom_factors/）：
# 6 个因子注册成功，但 materialize_scoring_columns 静默跳过（无输入列）→ 重建后仍丢。
# 故改用 B：每次重建后手动跑本脚本补列。
#
# 用法：bash hermes_bridge/scripts/r103_post_rebuild.sh
# 退出码：0 = 552 列 + 契约 PASS；非 0 = 需要人工看
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$HERE" || exit 1
export TICK_HEAVY_MIN_AVAILABLE_BYTES=0

echo "=== 1) 补列（r101_restore_2026_cols）==="
../backend/.venv/bin/python scripts/r101_restore_2026_cols.py || exit 2

echo "=== 2) 契约校验 ==="
../backend/.venv/bin/python scripts/data_structure_contract.py --check || exit 3

echo "=== 3) 列数确认 ==="
../backend/.venv/bin/python - <<'PY'
import polars as pl
n = len(pl.read_parquet_schema('../../data/factor_values/2026.parquet'))
print('factor_values/2026.parquet cols =', n)
raise SystemExit(0 if n == 552 else 4)
PY
echo "POST-REBUILD RESTORE OK"
