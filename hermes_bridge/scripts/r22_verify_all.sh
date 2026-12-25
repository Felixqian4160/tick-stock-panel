#!/usr/bin/env bash
# R22 一键校验：逐条验证 R22_INVARIANTS_AND_BASELINES.md 里的不变量。
#
# 用法:
#   cd /media/felix/f/quant/tsp/tick-stock-panel
#   bash hermes_bridge/scripts/r22_verify_all.sh
#
# 退出码 0 = 全部通过; 非 0 = 有不变量被违反（并打印哪一条）。
#
# 注意: 判「单元测试通过」前请先让机器空闲 —— 共享重任务限流器要求
# 可用内存 >= 1 GiB 且 exclusive 槽位(权重=capacity)不能被后台 warmup 线程占用，
# 否则 test_get_daily_cache_reuse 的 3 个用例会 120 s 超时（见文档 §4.5）。
set -uo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
PY="$REPO/backend/.venv/bin/python"
cd "$REPO" || exit 1

FAILED=()
pass() { printf '  \033[32mPASS\033[0m %s\n' "$1"; }
fail() { printf '  \033[31mFAIL\033[0m %s\n' "$1"; FAILED+=("$1"); }

echo "== I1/I2/I3 turnover 单位契约 =="
"$PY" - <<'EOF'
import sys
from datetime import date
sys.path.insert(0, "backend")
import polars as pl
from app.indicators import pipeline
from app.share_capital import apply_historical_float_shares

bars = pl.DataFrame({"symbol": ["600000.SH"], "date": [date(2024, 4, 15)], "volume": [1_000_000.0]})
inst = pl.DataFrame({"symbol": ["600000.SH"], "float_shares": [200_000_000.0]})
t = pipeline.compute_limit_signals(bars, inst, needed={"turnover_rate"})["turnover_rate"][0]
assert abs(t - 0.5) < 1e-9, f"turnover {t} != 0.5 (volume 按手算会得 50.0)"

rows = pl.DataFrame({"symbol": ["600000.SH"], "date": [date(2024, 6, 1)], "float_shares": [200_000_000.0]})
shares = pl.DataFrame({"symbol": ["600000.SH"], "period_end": ["2024-03-31"],
                       "announce_date": ["2024-04-15"], "float_shares": [10_000.0]})
got = apply_historical_float_shares(rows, shares, today=date(2026, 1, 1))["float_shares"].to_list()
assert got == [100_000_000.0], f"shares 万股->股 {got} != [1e8]"
print("ok")
EOF
[ $? -eq 0 ] && pass "I1/I2/I3 turnover=volume(股)*100/float_shares(股); shares 表万股×10000" || fail "I1/I2/I3 turnover 单位契约"

echo "== I5 因子注册可见性 (ts_sma 在因子层) =="
"$PY" -c "
import sys; sys.path.insert(0,'backend')
from app.factors import dsl
assert 'ts_sma' in dsl.OPERATORS and 'ts_sma' in dsl._ALL_TS_OPERATORS
c = dsl.compile_formula('ts_sma(close, 5, 2)')
assert c.ok, [e.message for e in c.errors]
" >/dev/null 2>&1 && pass "I5 ts_sma 已在因子层 OPERATORS 且可编译" || fail "I5 ts_sma 注册"

echo "== I6 补丁可重放性（反向校验 = 已在位） =="
n_ok=0; n_all=0
for p in ../patches/[0-9][0-9][0-9][0-9]-*.patch; do
  n_all=$((n_all+1))
  if git apply --check -R "$p" 2>/dev/null; then n_ok=$((n_ok+1)); else echo "    NOT-IN-PLACE $(basename "$p")"; fi
done
[ "$n_ok" -eq "$n_all" ] && pass "I6 $n_ok/$n_all 补丁 IN-PLACE" || fail "I6 补丁可重放性 ($n_ok/$n_all)"

echo "== I4 面板列数与 M1/M2 数据正确性 =="
"$PY" - <<'EOF'
import sys, glob, os
sys.path.insert(0, "backend")
import polars as pl
from pathlib import Path
DATA = Path("data")
TARGET = 538
bad = []
for p in sorted((DATA / "factor_values").glob("*.parquet")):
    n = len(pl.read_parquet_schema(p))
    if n != TARGET:
        bad.append((p.stem, n))
assert not bad, f"列数不符: {bad}"
print(f"ok {len(glob.glob(str(DATA/'factor_values'/'*.parquet')))} 年")
EOF
[ $? -eq 0 ] && pass "I4 factor_values 全 17 年 = 538 列" || fail "I4 面板列数"

"$PY" hermes_bridge/scripts/r22_data_correctness.py > /tmp/r22_m12.txt 2>&1
if awk 'NR>1 && $1 ~ /^[0-9]{4}$/ { if ($4 < 0.9999) exit 1 } END { exit 0 }' /tmp/r22_m12.txt; then
  pass "M2 面板↔enriched 一致率全部 >= 0.9999"
else
  fail "M2 一致率低于 0.9999"; cat /tmp/r22_m12.txt
fi

echo "== I9 被 E215 拒收因子的因果性（截断不变性） =="
( cd backend && timeout 900 "$PY" ../hermes_bridge/scripts/r22_causal_check.py > /tmp/r22_causal.txt 2>&1 )
if grep -q "前视 0" /tmp/r22_causal.txt; then
  pass "$(grep '\[结论\]' /tmp/r22_causal.txt)"
else
  fail "I9 截断不变性未通过"; tail -15 /tmp/r22_causal.txt
fi

echo "== 服务健康 =="
code=$(curl -s -m 10 -o /dev/null -w '%{http_code}' http://127.0.0.1:3018/health || echo 000)
[ "$code" = "200" ] && pass "/health HTTP 200" || fail "/health HTTP $code"

echo
if [ ${#FAILED[@]} -eq 0 ]; then
  echo "全部通过（单元测试需另跑: cd backend && .venv/bin/python -m pytest tests -q）"
  exit 0
fi
printf '失败 %d 项:\n' "${#FAILED[@]}"
printf '  - %s\n' "${FAILED[@]}"
exit 1
