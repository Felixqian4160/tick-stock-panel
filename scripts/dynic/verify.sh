#!/usr/bin/env bash
# dynic 工程一键验收 — 证明工程可正常运行。
#
# 用法:
#   bash scripts/dynic/verify.sh          # 快速验收 (~20s)
#   bash scripts/dynic/verify.sh --full   # 含完整引擎测试套件 (~3min)
#
# 退出码: 0 = 全部通过; 1 = 有检查项失败。
set -uo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SCRIPTS="$(dirname "$HERE")"
PROJ="$(dirname "$SCRIPTS")"
PY="$PROJ/backend/.venv/bin/python"
API="http://localhost:3018"
FULL=0
[ "${1:-}" = "--full" ] && FULL=1

pass=0; fail=0
ck() {  # ck <名称> <命令...>
  local name="$1"; shift
  if "$@" >/tmp/_dynic_ck.log 2>&1; then
    printf '  \033[32mPASS\033[0m  %s\n' "$name"; pass=$((pass+1))
  else
    printf '  \033[31mFAIL\033[0m  %s\n' "$name"; fail=$((fail+1))
    sed -n '1,5p' /tmp/_dynic_ck.log | sed 's/^/        /'
  fi
}

echo "== dynic 工程验收 =="
echo "[1] 服务与数据"
ck "后端健康 ($API/health)" bash -c "curl -sf -o /dev/null '$API/health'"
ck "策略可重载" bash -c "curl -sf -X POST '$API/api/strategies/reload' | grep -q '\"ok\":true'"
ck "生产 ext dyn_ic_score 分区存在" test -d "$PROJ/data/ext_data/dyn_ic_score/timeseries"

echo "[2] 代码与策略资产"
ck "dynic 可编译" bash -c "cd '$SCRIPTS' && '$PY' -m compileall -q dynic/"
ck "全部自定义策略语法正确" bash -c "'$PY' - <<'EOF'
import py_compile, sys
from pathlib import Path
bad = []
for p in Path('$PROJ/data/strategies/custom').glob('*.py'):
    try: py_compile.compile(str(p), doraise=True, cfile='/tmp/_c.pyc')
    except Exception as e: bad.append((p.name, str(e)[:80]))
print(bad[:3]); sys.exit(1 if bad else 0)
EOF"
ck "仓位策略注册无错误文件" bash -c "cd '$PROJ/backend' && '$PY' - <<'EOF' 2>/dev/null
import sys
from pathlib import Path
from app.config import settings
from app.backtest import position_policies as pp
v, e = pp.list_policies(Path(settings.data_dir))
ids = [x['id'] for x in v]
ok = 'up_rank_weight' in ids and 'up_vol_target_rank_weight' in ids and not e
print(ids, e); sys.exit(0 if ok else 1)
EOF"

echo "[3] 测试"
ck "dynic 单元测试" bash -c "cd '$SCRIPTS' && '$PY' -m pytest dynic/tests -q 2>&1 | tail -1 | grep -q passed"
ck "引擎仓位策略测试" bash -c "cd '$PROJ/backend' && '$PY' -m pytest tests/backtest/test_engine_position_policy.py -q 2>&1 | tail -1 | grep -q passed"
if [ "$FULL" = "1" ]; then
  ck "引擎完整回测测试 (560)" bash -c "cd '$PROJ/backend' && '$PY' -m pytest tests/backtest -q 2>&1 | tail -1 | grep -q passed"
fi

echo "[4] 流水线命令"
ck "pipeline list" bash -c "cd '$SCRIPTS' && '$PY' -m dynic.pipeline list >/dev/null"
ck "冠军配置审计" bash -c "cd '$SCRIPTS' && '$PY' -m dynic.pipeline audit --cfg w250_K30L250_o0 2>&1 | grep -q '全部通过'"
ck "summarize 汇总" bash -c "cd '$SCRIPTS' && '$PY' -m dynic.summarize >/dev/null"

echo
if [ "$fail" -eq 0 ]; then
  printf '\033[32m验收通过 ✓\033[0m  %d 项全部 PASS\n' "$pass"
  exit 0
else
  printf '\033[31m验收失败 ✗\033[0m  %d PASS / %d FAIL\n' "$pass" "$fail"
  exit 1
fi
