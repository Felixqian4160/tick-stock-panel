## 任务：生成并评估策略候选（批次 1）

**你（worker）的职责**：在预注册空间内生成 1 个候选策略 → 评估 → 写结果到指定路径。

### 预注册空间（不得越界）
- 打分：C00 基线 `_score_icw_w20.npy`（248 uf_ 因子，ICW K25 L120 lag21）
- 可调（单变量，一次只动一个）：hold ∈ {5,10,20}、m_pos ∈ {30,50,100}、
  exposure 阶梯参数（breadth hi/mid、mom60 hi/mid）、mode ∈ {invvol, equal}
- **禁止**：改 score、改 universe=150、改成本 0.0014、改 K/L

### 评估流程（每候选必过）
1. **三窗口 IC 门槛**：train 2020-2024 / oos 2025-2026 / holdout 2026，三段同号为正 + holdout |IC| ≥ 0.02
2. **harness 回测**：`scripts/r29_candidates.py` 的 `run_candidate`（5 offset、IS/OOS）
3. **多重比较校正**：BH-FDR q=0.10（n=累计生成数）
4. **holdout 锁定**：不得用 2026 数据调参
5. **日复利**：报 OOS 日均复利（`(1+cagr)^(1/242)-1`）与 12.03x 差距

### 通过判据（两套并列）
- **A 套（原 10×）**：OOS Calmar > 1.33 且 OOS MDD 不劣于 −6.02%
- **B 套（每天 1%）**：OOS 日复利 ≥ 1%

### 写入路径（二选一）
- **通过** → 追加到 `hermes_bridge/out/best_pool.json`（含 name/oos_cagr/oos_mdd/oos_calmar/日复利）
- **未通过** → 追加到 `hermes_bridge/FAILED_PATHS.md`（一行：轴/参数/结果/原因）

### 命令
```bash
cd /media/felix/f/quant/tsp/tick-stock-panel/hermes_bridge
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 ../backend/.venv/bin/python - <<'EOF'
import sys; sys.path.insert(0,'scripts')
import r29_candidates as R
d=R.load(); vol=R.vol_matrix(d['ret'],60)
exp=np.minimum(R.causal_ladder(d['breadth'],0.65,0.20), R.causal_ladder(d['mom60'],0.00,-0.10))
r=R.run_candidate({'name':'b1_<你的轴>','desc':'','score':d['score'],'exposure':exp,'hold':10}, d, vol)
print(r['oos'])
EOF
```

### 验收（judge 会按此判）
- 必须给出：IS/OOS CAGR、MDD、Calmar、日复利
- 必须写入 best_pool.json 或 FAILED_PATHS.md（二者其一，有 commit）
- 不得伪造数字（须是脚本真实输出）
