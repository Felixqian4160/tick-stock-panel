## 任务：批次 3 —— 机制轴（M1 分数加权 / M2 分级止损 / M3 分数正交化）

**背景**：批次 1+2 共 9 个候选全部失败；**5 个 gate 参数邻域点给出同一 OOS MDD −6.35%** →
MDD 硬平台，**参数微调已到极限**。本批**换机制**（不动 gate 阶梯参数）。

### 你的轴（按卡片标题）
- **M1 分数加权**：`score' = score × gate_t`（gate 取 0/0.3/0.5/1 的阶梯，暴露恒 1.0）
- **M2 分级止损**：组合回撤 > X 时暴露降到 0.5（X ∈ {8%,10%,12%}，**因果滞后 1 日**）
- **M3 分数正交化**：横截面内 `score' = score − mean(score)` 后取 top-K

### 预注册空间（不得越界；每次只动一个）
- score=`_score_icw_w20.npy`、hold=20、m_pos=50、mode=invvol、universe=150、成本 0.0014、K=25、L=120、lag=21、5 offset
- **禁止**：改 gate 阶梯、改 K/L、改成本、改 universe

### 评估流程（每候选必过）
1. 三窗口 IC 门槛（train 2020-2024 / oos 2025-2026 / holdout 2026）——**注意 R160 已修 `fwd_return` bug，用 1.0+block**
2. harness：`scripts/r29_candidates.py` → `run_candidate`
3. 多重比较校正：BH-FDR q=0.10（n = 累计候选数）
4. holdout 锁定：不用 2026 调参
5. 报 OOS 日复利 `(1+cagr)^(1/242)-1`

### 通过判据
- **A 套**：OOS Calmar > 1.33 且 OOS MDD 不劣于 −6.02%
- **B 套**：OOS 日复利 ≥ 1%

### 写入路径
- 通过 → `out/best_pool.json`
- 未通过 → `FAILED_PATHS.md` §6（一行）

### 命令模板
```bash
cd /media/felix/f/quant/tsp/tick-stock-panel/hermes_bridge
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 ../backend/.venv/bin/python - <<'EOF'
import sys, numpy as np; sys.path.insert(0,'scripts')
import r29_candidates as R
d=R.load(); vol=R.vol_matrix(d['ret'],60)
exp=np.minimum(R.causal_ladder(d['breadth'],0.65,0.20), R.causal_ladder(d['mom60'],0.00,-0.10))
# M1: 用 gate 当分数乘子
gate = (exp > 0.5).astype(float)
sc = d['score'] * gate[:, None]
r=R.run_candidate({'name':'b3_M1','desc':'','score':sc,'exposure':np.ones_like(exp)}, d, vol)
print(r['oos'])
EOF
```

### 验收（judge 按此判）
- 必须给 IS/OOS CAGR、MDD、Calmar、日复利
- 必须写入 best_pool.json 或 FAILED_PATHS.md（有 commit）
- 不得伪造数字
