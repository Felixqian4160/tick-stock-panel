echo "[23] 第十八轮 R18：五项遗留闭合 + 两项裁定"
ck "R18 产物齐备（d_rootcause / is_oos_change / tv_numbers / principles_fix / is_opt_recheck / principles）" bash -c "
  for f in out/r18_d_rootcause.json out/r18_is_oos_change.json out/r18_tv_numbers.json \
           out/r18_principles_fix.json out/r18_is_opt_recheck.json out/r18_principles.json; do
    [ -s \"\$f\" ] || { echo missing \$f; exit 1; }
  done"
ck "R18-1 D 根因判定（策略主 + 市场次 + 数据排除）" "$BPY" - <<'PYEOF'
import json
d = json.load(open("out/r18_d_rootcause.json", encoding="utf-8"))
v = d["verdict"]
assert v["primary"].startswith("策略") and "市场" in v["secondary"] and "数据" in v["excluded"]
assert len(d["yearly"]) >= 9
print("rootcause ok")
PYEOF
ck "R18-2 IS/OOS 变差分解闭合（steps 之和 == E−A）" "$BPY" - <<'PYEOF'
import json
d = json.load(open("out/r18_is_oos_change.json", encoding="utf-8"))
v = d["variants"]; a = v["A_old_score"]; e = v["E_new_gate"]
for f in ("is_cagr", "oos_cagr", "is_mdd", "oos_mdd"):
    s = sum(st["d_" + f] for st in d["steps"])
    assert abs(s - (e[f] - a[f])) < 1e-12, f
assert d["evidenced"]["phase_shift_mod20"] == 7
print("isoos ok")
PYEOF
ck "R18-3 TV 数字关系守恒（210=27+183; 183=27+17+139; 139=129+10; 141=129+12; 7 对重复）" "$BPY" - <<'PYEOF'
import json
d = json.load(open("out/r18_tv_numbers.json", encoding="utf-8"))
c = d["counts"]
assert c["total_pine_files"] == c["referenced_by_R15_community_assets"] + c["unreferenced"]
assert c["unreferenced"] == c["non_portable"] + c["duplicate_of_r15"] + c["portable_new"]
assert c["portable_new"] == c["ported_from_portable_new"] + c["remaining_portable_not_ported"]
assert c["ported"] == c["ported_from_portable_new"] + c["extras_not_in_portable_new"]
assert (c["portable_new"], c["ported"], c["remaining_portable_not_ported"]) == (139, 141, 10)
assert d["duplicate_exp_vs_tv_c"]["n"] == 7
print("tv ok")
PYEOF
ck "R18-4 ⑤ 裁定：不计入 12.85~15.51×（维持部分成立）" "$BPY" - <<'PYEOF'
import json
d = json.load(open("out/r18_principles_fix.json", encoding="utf-8"))
assert "不计入" in d["decision"] and "部分成立" in d["decision"]
print("principle5 ok")
PYEOF
ck "R18-5 IS 最优点复验产物齐备（baseline / 1350 IS best / 225 IS best）" "$BPY" - <<'PYEOF'
import json
d = json.load(open("out/r18_is_opt_recheck.json", encoding="utf-8"))
for k in ("baseline_new_is", "best_by_is_1350", "best_by_is_225_l1_030_vt_None"):
    assert k in d and d[k]["is"]["calmar"] is not None
print("isopt ok")
PYEOF
ck "R18 两项裁定写入 ASSUMPTIONS（RULING-R18-1 追认 / RULING-R18-2 放弃 Task 10a）" bash -c "
  grep -q 'RULING-R18-1' '$HERE/ASSUMPTIONS.md' && grep -q 'RULING-R18-2' '$HERE/ASSUMPTIONS.md'"
ck "R18 新测试（五项遗留不变量 I46–I48）" bash -c "
  '$BPY' -m pytest '$HERE/tests/test_r18_checks.py' -q >/tmp/_hb_r18.log 2>&1"
