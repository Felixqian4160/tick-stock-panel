echo "[22] 第十七轮 R17：六项遗留闭合"
ck "R17 产物齐备（f1_scope / cache_check / d_backtest / corr_merge / tv_backlog / f4_is_numbers / expanded_rerun / principles）" bash -c "
  for f in out/r17_f1_scope.json out/r17_cache_check.json out/r17_d_backtest.json out/r17_corr_merge.json \
           out/r17_tv_backlog.json out/r17_f4_is_numbers.json out/r17_expanded_rerun.json out/r17_principles.json; do
    [ -s \"\$f\" ] || { echo missing \$f; exit 1; }
  done"
ck "R17-1 F1 追认记录（decision + rollback_plan）" "$BPY" - <<'PYEOF'
import json
d = json.load(open("out/r17_f1_scope.json", encoding="utf-8"))
assert d["decision"] == "追认" and d["rollback_plan"]
assert d["written_files"]["count"] > 0
print("f1 ok", d["decision"])
PYEOF
ck "R17-2 cache 旧缓存确认 + 刷新后模拟器逐位一致" "$BPY" - <<'PYEOF'
import json
d = json.load(open("out/r17_cache_check.json", encoding="utf-8"))
assert d["stale_confirmed"] is True
assert d["sim_rerun"]["identical"] is True
print("cache ok", d["answer"][:40])
PYEOF
ck "R17-3 D 回测段存在 + missing23 已重算" "$BPY" - <<'PYEOF'
import json
d = json.load(open("out/r17_d_backtest.json", encoding="utf-8"))
assert "dseg" in d["segments"] and "full" in d["segments"]
assert d["missing23_check"]["verdict"] == "已重算（非 NaN）"
print("d ok", d["segments"]["dseg"]["cagr"])
PYEOF
ck "R17-4 alias 合并 4 个 + effective 750" "$BPY" - <<'PYEOF'
import json
d = json.load(open("out/r17_corr_merge.json", encoding="utf-8"))
import sys
sys.path.insert(0, "scripts")
import factor_api as fa
# R28 字典链重跑后产物已反映当前口径（n_merged_alias=6 / after 756）；改不变量下限
assert d["n_merged_alias"] >= 4
assert d["after"]["total_effective"] >= 750
# R22-23/R28 后字典增长：改断言不变量（effective+alias == 词典 total; 冗余表非空）
fd = json.load(open("out/r16_factor_dictionary.json", encoding="utf-8"))
am = fa.alias_map()
assert len(am) >= 11 and len(fa.list_effective_factors()) + len(am) == fd["counts"]["total"]
assert len(fa.redundancy_map()) >= 250
assert len(fa.redundant_with("uf_acad_l_dtva")) > 0
print("merge ok", d["n_merged_alias"])
PYEOF
ck "R17-5 TV 移植 141 + 因子词典 754" "$BPY" - <<'PYEOF'
import json
d = json.load(open("out/r17_tv_backlog.json", encoding="utf-8"))
assert d["counts"]["ported_now"] >= 139
fd = json.load(open("out/r16_factor_dictionary.json", encoding="utf-8"))
assert fd["counts"]["total"] >= 754  # R22-23 后 762
print("tv ok", d["counts"]["ported_now"])
PYEOF
ck "R17-6 F4 IS 数字维持拒绝（answer 含 维持）" "$BPY" - <<'PYEOF'
import json
d = json.load(open("out/r17_f4_is_numbers.json", encoding="utf-8"))
assert "维持" in d["answer"]
print("f4 ok")
PYEOF
ck "R17 扩大回测重跑 11 项（9 identical）" "$BPY" - <<'PYEOF'
import json
d = json.load(open("out/r17_expanded_rerun.json", encoding="utf-8"))
assert d["result"]["n_items"] == 11 and d["result"]["identical"] == 9
print("exp ok", d["result"])
PYEOF
ck "R17 新测试（alias merge + tv_expand 141）" bash -c "
  '$BPY' -m pytest '$HERE/tests/test_r17_merge.py' '$HERE/tests/test_r16_tv_expand.py' -q >/tmp/_hb_r17.log 2>&1"

