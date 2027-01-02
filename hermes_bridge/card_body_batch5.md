## 任务：批次 5 —— 通过候选的邻域扩展（equal / K10L250）

**背景**：批次 4 首次出现两个**字面通过 A 套**的候选：
- `b4_N2_mode_equal` → OOS 9.33% / −5.75% / **Calmar 1.629**（4/5 相位，o4 破线）
- `b4_N3_k10_l250` → OOS 9.05% / −5.68% / **Calmar 1.593**（5/5 相位）
- 两者 IC 门槛 fail、BH 不显著 → 弱改进。本批看能否**叠加/放大**。

### 你的轴（按卡片标题）
| 卡 | 配置 |
|---|---|
| O1 | `mode=equal` + `score=_score_icw_w20_k10_L250.npy`（叠加） |
| O2 | K=10 下 L=500（新建 score） |
| O3 | L=250 下 K=5 或 K=15（新建 score） |
| O4 | `mode=equal` + 相位诊断（o4 为何破线） |

### 固定（不得改）
score 依据卡片、hold=20、m_pos=50、universe=150、成本 0.0014、5 offset、双闸门、gate 阶梯 (0.65,0.20)/(0.00,−0.10)

### 评估流程（每候选必过）
1. **退化性校验**：与 C00 日收益 `max|Δ|==0` → no-op → 直接 FAILED
2. 三窗口 IC 门槛（train 2020-2024 / oos 2025-2026 / holdout 2026），用 `1.0+block`
3. harness：`scripts/r29_candidates.py` → `run_candidate`
4. BH-FDR q=0.10（n = 累计候选数）
5. 报 5 offset 逐相位 Calmar/MDD、OOS 日复利 `(1+cagr)^(1/242)-1`

### 通过判据
- **A 套**：OOS Calmar > 1.33 且 OOS MDD 不劣于 −6.02%
- **B 套**：OOS 日复利 ≥ 1%

### 写入路径
- 通过 → `out/best_pool.json`（含 all fields + 告警）
- 未通过 → `FAILED_PATHS.md` §6

### 命令模板
```bash
cd /media/felix/f/quant/tsp/tick-stock-panel/hermes_bridge
# O1: equal + k10L250
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 ../backend/.venv/bin/python - <<'EOF'
import sys, numpy as np; sys.path.insert(0,'scripts')
import r29_candidates as R
d=R.load(); vol=R.vol_matrix(d['ret'],60)
exp=np.minimum(R.causal_ladder(d['breadth'],0.65,0.20), R.causal_ladder(d['mom60'],0.00,-0.10))
sc=np.load('out/_score_icw_w20_k10_L250.npy')
r=R.run_candidate({'name':'b5_O1_equal_k10L250','desc':'','score':sc,'exposure':exp,'mode':'equal'}, d, vol)
print(r['oos'])
EOF
```

### 验收（judge 按此判）
- 必须给 IS/OOS CAGR、MDD、Calmar、日复利、5 相位、IC、BH
- 必须写入 best_pool.json 或 FAILED_PATHS.md（有 commit）
- 不得伪造数字
