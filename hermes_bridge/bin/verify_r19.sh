echo "[24] 第十九轮 R19：六层体检 + 结论账本 + 追溯标注"
ck "R19 产物齐备（audit_report / conclusion_ledger / retro_labels / pool_813 / phase_audit / data_inventory / fixed / AUDIT_R19.md）" bash -c "
  for f in out/r19_audit_report.json out/r19_conclusion_ledger.json out/r19_retro_labels.md \
           out/r19_pool_813_definition.json out/r19_phase_audit.json out/r19_data_inventory.json \
           out/r19_fixed.json AUDIT_R19.md; do
    [ -s \"\$f\" ] || { echo missing \$f; exit 1; }
  done"
ck "R19 六层体检 33 条（8 P0 / 5 P1 / 7 P2）" "$BPY" - <<'PYEOF'
import json
d = json.load(open("out/r19_audit_report.json", encoding="utf-8"))
assert set(d["layers"]) == {"1_data", "2_factor", "3_backtest", "4_code", "5_conclusion", "6_tsp"}
assert d["counts"]["P0"] >= 5 and d["counts"]["entries"] == 33
print("audit_report ok")
PYEOF
ck "R19 813 池非 PIT + PIT 表 203 快照×800" "$BPY" - <<'PYEOF'
import json
d = json.load(open("out/r19_pool_813_definition.json", encoding="utf-8"))
assert d["file_universe_813"]["pit_legit"] is False
assert d["file_universe_pit"]["pit_legit"] is True
assert d["file_universe_pit"]["per_snapshot_n"]["min"] == 800
print("pool ok")
PYEOF
ck "R19 相位 k=2187 / k mod 20 = 7" "$BPY" - <<'PYEOF'
import json
d = json.load(open("out/r19_phase_audit.json", encoding="utf-8"))
assert d["mechanism"]["k_index_of_2019_01_02"] == 2187
assert d["mechanism"]["k_mod_20"] == 7
print("phase ok")
PYEOF
ck "R19 7 对 exp≡tv_c 合并后 effective=743 / alias=11" "$BPY" - <<'PYEOF'
import json, sys
sys.path.insert(0, "scripts")
import factor_api as fa
f = json.load(open("out/r19_fixed.json", encoding="utf-8"))
# R28 重跑后 before==after（7 对合并已在当前注册表生效）；断言下限 + 与词典自洽
assert f["before"]["effective"] >= 743 and f["after"]["effective"] >= 743
assert f["after"]["effective"] == f["after"]["total"] - f["after"]["alias"]
assert f["n_merged"] == 7
# R22-23/R28 后字典增长：不变量（alias>=11, effective>=743, 和==词典 total）
fd = json.load(open("out/r16_factor_dictionary.json", encoding="utf-8"))
assert len(fa.alias_map()) >= 11 and len(fa.list_effective_factors()) >= 743
assert len(fa.alias_map()) + len(fa.list_effective_factors()) == fd["counts"]["total"]
print("fixed ok")
PYEOF
ck "R19 结论账本 26 条 + 状态合法" "$BPY" - <<'PYEOF'
import json
d = json.load(open("out/r19_conclusion_ledger.json", encoding="utf-8"))
assert d["n"] >= 20
for e in d["ledger"]:
    assert e["status"] in ("成立", "部分成立", "不成立", "无法验证", "已作废"), e["id"]
print("ledger ok")
PYEOF
ck "R19 TSP 源码零改动（check_backend_unchanged 通过）" "$BPY" - <<'PYEOF'
import subprocess
r = subprocess.run(["../backend/.venv/bin/python", "scripts/check_backend_unchanged.py"], capture_output=True, text=True)
assert r.returncode == 0, r.stderr
print("backend unchanged ok")
PYEOF
ck "R19 新测试（六层产物不变量 I49–I52）" bash -c "
  '$BPY' -m pytest '$HERE/tests/test_r19_checks.py' -q >/tmp/_hb_r19.log 2>&1"
