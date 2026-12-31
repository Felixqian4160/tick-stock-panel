#!/usr/bin/env bash
# R109 —— 盘后管道之后的一键修复（把每天要手动跑的 4 个修复脚本合并）。
#
# 背景：TSP 盘后管道（15:35 / 手工 /api/pipeline/run）跑完后会留下 4 个已知问题：
#   a) kline_daily_raw 停在昨天（raw sink 无调用点，GAP-D14）
#   b) adj_factor 新同步的除权行 `date` 列为 null（_align_adj_factor_frame 丢列，GAP-D17）
#   c) 2026 factor_values 被 rebuild_latest_year() 重建 → 丢 6 列 + 2 列回填清空（GAP-D18）
#   d) 重建/恢复后 factor_values 行序与 yearly 不一致（unique() 不保序）
#
# 本脚本按顺序跑 4 个修复 + 契约校验 + freshness 检查；每一步都是幂等的。
# 用法：bash hermes_bridge/scripts/r109_post_pipeline_fix.sh
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$HERE" || exit 1
export TICK_HEAVY_MIN_AVAILABLE_BYTES=0
PY="$HERE/../backend/.venv/bin/python"

echo "=== 1) raw 回补（r97b）===";      $PY scripts/r97b_backfill_raw.py    | tail -2 || exit 11
echo "=== 2) adj date 回填（r98）===";   $PY scripts/r98_fix_adj_date.py      | tail -2 || exit 12
echo "=== 3) 2026 补列（r101）===";      $PY scripts/r101_restore_2026_cols.py | tail -2 || exit 13
echo "=== 4) 行序恢复（r97）===";        $PY scripts/r97_restore_row_order.py  | tail -2 || exit 14
echo "=== 5) 契约校验 ===";              $PY scripts/data_structure_contract.py --check | tail -1 || exit 15
echo "=== 6) freshness ==="
(cd .. && $PY scripts/verify_panel_freshness.py 2>&1 | grep -E "结果") || exit 16
echo "POST-PIPELINE FIX DONE"
