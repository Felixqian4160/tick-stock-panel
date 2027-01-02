## 任务：批次 2 —— 围绕 b1_gate_relax 的邻域搜索

**背景**：批次 1 最好候选 `b1_gate_relax` = breadth 阶梯 (0.65, 0.20) → **(0.55, 0.10)**，
OOS CAGR 15.30% / MDD −6.35% / **Calmar 2.422**（基线 1.33）→ 只差 **MDD 0.33pp** 未过 A 套硬约束。

**本轮目标**：在它的邻域内做**单变量**微调，找到 **MDD ≤ −6.02% 且 Calmar > 1.33** 的点。

### 预注册空间（不得越界；每次只动一个）
- breadth 阶梯 (hi, mid) ∈ {(0.55,0.10), (0.55,0.15), (0.50,0.10), (0.55,0.05)}
- mom60 阶梯 (hi, mid) ∈ {(0.00,−0.10), (−0.05,−0.10), (0.00,−0.05)}（**不要和上一行同时动**）
- 其余完全同 C00：score=`_score_icw_w20.npy`、hold=20、m_pos=50、mode=invvol、universe=150、
  成本 0.0014、K=25、L=120、lag=21、5 offset

### 评估流程（每候选必过）
1. 三窗口 IC 门槛（train 2020-2024 / oos 2025-2026 / holdout 2026）
2. harness：`scripts/r29_candidates.py` → `run_candidate`（5 offset、IS/OOS）
3. 多重比较校正：BH-FDR q=0.10（n = 累计候选数）
4. holdout 锁定：不得用 2026 调参
5. 报 OOS 日复利 `(1+cagr)^(1/242)-1` 与 1% 差距

### 通过判据（两套并列）
- **A 套**：OOS Calmar > 1.33 **且** OOS MDD 不劣于 −6.02%
- **B 套**：OOS 日复利 ≥ 1%

### 写入路径（二选一）
- 通过 → 追加 `out/best_pool.json`（含 name/oos_cagr/oos_mdd/oos_calmar/daily_compound）
- 未通过 → 追加 `FAILED_PATHS.md` §6（一行：轴/参数/IS/OOS/日复利/失败原因）

### 命令模板
```bash
cd /media/felix/f/quant/tsp/tick-stock-panel/hermes_bridge
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 ../backend/.venv/bin/python - <<'EOF'
import sys; sys.path.insert(0,'scripts')
import numpy as np, r29_candidates as R
d=R.load(); vol=R.vol_matrix(d['ret'],60)
exp=np.minimum(R.causal_ladder(d['breadth'],0.55,0.10), R.causal_ladder(d['mom60'],0.00,-0.10))
r=R.run_candidate({'name':'b2_<轴>','desc':'','score':d['score'],'exposure':exp}, d, vol)
print(r['os'] if 0 else r['oos'])
EOF
```

### 验收（judge 按此判）
- 必须给 IS/OOS CAGR、MDD、Calmar、日复利
- 必须写入 best_pool.json 或 FAILED_PATHS.md（有 commit）
- 不得伪造数字（须是脚本真实输出）
