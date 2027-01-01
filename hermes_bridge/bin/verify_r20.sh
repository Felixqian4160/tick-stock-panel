echo "[25] 第二十轮 R20：PIT 口径重做定稿 + NaN bug 修 + 追溯标注落文"
ck "R20 产物齐备（pool_relation / nanfix / grid_rerun / pit_final / d_attribution / retro_landed / tsp_pit_trunc / AUDIT_R20.md）" bash -c "
  for f in out/r20_pool_relation.json out/r20_nanfix.json out/r20_grid_rerun.json \
           out/r20_pit_final.json out/r20_d_attribution.json out/r20_retro_landed.json \
           out/r20_tsp_pit_trunc.json AUDIT_R20.md; do
    [ -s \"\$f\" ] || { echo missing \$f; exit 1; }
  done"
ck "R20 9 个 PIT score 矩阵齐备（1927×1337）" "$BPY" - <<'PYEOF'
import numpy as np
from pathlib import Path
for k in (15, 25, 35):
    for ll in (60, 120, 250):
        p = Path(f"out/_score_r20_pit_k{k}l{ll}.npy")
        a = np.load(p, mmap_mode="r")
        assert a.shape == (1927, 1337), (p, a.shape)
print("scores ok")
PYEOF
ck "R20 O-1 PIT 关系（813 非 PIT / fv=PIT asof / 旧 panel ⊂813 但 ≠ fv∩813）" "$BPY" - <<'PYEOF'
import json
d = json.load(open("out/r20_pool_relation.json", encoding="utf-8"))
assert d["set_relation"]["n_813"] == 813
assert d["set_relation"]["813_not_in_pit_union"] == 0
eq = sum(1 for v in d["per_year"].values() if v["fv_equals_pit_year"])
assert eq >= 6, eq
assert all(v["equals_fv_intersect_813"] is False for v in d["old_panel_relation"].values())
print("pool relation ok")
PYEOF
ck "R20 O-6 NaN 盲统计已修（源码 + 3/27/218）" "$BPY" - <<'PYEOF'
import json
src = open("scripts/r17_d_panel.py", encoding="utf-8").read()
assert "(a == a).any() and (a == a).any()" not in src
assert "(a == a) & (b == b)" in src
d = json.load(open("out/r20_nanfix.json", encoding="utf-8"))
assert (d["n_equal_1e-6"], d["n_differ"], d["n_nocompare"]) == (3, 27, 218)
print("nanfix ok")
PYEOF
ck "R20 O-3 PIT 1350 网格（1350 行 / 基线 632 / 新 IS 最优）" "$BPY" - <<'PYEOF'
import json
d = json.load(open("out/r20_grid_rerun.json", encoding="utf-8"))
assert d["n_rows"] == 1350
assert d["baseline_is_rank_of_1350"] == 632
b = d["best_by_is_1350"]["config"]
assert b["K"] == "K25" and b["L"] == "L250" and b["M"] == 60 and b["hold"] == 30
assert b["l1"] == 0.15 and b["vt"] == 0.2
assert abs(d["baseline_pit"]["is"]["calmar"] - 0.049327905081433414) < 1e-9
print("grid ok")
PYEOF
ck "R20 O-1+O-5 PIT 定稿数字 + 旧达标不成立" "$BPY" - <<'PYEOF'
import json
d = json.load(open("out/r20_pit_final.json", encoding="utf-8"))
p = d["simulator"]["pit"]
assert abs(p["oos_cagr"] - 0.12272045484687095) < 1e-9
assert abs(p["oos_calmar"] - 1.8388054971433925) < 1e-9
assert d["tier_A_pass"]["old_static813_simulator"] is True
assert d["tier_A_pass"]["pit_simulator"] is False
assert d["tier_A_pass"]["pit_tsp"] is False
t = d["tsp_trunc"]["pit"]
assert t["annual_return"] == 0.1743 and t["max_drawdown"] == -0.1017
print("pit final ok")
PYEOF
ck "R20 O-2 D 段归因分解可加和闭合" "$BPY" - <<'PYEOF'
import json
d = json.load(open("out/r20_d_attribution.json", encoding="utf-8"))
dec = d["decomposition_2019_2026"]
tot = (dec["A_old_static813"]["oos_cagr"] + dec["data_generation_effect_oos_cagr"]
       + dec["universe_effect_oos_cagr"])
assert abs(tot - dec["C_pit"]["oos_cagr"]) < 1e-12
assert d["C_d_universe"]["dseg"]["cagr"] > 0
assert d["A_percell"]["categories"]["equal"] == 4
print("d attribution ok")
PYEOF
ck "R20 O-7 追溯标注 12 条全落文 + RESULT.md R20 头段" "$BPY" - <<'PYEOF'
import json
d = json.load(open("out/r20_retro_landed.json", encoding="utf-8"))
assert d["all_landed"] is True and len(d["landed"]) == 12
assert all(e["status"].startswith("已落文") for e in d["landed"])
r = open("RESULT.md", encoding="utf-8").read()
assert "第二十轮（R20）" in r
assert "out/r20_pit_final.json" in r
assert "旧达标" in r and "不成立" in r
print("retro ok")
PYEOF
ck "R20 TSP 写入白名单内（新 ext 表 hb_r20_pit_score + 策略经 API 落盘）" bash -c "
  [ -s '$HERE/../data/ext_data/hb_r20_pit_score/config.json' ] || \
  [ -d '$HERE/../.backups/ext_cleanup_r27/phaseB/data/ext_data/hb_r20_pit_score' ] && \
  [ -s '$HERE/../data/strategies/custom/custom_hb_r20_pit_trunc.py' ]"
ck "R20 TSP 源码零改动（check_backend_unchanged 通过）" "$BPY" - <<'PYEOF'
import subprocess
r = subprocess.run(["../backend/.venv/bin/python", "scripts/check_backend_unchanged.py"], capture_output=True, text=True)
assert r.returncode == 0, r.stderr
print("backend unchanged ok")
PYEOF
ck "R20 新测试（I53–I56 + 分解闭合）" bash -c "
  '$BPY' -m pytest '$HERE/tests/test_r20_checks.py' -q >/tmp/_hb_r20.log 2>&1"
