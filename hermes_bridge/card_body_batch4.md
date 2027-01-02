## 任务：批次 4 —— N1 风险因子残差化 / N2 换 mode / N3 K-L 交互

**背景**：批次 1–3 共 13 候选全败。**M3 已被证是退化 no-op**（横截面整行减均值不改排序）；
**M2 止损净负**（OOS 触发 0 天或拖累收益）；**M1 分数加权破 MDD**（−13.72%）。
批次 4 换三条**尚未试过**的轴。

### 你的轴（按卡片标题）
- **N1 风险因子残差化**：横截面 `score ~ log_float_mv + vol60` 的 **OLS 残差**后取 top-K
  （**必须真做回归**，不能只减均值——那是 no-op）
- **N2 换 mode**：`mode = riskscore`（权重=分数/波动）或 `mode = equal`
- **N3 K/L 交互**：C00 下 K∈{10,50} × L∈{60,250} 的 4 个组合之一

### 预注册空间（不得越界）
- score=`_score_icw_w20.npy`、hold=20、m_pos=50、universe=150、成本 0.0014、5 offset、双闸门
- **禁止**：改 gate 阶梯、改成本、改 universe、改 hold

### 评估流程（每候选必过）
1. **退化性校验（先做）**：与 C00 日收益 `max|Δ|` 若 ==0 → no-op → 直接 FAILED（说明原因）
2. 三窗口 IC 门槛（train 2020-2024 / oos 2025-2026 / holdout 2026）—— 用 `1.0+block`（R160 已修 bug）
3. harness：`scripts/r29_candidates.py` → `run_candidate`
4. 多重比较校正：BH-FDR q=0.10（n = 累计候选数）
5. holdout 锁定；报 OOS 日复利 `(1+cagr)^(1/242)-1`

### 通过判据
- **A 套**：OOS Calmar > 1.33 且 OOS MDD 不劣于 −6.02%
- **B 套**：OOS 日复利 ≥ 1%

### 写入路径
- 通过 → `out/best_pool.json`；未通过 → `FAILED_PATHS.md` §6

### 命令模板（N1 残差化示例）
```bash
cd /media/felix/f/quant/tsp/tick-stock-panel/hermes_bridge
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 ../backend/.venv/bin/python - <<'EOF'
import sys, numpy as np; sys.path.insert(0,'scripts')
import polars as pl, r29_candidates as R
d=R.load(); vol=R.vol_matrix(d['ret'],60)
exp=np.minimum(R.causal_ladder(d['breadth'],0.65,0.20), R.causal_ladder(d['mom60'],0.00,-0.10))
# 读 log_float_mv（factor_values 逐年）→ 与 score 截面回归取残差
# ...（按此实现）
EOF
```

### 验收（judge 按此判）
- 必须给 IS/OOS CAGR、MDD、Calmar、日复利 + 退化校验结果
- 必须写入 best_pool.json 或 FAILED_PATHS.md（有 commit）
- 不得伪造数字
