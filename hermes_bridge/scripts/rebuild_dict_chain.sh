#!/usr/bin/env bash
# 字典链路一键重跑（顺序有依赖，错一步就丢字段）。
#
# 为什么顺序不能乱（2026-12-25 两次踩坑）：
#   1. r16_factor_audit 产出 redundancy_pairs，r16_dictionary 读它写 redundancy。
#      审计必须在字典之前。
#   2. r16_factor_legacy 往 out/r16_factor_dictionary.json 里追加 legacy_2010_2018，
#      r16_dictionary 会整个重写该文件 → 字典必须在 legacy 之前，否则 legacy 被抹。
#   3. r17_corr_merge 追加 alias 映射；r19_merge_tv_dups 追加 tv_exp_≡tv_c_ 7 对。
#   4. r16_data_audit → r16_field_dictionary（字段字典要读审计产物 + 因子字典）。
#
# 用法: bash hermes_bridge/scripts/rebuild_dict_chain.sh
# 退出码: 0 全绿；非 0 = 某步失败（脚本会打印是哪一步）
set -uo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
PY="${REPO}/backend/.venv/bin/python"
export TICK_HEAVY_MIN_AVAILABLE_BYTES=0
cd "$REPO" || exit 1

STEPS=(
  r16_factor_audit
  r16_dictionary
  r16_factor_legacy
  r17_corr_merge
  r19_merge_tv_dups
  r16_data_audit
  r16_field_dictionary
)

for step in "${STEPS[@]}"; do
  echo "=== ${step} ==="
  if ! timeout 290 "$PY" "hermes_bridge/scripts/${step}.py" 2>&1 | tail -2; then
    echo "FAILED: ${step}" >&2
    exit 1
  fi
done

echo "=== 不变量自检 ==="
"$PY" - <<'PY'
import json, sys
from pathlib import Path

reg = Path("hermes_bridge/registry/factor_definitions.json")
out = Path("hermes_bridge/out/r16_factor_dictionary.json")
fd = Path("hermes_bridge/registry/field_definitions.json")

d = json.loads(reg.read_text(encoding="utf-8"))
f = json.loads(out.read_text(encoding="utf-8"))
t = json.loads(fd.read_text(encoding="utf-8"))

checks = {
    "registry 有 redundancy": sum(1 for e in d["factors"] if e.get("redundancy")) > 0,
    "out 有 legacy_2010_2018": "legacy_2010_2018" in f,
    "out 有 redundancy": sum(1 for e in f["entries"] if e.get("redundancy")) > 0,
    "字段字典有时区": t.get("timezone") == "Asia/Shanghai",
    "每表有去重键": all(v.get("dedup_key") for v in t["tables"].values()),
    "因子条目有 in_panel": all("in_panel" in e for e in d["factors"]),
}
for k, v in checks.items():
    print(("OK   " if v else "FAIL ") + k)
sys.exit(0 if all(checks.values()) else 1)
PY
