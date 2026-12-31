# FACTOR_DICTIONARY — 因子词典（R16，由 registry/factor_definitions.json codegen 生成）

- 总条目 **768** = uf **440** + tv **218** + base **110**
- 命名规范：`uf_*` 原名不动；TV 因子 `tv_*`；基础因子 `std_*`；别名见 aliases 字段
- 唯一真相源：`registry/factor_definitions.json`（改它 → 重跑 `scripts/r16_dictionary.py` 重新生成 本文件 / JSON / 测试）

## 字段

| 字段 | 说明 |
|---|---|
| id | 唯一 ID |
| name | 统一命名 |
| aliases | 别名列表 |
| family | 族（技术/量价/波动/动量/市值/市场状态） |
| definition | 一句话定义 |
| formula | 数学/伪代码 |
| implementation | 代码位置 文件::函数 |
| params | 参数空间 min/max/step/default |
| data_source | 输入字段 |
| units | 单位 |
| lookback | 最小回看 |
| causal | 是否因果 |
| tv_origin | TV 来源 id |
| redundancy | 与哪些因子 \|ρ\|>0.8 |
| audit_status | 未审计/静态审计/值级审计（三档由证据推导） |
| evidence | 该状态的证据（静态检查项 / 值级检查项） |
| oos | **deprecated**：分段 IC/多空/换手统计（窗口定义不清，holdout 仅 22 采样日）；保留但不再用于任何判定，权威口径为 `eval_v1` |
| version | 版本 |
| eval_v1 | tsp.factor_eval.v1 口径的逐窗口评估（train_2020_2024 / oos_2025_2026 / holdout_2026）：n_dates、cover_rate、ic_mean/std/ir/pos、rank_ic_*、ls_mean、ls_t(NW lag=20)、g1/g3/g5_ann、group_monotonic、turnover_proxy、top_corr_factor/value、status。由 `scripts/r31_eval_dataset.py` 计算、`scripts/r32_dict_eval_merge.py` 合并；与 oos 是两个口径，**互不覆盖** |
| schema | 条目 schema 版本（tsp.factor.v2） |
| schema_version | 文档契约版本（r16b.1，与因子版本分开） |
| factor_version | 因子自身版本（原 version 字段） |
| definition_quality | manual=人工描述 / auto_from_formula=模板生成 |
| frequency | 计算频率 |
| adjust_basis | 复权口径 |
| panel_column | 对应的 factor_values 列名 |
| panel_table | 所在面板表 |
| in_panel | 是否真有面板列（false=不可评估） |

## 重复 / 线性等价 → alias

| primary | alias | 说明 |
|---|---|---|
| tv_c_ao | tv_exp_ao | 实测 max_abs_diff=0.0（来源 oscillators/awesome_oscillator.pine） |
| tv_c_cmo | tv_exp_cmo | 实测 max_abs_diff=0.0（来源 oscillators/chande_momentum_oscillator.pine） |
| tv_c_coppock | tv_exp_coppock | 实测 max_abs_diff=0.0（来源 oscillators/coppock_curve.pine） |
| tv_c_dema | tv_exp_dema | 实测 max_abs_diff=0.0（来源 movings/double_exponential_moving_average.pine） |
| tv_c_demarker | tv_exp_demarker | 实测 max_abs_diff=0.0（来源 oscillators/demarker.pine） |
| tv_c_kairi | tv_exp_kri | 实测 max_abs_diff=0.0（来源 oscillators/kairi_relative_index.pine） |
| tv_c_lwma | tv_exp_lwma | 实测 max_abs_diff=0.0（来源 movings/linear_weighted_moving_average.pine） |
| tv_stoch | tv_wpr | 静态线性等价：wpr = stoch − 100 → ρ=1 |

## 各族条目数

| family | n |
|---|---|
| 技术 | 259 |
| 自定义 | 200 |
| TA-Lib | 81 |
| 动量 | 70 |
| 扩展因子 | 63 |
| 波动 | 33 |
| 量价 | 29 |
| 旧库 | 10 |
| GTJA191 | 8 |
| Alpha101 | 5 |
| 价值 | 4 |
| 财务 | 2 |
| 测试 | 1 |
| AF因子 | 1 |
| 市场状态 | 1 |
| 市值 | 1 |

## uf_* 因子（440）

| id | family | definition | units | lookback | causal |
|---|---|---|---|---|---|
| uf_acad_l_ami | 扩展因子 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | 无量纲 | 21 | True |
| uf_acad_l_dtva | 扩展因子 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | 无量纲 | 252 | True |
| uf_acad_l_dtvm | 扩展因子 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | 无量纲 | 21 | True |
| uf_acad_l_size | 扩展因子 | 学术 l_size: log(流通市值) [circ_cap 由 amount×100/turnover 推导, 已验证 | 无量纲 | 0 | True |
| uf_acad_l_size3 | 扩展因子 | 学术 l_size3: log(circ_cap)^3 | 无量纲 | 0 | True |
| uf_acad_l_turna | 扩展因子 | 学术 l_turna: log(年化换手) [amount/circ_cap rolling 252] | 无量纲 | 252 | True |
| uf_acad_l_turnm | 扩展因子 | 学术 l_turnm: log(月化换手) [amount/circ_cap rolling 21] | 无量纲 | 21 | True |
| uf_acad_l_vdtv | 扩展因子 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | 无量纲 | 120 | True |
| uf_acad_p_52w | 扩展因子 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | 无量纲 | 252 | True |
| uf_acad_p_m1 | 扩展因子 | 从 factorlib 等价移植 | 无量纲 | 42 | True |
| uf_acad_p_m11 | 扩展因子 | 从 factorlib 等价移植 | 无量纲 | 252 | True |
| uf_acad_p_m24 | 扩展因子 | 从 factorlib 等价移植 | 无量纲 | 525 | True |
| uf_acad_p_m3 | 扩展因子 | 从 factorlib 等价移植 | 无量纲 | 84 | True |
| uf_acad_p_m6 | 扩展因子 | 从 factorlib 等价移植 | 无量纲 | 147 | True |
| uf_acad_p_mchg | 扩展因子 | 从 factorlib 等价移植 | 无量纲 | 273 | True |
| uf_acad_p_mdr | 扩展因子 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | 无量纲 | 21 | True |
| uf_acad_p_season | 扩展因子 | 学术因子 p_season: 12月=1 (季节效应), 依赖 date 列 | 无量纲 | 0 | True |
| uf_acad_r_tv | 扩展因子 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | 无量纲 | 60 | True |
| uf_acad_v_bm | 扩展因子 | 学术 v_bm: 账面市值比 = 每股净资产/股价 = 1/PB。因 bps 在因子计算前被 drop, 改用 pb_l | 无量纲 | 0 | True |
| uf_alph_alpha026_v2 | 扩展因子 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | 无量纲 | 5 | True |
| uf_csr_open | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(open) | 无量纲 | 0 | True |
| uf_csr_volume | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(volume) | 无量纲 | 0 | True |
| uf_csr_low | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(low) | 无量纲 | 0 | True |
| uf_alpha101_007 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：if_else(ts_mean(volume, 20) < volum | 无量纲 | 0 | True |
| uf_alpha101_009 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：if_else(0 < ts_min(ts_delta(close,  | 无量纲 | 0 | True |
| uf_alpha101_010 | Alpha101 | 由 factorlib/alpha/alpha010.py 等价改写，并与其 compute() 逐值/秩比对通过 | 无量纲 | 4 | True |
| uf_alpha101_012 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：sign(ts_delta(volume,1)) * (-1 * ts | 无量纲 | 0 | True |
| uf_csr_close | 测试 | 两段注册试验 | 无量纲 | 0 | True |
| uf_csr_high | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(high) | 无量纲 | 0 | True |
| uf_alpha101_018 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * rank(ts_std(abs(close - open), | 无量纲 | 0 | True |
| uf_alpha101_019 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：(-1 * sign(close - ts_delay(close,  | 无量纲 | 0 | True |
| uf_alpha101_020 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：(-1 * rank(open - ts_delay(high, 1) | 无量纲 | 0 | True |
| uf_alpha101_021 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：if_else(ts_sum(close,8)/8 + ts_std( | 无量纲 | 0 | True |
| uf_alpha101_028 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：scale(ts_corr(ts_mean(volume, 20),  | 无量纲 | 0 | True |
| uf_alpha101_030 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：(1 - rank(sign(ts_delta(close,1)) + | 无量纲 | 0 | True |
| uf_alpha101_032 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：scale((ts_sum(close, 7) / 7 - close | 无量纲 | 0 | True |
| uf_alpha101_034 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank((1 - rank(ts_std(change_pct, 2 | 无量纲 | 0 | True |
| uf_alpha101_036 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：2.21 * rank(ts_corr((close - open), | 无量纲 | 0 | True |
| uf_alpha101_037 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_corr(ts_delay(open - close, | 无量纲 | 0 | True |
| uf_alpha101_038 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * rank(ts_rank(close, 10)) * ran | 无量纲 | 0 | True |
| uf_alpha101_039 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * rank(ts_delta(close, 7) * (1 - | 无量纲 | 0 | True |
| uf_alpha101_045 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * (rank(ts_sum(ts_delay(close, 5 | 无量纲 | 0 | True |
| uf_alpha101_049 | 旧库 | 旧库公式 T2 Python 移植 [repair2: per-symbol grouping] | 无量纲 | 20 | True |
| uf_alpha101_051 | Alpha101 | 由 factorlib/alpha/alpha051.py 等价改写，并与其 compute() 逐值/秩比对通过 | 无量纲 | 20 | True |
| uf_alpha101_052 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：((-1 * ts_min(low, 5) + ts_delay(ts | 无量纲 | 0 | True |
| uf_alpha101_053 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * ts_delta(((close - low) - (hig | 无量纲 | 0 | True |
| uf_alpha101_054 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * ((low - close) * (power(open,4 | 无量纲 | 0 | True |
| uf_alpha101_060 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * ( 2 * scale(rank(((close - low | 无量纲 | 0 | True |
| uf_csr_adv15 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_mean(amount, 15)) | 无量纲 | 0 | True |
| uf_alpha101_084 | Alpha101 | 由 factorlib/alpha/alpha084.py 等价改写，与其 compute() 逐值一致 (med_re | 无量纲 | 21 | True |
| uf_csr_adv30 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_mean(amount, 30)) | 无量纲 | 0 | True |
| uf_alpha101_099 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：if_else(rank(ts_corr(ts_sum((high + | 无量纲 | 0 | True |
| uf_alpha_custom_kurt_filter | Alpha101 | 由 factorlib/alpha/alpha_custom_kurt_filter.py 等价改写，并与其 compu | 无量纲 | 20 | True |
| uf_alpha_custom_zscore_5d | Alpha101 | 由 factorlib/alpha/alpha_custom_zscore_5d.py 等价改写，并与其 compute | 无量纲 | 5 | True |
| uf_csr_adv40 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_mean(amount, 40)) | 无量纲 | 0 | True |
| uf_csr_adv60 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_mean(amount, 60)) | 无量纲 | 0 | True |
| uf_csr_mv15 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_mean(volume, 15)) | 无量纲 | 0 | True |
| uf_csr_mv40 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_mean(volume, 40)) | 无量纲 | 0 | True |
| uf_csr_mv50 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_mean(volume, 50)) | 无量纲 | 0 | True |
| uf_csr_mv60 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_mean(volume, 60)) | 无量纲 | 0 | True |
| uf_csr_mv80 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_mean(volume, 80)) | 无量纲 | 0 | True |
| uf_csr_returns | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(change_pct) | 无量纲 | 0 | True |
| uf_csr_stochk | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank((close - ts_min(low, 12)) / (t | 无量纲 | 0 | True |
| uf_gith_coskew60 | 扩展因子 | Git-coskew60 共偏度 = E[r_i·m²]/E[m²], m=全市场等权均价日收益(面板列 mkt_ret | 无量纲 | 60 | True |
| uf_gith_efficiency_ratio | 扩展因子 | 从 factorlib 等价移植 | 无量纲 | 20 | True |
| uf_gith_fractal_dimension | 扩展因子 | 从 factorlib 等价移植 | 无量纲 | 0 | True |
| uf_gith_hl_52w_disposition | 扩展因子 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | 无量纲 | 252 | True |
| uf_gith_idiovola_clmx | 扩展因子 | 从 factorlib 等价移植 | 无量纲 | 60 | True |
| uf_gith_kurt21_returns | 扩展因子 | 从 factorlib 等价移植 | 无量纲 | 21 | True |
| uf_gith_maxret_bcw | 扩展因子 | 从 factorlib 等价移植 | 无量纲 | 21 | True |
| uf_gith_mom12m_jt | 扩展因子 | 从 factorlib 等价移植 | 无量纲 | 252 | True |
| uf_gith_overnight_intraday_spread | 扩展因子 | 从 factorlib 等价移植 | 无量纲 | 1 | True |
| uf_gith_pvcorr_21 | 扩展因子 | 从 factorlib 等价移植 | 无量纲 | 1 | True |
| uf_gith_resmom_6m | 扩展因子 | GitHub resmom_6m: 个股6月残余动量 (动量-市场截面均值) [warmup ~127d] / 2026 | 无量纲 | 126 | True |
| uf_gith_skew21_lottery | 扩展因子 | 从 factorlib 等价移植 | 无量纲 | 21 | True |
| uf_gith_winner_ratio | 扩展因子 | 30日上涨占比 (sum_horizontal 30 项展开为单表达式) | 无量纲 | 30 | True |
| uf_gtja086 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：if_else((ts_delay(close, 20) - ts_d | 无量纲 | 0 | True |
| uf_gtja095 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_std(amount, 20)) | 无量纲 | 0 | True |
| uf_gtja_002 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：(-1 * ts_delta((((close - low) - (h | 无量纲 | 0 | True |
| uf_gtja_003 | 旧库 | 旧库公式 T2 Python 移植 | 无量纲 | 6 | True |
| uf_gtja_004 | GTJA191 | 由 factorlib/gtja 的官方实现等价改写，并与其逐值比对通过 | 无量纲 | 20 | True |
| uf_gtja_006 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：(rank(sign(ts_delta((open * 0.85 +  | 无量纲 | 0 | True |
| uf_gtja_008 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_delta(((high+low)/2)*0.2 +  | 无量纲 | 0 | True |
| uf_gtja_009 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sma(((high+low)/2 - (ts_delay(hi | 无量纲 | 0 | True |
| uf_gtja_010 | GTJA191 | 由 factorlib/gtja 的官方实现等价改写，并与其逐值比对通过 | 无量纲 | 20 | True |
| uf_gtja_011 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sum((2*close - low - high) / (hi | 无量纲 | 0 | True |
| uf_gtja_012 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(open - ts_sum((amount / (volum | 无量纲 | 0 | True |
| uf_gtja_014 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：close - ts_delay(close, 5) | 无量纲 | 0 | True |
| uf_gtja_019 | GTJA191 | 由 factorlib/gtja 的官方实现等价改写，并与其逐值比对通过 | 无量纲 | 6 | True |
| uf_gtja_020 | 自定义 | 补齐缺口 factor_dsl_v3_prev ok | 无量纲 | 0 | True |
| uf_gtja_021 | GTJA191 | 由 factorlib/gtja 的官方实现等价改写，并与其逐值比对通过 | 无量纲 | 6 | True |
| uf_gtja_022 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sma((close - ts_mean(close,6))/t | 无量纲 | 0 | True |
| uf_gtja_023 | 旧库 | 旧库公式 T2 Python 移植 | 无量纲 | 20 | True |
| uf_gtja_024 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sma(close - ts_delay(close, 5),  | 无量纲 | 0 | True |
| uf_gtja_025 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：(-1 * rank(ts_delta(close, 7) * (1  | 无量纲 | 0 | True |
| uf_gtja_026 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：(ts_mean(close, 7) - close) + ts_co | 无量纲 | 0 | True |
| uf_gtja_027 | GTJA191 | 由 factorlib/gtja 的官方实现等价改写，并与其逐值比对通过 | 无量纲 | 6 | True |
| uf_gtja_029 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：(close - ts_delay(close, 6)) / ts_d | 无量纲 | 0 | True |
| uf_gtja_031 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：(close - ts_mean(close, 12)) / ts_m | 无量纲 | 0 | True |
| uf_gtja_033 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：(((-1 * ts_min(low, 5)) + ts_delay( | 无量纲 | 0 | True |
| uf_gtja_034 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_mean(close, 12) / close | 无量纲 | 0 | True |
| uf_gtja_035 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：min( rank(decay_linear(ts_delta(ope | 无量纲 | 0 | True |
| uf_gtja_037 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * rank((ts_sum(open, 5) * ts_sum | 无量纲 | 0 | True |
| uf_gtja_038 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：if_else((ts_mean(high, 20) < high), | 无量纲 | 0 | True |
| uf_gtja_039 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：(rank(decay_linear(ts_delta(close,  | 无量纲 | 0 | True |
| uf_gtja_040 | 旧库 | 旧库公式 T2 Python 移植 | 无量纲 | 26 | True |
| uf_gtja_041 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(max(ts_delta((amount / (volume | 无量纲 | 0 | True |
| uf_gtja_043 | 旧库 | 旧库公式 T2 Python 移植 | 无量纲 | 6 | True |
| uf_gtja_044 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_rank(decay_linear(ts_corr(low, t | 无量纲 | 0 | True |
| uf_gtja_045 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_delta(close*0.6 + open*0.4, | 无量纲 | 0 | True |
| uf_gtja_046 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：(ts_mean(close,3) + ts_mean(close,6 | 无量纲 | 0 | True |
| uf_gtja_048 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * rank(sign(close - ts_delay(clo | 无量纲 | 0 | True |
| uf_gtja_049 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sum(if_else(high + low >= ts_del | 无量纲 | 0 | True |
| uf_gtja_052 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sum(max(0, high - ts_delay((high | 无量纲 | 0 | True |
| uf_gtja_053 | 旧库 | COUNT 类；修正为按股票分组滚动 | 无量纲 | 12 | True |
| uf_gtja_054 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * rank(ts_std(abs(close-open) +  | 无量纲 | 0 | True |
| uf_gtja_056 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * rank(ts_corr(ts_sum((high+low) | 无量纲 | 0 | True |
| uf_gtja_059 | 旧库 | 旧库公式 T2 Python 移植 | 无量纲 | 20 | True |
| uf_gtja_060 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sum(((close - low) - (high - clo | 无量纲 | 0 | True |
| uf_gtja_065 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_mean(close, 6) / close | 无量纲 | 0 | True |
| uf_gtja_066 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：(close - ts_mean(close, 6)) / ts_me | 无量纲 | 0 | True |
| uf_gtja_067 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sma(max(close-ts_delay(close,1), | 无量纲 | 0 | True |
| uf_gtja_068 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sma(((high+low)/2 - (ts_delay(hi | 无量纲 | 0 | True |
| uf_gtja_070 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_std(amount, 6) | 无量纲 | 0 | True |
| uf_gtja_071 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：(close - ts_mean(close, 24)) / ts_m | 无量纲 | 0 | True |
| uf_gtja_073 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * ts_rank(decay_linear(decay_lin | 无量纲 | 0 | True |
| uf_gtja_076 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_std(abs(close / ts_delay(close,  | 无量纲 | 0 | True |
| uf_gtja_077 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：min( rank(decay_linear(((high+low)/ | 无量纲 | 0 | True |
| uf_gtja_078 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：((high+low+close)/3 - ts_mean((high | 无量纲 | 0 | True |
| uf_gtja_079 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sma(max(close-ts_delay(close,1), | 无量纲 | 0 | True |
| uf_gtja_080 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：(volume - ts_delay(volume, 5)) / ts | 无量纲 | 0 | True |
| uf_gtja_084 | 旧库 | 旧库公式 T2 Python 移植 | 无量纲 | 20 | True |
| uf_gtja_085 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_rank(volume / ts_mean(volume, 20 | 无量纲 | 0 | True |
| uf_gtja_087 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：(rank(decay_linear(ts_delta((amount | 无量纲 | 0 | True |
| uf_gtja_091 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * rank(close - ts_max(close, 5)) | 无量纲 | 0 | True |
| uf_gtja_092 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：max( rank(decay_linear(ts_delta(clo | 无量纲 | 0 | True |
| uf_gtja_093 | 旧库 | 旧库公式 T2 Python 移植 | 无量纲 | 20 | True |
| uf_gtja_094 | 旧库 | 旧库公式 T2 Python 移植 | 无量纲 | 30 | True |
| uf_gtja_097 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_std(volume, 10) | 无量纲 | 0 | True |
| uf_gtja_100 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_std(volume, 20) | 无量纲 | 0 | True |
| uf_gtja_102 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sma(max(volume-ts_delay(volume,1 | 无量纲 | 0 | True |
| uf_gtja_103 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：(ts_max(high, 20) - close) / (ts_ma | 无量纲 | 0 | True |
| uf_gtja_106 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：close - ts_delay(close, 20) | 无量纲 | 0 | True |
| uf_gtja_110 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sum(if_else(high - ts_delay(clos | 无量纲 | 0 | True |
| uf_gtja_112 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：(ts_sum(if_else(close - ts_delay(cl | 无量纲 | 0 | True |
| uf_gtja_113 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * rank(ts_sum(ts_delay(close, 5) | 无量纲 | 0 | True |
| uf_rank_pd114 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_delay((high - low) / ts_mea | 无量纲 | 0 | True |
| uf_gtja_117 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_rank(volume, 32) * (1 - ts_rank( | 无量纲 | 0 | True |
| uf_gtja_118 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sum(high - open, 20) / ts_sum(op | 无量纲 | 0 | True |
| uf_gtja_122 | GTJA191 | 由 factorlib/gtja 的官方实现等价改写，并与其逐值比对通过 | 无量纲 | 1 | True |
| uf_gtja_123 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：(rank(ts_corr(ts_sum((high+low)/2,  | 无量纲 | 0 | True |
| uf_rank_maxc30 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_max(close, 30)) | 无量纲 | 0 | True |
| uf_gtja_127 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_mean(power(100 * (close - ts_max | 无量纲 | 0 | True |
| uf_gtja_128 | GTJA191 | 由 factorlib/gtja 的官方实现等价改写，并与其逐值比对通过 | 无量纲 | 14 | True |
| uf_gtja_129 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sum(if_else(close - ts_delay(clo | 无量纲 | 0 | True |
| uf_gtja_134 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：(close - ts_delay(close, 12)) / ts_ | 无量纲 | 0 | True |
| uf_gtja_136 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * rank(ts_delta(close / ts_delay | 无量纲 | 0 | True |
| uf_rank_d2_142 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(close - 2 * ts_delay(close, 1) | 无量纲 | 0 | True |
| uf_rank_tsrc10_142 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_rank(close, 10)) | 无量纲 | 0 | True |
| uf_rank_tsrvrel_142 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_rank(volume / ts_mean(volum | 无量纲 | 0 | True |
| uf_gtja_145 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：(ts_mean(volume, 9) - ts_mean(volum | 无量纲 | 0 | True |
| uf_gtja_148 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * if_else(rank(ts_corr(open, ts_ | 无量纲 | 0 | True |
| uf_gtja_150 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：(close + high + low) / 3 * log(volu | 无量纲 | 0 | True |
| uf_gtja_151 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sma(close - ts_delay(close, 20), | 无量纲 | 0 | True |
| uf_gtja_161 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_mean(max(max(high - low, abs(ts_ | 无量纲 | 0 | True |
| uf_gtja_165 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_max(ts_sum(close - ts_mean(close | 无量纲 | 0 | True |
| uf_gtja_167 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sum(if_else(close - ts_delay(clo | 无量纲 | 0 | True |
| uf_gtja_168 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * volume / ts_mean(volume, 20) | 无量纲 | 0 | True |
| uf_rank_r1_170 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(1 / close) | 无量纲 | 0 | True |
| uf_rank_r2_170 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(high - close) | 无量纲 | 0 | True |
| uf_gtja_175 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_mean(max(max(high - low, abs(ts_ | 无量纲 | 0 | True |
| uf_gtja_178 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：(close - ts_delay(close, 1)) / ts_d | 无量纲 | 0 | True |
| uf_gtja_180 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：if_else(ts_mean(volume,20) < volume | 无量纲 | 0 | True |
| uf_gtja_183 | GTJA191 | 由 factorlib/gtja 的官方实现等价改写，并与其逐值比对通过 | 无量纲 | 24 | True |
| uf_gtja_187 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sum(if_else(open <= ts_delay(ope | 无量纲 | 0 | True |
| uf_gtja_189 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_mean(abs(close - ts_mean(close,  | 无量纲 | 0 | True |
| uf_gtja_191 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_corr(ts_mean(volume,20), low, 5) | 无量纲 | 0 | True |
| uf_idio20 | AF因子 | 20日特质波动率=std(r-rm,20), rm=当日横截面等权市场收益. 复现旧策略V17排序键 | 无量纲 | 20 | True |
| uf_kst | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：1 * ts_mean(100 * ts_delta(close, 1 | 无量纲 | 0 | True |
| uf_rank_dlogvol2 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_delta(log(volume), 2)) | 无量纲 | 0 | True |
| uf_rank_ocratio | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank((close - open) / open) | 无量纲 | 0 | True |
| uf_quan_amp_20d_std | 扩展因子 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | 无量纲 | 0 | True |
| uf_quan_amp_ratio_20d | 扩展因子 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | 无量纲 | 0 | True |
| uf_quan_amp_skew_20d | 扩展因子 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | 无量纲 | 0 | True |
| uf_quan_high_tight_flag_score | 扩展因子 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | 无量纲 | 1 | True |
| uf_quan_limit_up_shakeout_score | 扩展因子 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | 无量纲 | 2 | True |
| uf_quan_ma5_ma20_diff | 扩展因子 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | 无量纲 | 0 | True |
| uf_quan_money_flow_20d | 扩展因子 | 从 factorlib 等价移植 | 无量纲 | 20 | True |
| uf_quan_quantgpt_vwap_decay | 扩展因子 | QuantGPT vwap_decay: close/vwap 10日衰减均量比 [vwap=amount/volume | 无量纲 | 10 | True |
| uf_quan_std_lower_shadow | 扩展因子 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | 无量纲 | 1 | True |
| uf_quan_std_upper_shadow | 扩展因子 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | 无量纲 | 1 | True |
| uf_quan_turtle_breakout_20d | 扩展因子 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | 无量纲 | 1 | True |
| uf_quan_upper_shadow_ratio | 扩展因子 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | 无量纲 | 0 | True |
| uf_quan_vol_price_trend | 扩展因子 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | 无量纲 | 1 | True |
| uf_quan_vol_ratio_5d | 扩展因子 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | 无量纲 | 1 | True |
| uf_quan_williams_lower | 扩展因子 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | 无量纲 | 1 | True |
| uf_quan_williams_upper | 扩展因子 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | 无量纲 | 1 | True |
| uf_rank_corr_ov10 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_corr(open, volume, 10)) | 无量纲 | 0 | True |
| uf_rank_olhc | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(open) + rank(low) - rank(high) | 无量纲 | 0 | True |
| uf_rank_pos12 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank((close - ts_min(low, 12)) / (t | 无量纲 | 0 | True |
| uf_sequ_seq_v2_htf | 扩展因子 | 高紧致旗形 4 条件 | 无量纲 | 40 | True |
| uf_sequ_seq_v2_limitup_shakeout | 扩展因子 | 前日涨停+今日洗盘 4 条件 | 无量纲 | 2 | True |
| uf_sequ_seq_v2_turtle | 扩展因子 | 收盘破 20 日高点 | 无量纲 | 20 | True |
| uf_sequ_seq_v2_uptrend_limitdown | 扩展因子 | 多头排列中跌停 | 无量纲 | 60 | True |
| uf_talib_ad | TA-Lib | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_ad) | 无量纲 | 0 | True |
| uf_talib_adosc | TA-Lib | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_adosc) | 无量纲 | 0 | True |
| uf_talib_adx | TA-Lib | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_adx) | 无量纲 | 1 | True |
| uf_talib_adxr | TA-Lib | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_adxr) | 无量纲 | 14 | True |
| uf_talib_atr_30 | TA-Lib | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | 无量纲 | 1 | True |
| uf_talib_atr_5 | TA-Lib | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | 无量纲 | 1 | True |
| uf_talib_atr_60 | TA-Lib | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | 无量纲 | 1 | True |
| uf_talib_atr_7 | TA-Lib | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | 无量纲 | 1 | True |
| uf_talib_avgprice | TA-Lib | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_avgprice) | 无量纲 | 0 | True |
| uf_talib_bbands_lower_10 | TA-Lib | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | 无量纲 | 10 | True |
| uf_talib_bbands_lower_30 | TA-Lib | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | 无量纲 | 30 | True |
| uf_talib_bbands_lower_60 | TA-Lib | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | 无量纲 | 60 | True |
| uf_talib_bbands_upper_10 | TA-Lib | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | 无量纲 | 10 | True |
| uf_talib_bbands_upper_30 | TA-Lib | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | 无量纲 | 30 | True |
| uf_talib_bbands_upper_60 | TA-Lib | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | 无量纲 | 60 | True |
| uf_talib_beta | TA-Lib | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_beta) | 无量纲 | 20 | True |
| uf_talib_bop | TA-Lib | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_bop) | 无量纲 | 0 | True |
| uf_talib_cmo | TA-Lib | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_cmo) | 无量纲 | 14 | True |
| uf_talib_cmo_10 | TA-Lib | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | 无量纲 | 1 | True |
| uf_talib_cmo_20 | TA-Lib | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | 无量纲 | 1 | True |
| uf_talib_cmo_30 | TA-Lib | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | 无量纲 | 1 | True |
| uf_talib_cmo_5 | TA-Lib | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | 无量纲 | 1 | True |
| uf_talib_correl | TA-Lib | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_correl) | 无量纲 | 0 | True |
| uf_talib_covar | TA-Lib | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_covar) | 无量纲 | 0 | True |
| uf_talib_dema | TA-Lib | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_dema) | 无量纲 | 0 | True |
| uf_talib_dx | TA-Lib | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_dx) | 无量纲 | 1 | True |
| uf_talib_ema_144 | TA-Lib | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | 无量纲 | 0 | True |
| uf_talib_ema_34 | TA-Lib | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | 无量纲 | 0 | True |
| uf_talib_linearreg | TA-Lib | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_linearreg) | 无量纲 | 14 | True |
| uf_talib_linearreg_angle | TA-Lib | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_linearreg_angle) | 无量纲 | 14 | True |
| uf_talib_linearreg_intercept | TA-Lib | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_linearreg_intercept) | 无量纲 | 14 | True |
| uf_talib_linearreg_slope | TA-Lib | 补齐缺口 (talib_py_defs) | 无量纲 | 14 | True |
| uf_talib_linearreg_slope_10 | TA-Lib | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | 无量纲 | 9 | True |
| uf_talib_linearreg_slope_20 | TA-Lib | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | 无量纲 | 19 | True |
| uf_talib_linearreg_slope_30 | TA-Lib | 前缀和恒等式实现的大窗口版本；已与 talib 同参数逐值比对 | 无量纲 | 30 | True |
| uf_talib_linearreg_slope_60 | TA-Lib | 前缀和恒等式实现的大窗口版本；已与 talib 同参数逐值比对 | 无量纲 | 60 | True |
| uf_talib_max | TA-Lib | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_max) | 无量纲 | 20 | True |
| uf_talib_max_10 | TA-Lib | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | 无量纲 | 10 | True |
| uf_talib_max_30 | TA-Lib | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | 无量纲 | 30 | True |
| uf_talib_mfi_21 | TA-Lib | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | 无量纲 | 21 | True |
| uf_talib_mfi_40 | TA-Lib | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | 无量纲 | 40 | True |
| uf_talib_mfi_7 | TA-Lib | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | 无量纲 | 7 | True |
| uf_talib_midpoint | TA-Lib | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_midpoint) | 无量纲 | 20 | True |
| uf_talib_min | TA-Lib | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_min) | 无量纲 | 20 | True |
| uf_talib_min_10 | TA-Lib | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | 无量纲 | 10 | True |
| uf_talib_min_30 | TA-Lib | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | 无量纲 | 30 | True |
| uf_talib_minus_di | TA-Lib | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_minus_di) | 无量纲 | 1 | True |
| uf_talib_minus_dm | TA-Lib | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_minus_dm) [repair2: per- | 无量纲 | 1 | True |
| uf_talib_mom | TA-Lib | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_mom) [repair2: per-symbo | 无量纲 | 10 | True |
| uf_talib_mom_60 | TA-Lib | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | 无量纲 | 60 | True |
| uf_talib_natr_10 | TA-Lib | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | 无量纲 | 1 | True |
| uf_talib_natr_20 | TA-Lib | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | 无量纲 | 1 | True |
| uf_talib_natr_30 | TA-Lib | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | 无量纲 | 1 | True |
| uf_talib_plus_di | TA-Lib | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_plus_di) | 无量纲 | 1 | True |
| uf_talib_plus_dm | TA-Lib | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_plus_dm) [repair2: per-s | 无量纲 | 1 | True |
| uf_talib_ppo | TA-Lib | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_ppo) | 无量纲 | 0 | True |
| uf_talib_roc_120 | TA-Lib | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | 无量纲 | 120 | True |
| uf_talib_rsi_21 | TA-Lib | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | 无量纲 | 1 | True |
| uf_talib_rsi_60 | TA-Lib | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | 无量纲 | 1 | True |
| uf_talib_stddev_10 | TA-Lib | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | 无量纲 | 10 | True |
| uf_talib_stddev_120 | TA-Lib | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | 无量纲 | 120 | True |
| uf_talib_stddev_5 | TA-Lib | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | 无量纲 | 5 | True |
| uf_talib_stoch_d | TA-Lib | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_stoch_d) | 无量纲 | 5 | True |
| uf_talib_stoch_k | TA-Lib | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_stoch_k) | 无量纲 | 5 | True |
| uf_talib_t3 | TA-Lib | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_t3) | 无量纲 | 0 | True |
| uf_talib_tema | TA-Lib | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_tema) | 无量纲 | 0 | True |
| uf_talib_trima | TA-Lib | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_trima) | 无量纲 | 11 | True |
| uf_talib_trix | TA-Lib | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_trix) | 无量纲 | 1 | True |
| uf_talib_trix_20 | TA-Lib | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | 无量纲 | 1 | True |
| uf_talib_trix_30 | TA-Lib | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | 无量纲 | 1 | True |
| uf_talib_trix_5 | TA-Lib | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | 无量纲 | 1 | True |
| uf_talib_tsf | TA-Lib | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_tsf) | 无量纲 | 14 | True |
| uf_talib_ultosc | TA-Lib | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_ultosc) | 无量纲 | 28 | True |
| uf_talib_var | TA-Lib | 补齐缺口 (talib_py_defs) | 无量纲 | 20 | True |
| uf_talib_willr | TA-Lib | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_willr) | 无量纲 | 14 | True |
| uf_talib_willr_30 | TA-Lib | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | 无量纲 | 30 | True |
| uf_talib_willr_5 | TA-Lib | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | 无量纲 | 5 | True |
| uf_talib_willr_60 | TA-Lib | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | 无量纲 | 60 | True |
| uf_talib_wma_30 | TA-Lib | 前缀和恒等式实现的大窗口版本；已与 talib 同参数逐值比对 | 无量纲 | 31 | True |
| uf_talib_wma_5 | TA-Lib | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | 无量纲 | 4 | True |
| uf_talib_wma_60 | TA-Lib | 前缀和恒等式实现的大窗口版本；已与 talib 同参数逐值比对 | 无量纲 | 61 | True |
| uf_zb_asi_asi | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 2 | True |
| uf_zb_asi_asit | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 6 | True |
| uf_zb_atr10 | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 1 | True |
| uf_zb_atr20 | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 1 | True |
| uf_zb_bias6_b1 | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 6 | True |
| uf_zb_bias6_b2 | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 6 | True |
| uf_zb_bias6_b3 | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 12 | True |
| uf_zb_brar_ar_ar | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 26 | True |
| uf_zb_brar_ar_br | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 26 | True |
| uf_zb_cci14 | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 14 | True |
| uf_zb_cci20 | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 20 | True |
| uf_zb_cr20 | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 20 | True |
| uf_zb_dfma_dif | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 50 | True |
| uf_zb_dfma_difma | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 50 | True |
| uf_zb_dmi_pdi_adx | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 1 | True |
| uf_zb_dmi_pdi_adxr | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 14 | True |
| uf_zb_dpo20_dpo | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 20 | True |
| uf_zb_dpo20_madpo | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 20 | True |
| uf_zb_ema100 | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 0 | True |
| uf_zb_ema200 | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 0 | True |
| uf_zb_ema50 | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 0 | True |
| uf_zb_emv14_emv | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 1 | True |
| uf_zb_emv14_maemv | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 14 | True |
| uf_zb_hhv20 | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 20 | True |
| uf_zb_hhv60 | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 60 | True |
| uf_zb_kdj_k_d | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 9 | True |
| uf_zb_kdj_k_j | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 9 | True |
| uf_zb_kdj_k_k | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 9 | True |
| uf_zb_ktn_up_down | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 20 | True |
| uf_zb_ktn_up_up | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 20 | True |
| uf_zb_llv20 | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 20 | True |
| uf_zb_llv60 | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 60 | True |
| uf_zb_ma120 | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 120 | True |
| uf_zb_ma250 | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 250 | True |
| uf_zb_mass_mamass | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 25 | True |
| uf_zb_mass_mass | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 25 | True |
| uf_zb_mfi14 | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 14 | True |
| uf_zb_mtm12_mtm | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 12 | True |
| uf_zb_mtm12_mtmma | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 12 | True |
| uf_zb_obv | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 1 | True |
| uf_zb_psy12_psyma | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 12 | True |
| uf_zb_psy24_psy | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 24 | True |
| uf_zb_psy24_psyma | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 24 | True |
| uf_zb_ref_c_1 | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 1 | True |
| uf_zb_ref_c_10 | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 10 | True |
| uf_zb_ref_c_20 | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 20 | True |
| uf_zb_ref_c_5 | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 5 | True |
| uf_zb_roc12_maroc | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 12 | True |
| uf_zb_roc12_roc | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 12 | True |
| uf_zb_rsi12 | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 1 | True |
| uf_zb_rsi36 | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 1 | True |
| uf_zb_sma20_1 | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 0 | True |
| uf_zb_sma60_1 | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 0 | True |
| uf_zb_std20 | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 20 | True |
| uf_zb_std60 | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 60 | True |
| uf_zb_taq_up_mid | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 20 | True |
| uf_zb_trix_trix | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 1 | True |
| uf_zb_trix_trma | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 20 | True |
| uf_zb_vr26 | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 26 | True |
| uf_zb_vr40 | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 40 | True |
| uf_zb_wma10 | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 9 | True |
| uf_zb_wma20 | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 19 | True |
| uf_zb_wr10_wr | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 10 | True |
| uf_zb_xsii_x2 | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 20 | True |
| uf_zb_xsii_x3 | 技术 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | 无量纲 | 20 | True |
| uf_alph_alpha052_v2 | 扩展因子 | -1*d_min5*rank_long*ts_rv [拆两层] | 无量纲 | 0 | True |
| uf_alpha101_003 | 自定义 | 原: -1*ts_corr(rank(open),rank(volume),10)。修复: T2 + is_finite | 无量纲 | 10 | True |
| uf_alpha101_004 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * ts_rank(uf_csr_low, 9) | 无量纲 | 0 | True |
| uf_alpha101_005 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(open - ts_mean(close / (1 + vw | 无量纲 | 0 | True |
| uf_alpha101_011 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：(rank(ts_max(close / (1 + vwap_bias | 无量纲 | 0 | True |
| uf_alpha101_013 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * rank(ts_cov(uf_csr_close, uf_c | 无量纲 | 0 | True |
| uf_alpha101_016 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * rank(ts_cov(uf_csr_high, uf_cs | 无量纲 | 0 | True |
| uf_alpha101_022 | 自定义 | 原: -1*(ts_delta(ts_corr(high,vol,5),5)*rank(ts_std(close,20) | 无量纲 | 0 | True |
| uf_alpha101_025 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank((-1 * change_pct) * ts_mean(am | 无量纲 | 0 | True |
| uf_csr_vwap | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(close / (1 + vwap_bias)) | 无量纲 | 0 | True |
| uf_alpha101_040 | 自定义 | 原: -1*rank(ts_std(high,10))*ts_corr(high,volume,10)。修复: corr | 无量纲 | 0 | True |
| uf_alpha101_041 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：sqrt(high * low) - close / (1 + vwa | 无量纲 | 0 | True |
| uf_alpha101_044 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * ts_corr(high, uf_csr_volume, 5 | 无量纲 | 0 | True |
| uf_alpha101_061 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：if_else(rank(close / (1 + vwap_bias | 无量纲 | 0 | True |
| uf_alpha101_062 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：if_else(rank(ts_corr(close / (1 + v | 无量纲 | 0 | True |
| uf_alpha101_064 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：if_else(rank(ts_corr(ts_sum(open *  | 无量纲 | 0 | True |
| uf_alpha101_065 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：if_else(rank(ts_corr(open * 0.008 + | 无量纲 | 0 | True |
| uf_alpha101_068 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：if_else(ts_rank(ts_corr(uf_csr_high | 无量纲 | 0 | True |
| uf_alpha101_072 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(decay_linear(ts_corr((high + l | 无量纲 | 0 | True |
| uf_alpha101_073 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * max(rank(decay_linear(ts_delta | 无量纲 | 0 | True |
| uf_rank_hvw | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(high * 0.026 + (close / (1 + v | 无量纲 | 0 | True |
| uf_alpha101_075 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_corr(close / (1 + vwap_bias | 无量纲 | 0 | True |
| uf_alpha101_077 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：min(rank(decay_linear((high + low)  | 无量纲 | 0 | True |
| uf_alpha101_083 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：(rank(ts_delay((high - low) / (ts_s | 无量纲 | 0 | True |
| uf_alpha101_086 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * if_else(ts_rank(ts_corr(close, | 无量纲 | 0 | True |
| uf_alpha101_092 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：min(ts_rank(decay_linear(if_else((h | 无量纲 | 0 | True |
| uf_gtja_001 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：(-1 * ts_corr(uf_mid_709caf11, uf_m | 无量纲 | 0 | True |
| uf_gtja_005 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：(-1 * ts_max(uf_mid_b850fd75, 3)) | 无量纲 | 0 | True |
| uf_rank_corr_hv3 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_corr(uf_csr_high, uf_csr_vo | 无量纲 | 0 | True |
| uf_gtja_061 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：max(rank(decay_linear(ts_delta((amo | 无量纲 | 0 | True |
| uf_gtja_062 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：-ts_corr(high, uf_mid_3f2a4f93, 5) | 无量纲 | 0 | True |
| uf_gtja_064 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：max( rank(decay_linear(ts_corr(uf_m | 无量纲 | 0 | True |
| uf_gtja_069 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：if_else(uf_mid_sdtm_69 > uf_mid_sdb | 无量纲 | 0 | True |
| uf_gtja_074 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_corr(ts_sum(low*0.35 + (amo | 无量纲 | 0 | True |
| uf_gtja_101 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：((rank(ts_corr(close, ts_sum(ts_mea | 无量纲 | 0 | True |
| uf_gtja_119 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(decay_linear(ts_corr(close / ( | 无量纲 | 0 | True |
| uf_gtja_124 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：(close - close / (1 + vwap_bias)) / | 无量纲 | 0 | True |
| uf_gtja_125 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(decay_linear(ts_corr(close / ( | 无量纲 | 0 | True |
| uf_gtja_138 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * (rank(decay_linear(ts_delta(0. | 无量纲 | 0 | True |
| uf_gtja_140 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：min(rank(decay_linear(uf_csr_open + | 无量纲 | 0 | True |
| uf_gtja_141 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * rank(ts_corr(uf_csr_high, uf_c | 无量纲 | 0 | True |
| uf_gtja_142 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * uf_rank_tsrc10_142 * uf_rank_d | 无量纲 | 0 | True |
| uf_gtja_144 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sum(if_else(close < ts_delay(clo | 无量纲 | 0 | True |
| uf_gtja_156 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * max(rank(decay_linear(close /  | 无量纲 | 0 | True |
| uf_gtja_159 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：((close - ts_sum(uf_mid_159_p2, 6)) | 无量纲 | 0 | True |
| uf_gtja_166 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：5 * ts_sum(uf_mid_166_centered, 20) | 无量纲 | 0 | True |
| uf_rank_r3_170 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(close / (1 + vwap_bias) - ts_d | 无量纲 | 0 | True |
| uf_gtja_172 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_mean(abs(uf_mid_pos_ld14 * 100 / | 无量纲 | 0 | True |
| uf_gtja_176 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_corr(uf_csr_stochk, uf_csr_volum | 无量纲 | 0 | True |
| uf_gtja_179 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_corr(close / (1 + vwap_bias | 无量纲 | 0 | True |
| uf_gtja_186 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：(ts_mean(abs(uf_mid_pos_ld14 * 100  | 无量纲 | 0 | True |
| uf_kst_signal | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_mean(uf_kst, 9) | 无量纲 | 0 | True |
| uf_quan_buy_pressure | 扩展因子 | cs_rank(corr(ret5, volchg5, 20)) [拆两层] | 无量纲 | 0 | True |
| uf_quan_gap_overnight | 扩展因子 | cs_rank(ma20(gap)) [拆两层] | 无量纲 | 0 | True |
| uf_quan_hf_pv_corr_21 | 扩展因子 | cs_rank(corr(close,vol,21)) [拆两层] | 无量纲 | 0 | True |
| uf_quan_lvlh2_alpha21 | 扩展因子 | cs_rank(sig) [拆两层] | 无量纲 | 0 | True |
| uf_quan_quantgpt_ret_vol_mom | 扩展因子 | cs_rank(decay5(ret*vol/adv20)) [拆两层] | 无量纲 | 0 | True |
| uf_quan_salience_str | 扩展因子 | cs_rank(max_ret20/sum_abs20) [拆两层] | 无量纲 | 0 | True |
| uf_sequ_seq_v2_rps_breakout | 扩展因子 | RPS60/120 双突破 + 60日新高 [拆两层] | 无量纲 | 0 | True |
| uf_acad_r_beta | 扩展因子 | 从 factorlib 等价移植 (修复: 市场均值/收益正确分组) | 无量纲 | 60 | True |
| uf_alph_alpha005_v2 | 扩展因子 | 从 factorlib 等价移植 (修复: 时序/截面分组拆层) | 无量纲 | 0 | True |
| uf_alpha101_027 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：if_else(0.5 < rank(ts_sum(ts_corr(u | 无量纲 | 0 | True |
| uf_alpha101_074 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：if_else(rank(ts_corr(close, ts_sum( | 无量纲 | 0 | True |
| uf_rank_corr_vv5 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_corr(uf_csr_volume, uf_csr_ | 无量纲 | 0 | True |
| uf_gtja_032 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * ts_sum(uf_rank_corr_hv3, 3) | 无量纲 | 0 | True |
| uf_rank_corr_vv6 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_corr(uf_csr_volume, uf_csr_ | 无量纲 | 0 | True |
| uf_gtja_075 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sum(if_else(close - open > 0 and | 无量纲 | 0 | True |
| uf_gtja_098 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：if_else(uf_mid_98_cond <= 0.05, -1  | 无量纲 | 0 | True |
| uf_gtja_114 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：uf_rank_pd114 * power(uf_csr_volume | 无量纲 | 0 | True |
| uf_gtja_130 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(decay_linear(ts_corr((high+low | 无量纲 | 0 | True |
| uf_gtja_137 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：16 * uf_mid_num137 / (if_else(uf_mi | 无量纲 | 0 | True |
| uf_gtja_154 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：if_else(uf_mid_154_a < uf_mid_154_c | 无量纲 | 0 | True |
| uf_gtja_157 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_min(uf_mid_157_lhs, 5) + ts_rank | 无量纲 | 0 | True |
| uf_gtja_163 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(uf_mid_163_inner) | 无量纲 | 0 | True |
| uf_gtja_170 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：uf_rank_r1_170 * volume / ts_mean(v | 无量纲 | 0 | True |
| uf_gtja_182 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sum(if_else(if_else(close - open | 无量纲 | 0 | True |
| uf_gtja_190 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：log((ts_sum(if_else(uf_mid_p1_190 > | 无量纲 | 0 | True |
| uf_kst_hist | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：uf_kst - uf_kst_signal | 无量纲 | 0 | True |
| uf_kst_state | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：if_else(uf_kst > uf_kst_signal, 1,  | 无量纲 | 0 | True |
| uf_gtja016 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * ts_max(uf_rank_corr_vv5, 5) | 无量纲 | 0 | True |
| uf_gtja_036 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_sum(uf_rank_corr_vv6, 2)) | 无量纲 | 0 | True |
| uf_gtja_055 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sum(16 * uf_mid_num137 / uf_mid_ | 无量纲 | 0 | True |
| uf_gtja_090 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * rank(uf_mid_corr_wv5) | 无量纲 | 0 | True |
| uf_gtja_181 | 自定义 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sum(uf_mid_181_ret - ts_mean(uf_ | 无量纲 | 0 | True |
| uf_val_ep | 价值 | 1/pe_ttm（市盈率倒数，越便宜越大） | 无量纲 | 0 | True |
| uf_val_bp | 价值 | 1/pb（市净率倒数，越便宜越大） | 无量纲 | 0 | True |
| uf_val_sp | 价值 | 1/ps_ttm（市销率倒数，越便宜越大） | 无量纲 | 0 | True |
| uf_val_dy | 价值 | 股息率 dv_ratio（%） | 无量纲 | 0 | True |
| uf_fin_ocf_ratio | 财务 | 经营现金流/营收（现金转化率，越大越好） | 无量纲 | 0 | True |
| uf_fin_accrual_inv | 财务 | 负应计质量 = -(净利润-经营现金流)/总资产（越大越好） | 无量纲 | 0 | True |

## TV 因子（218，panel 无列 → in_panel=false）

| id | aliases | family | definition | implementation | params |
|---|---|---|---|---|---|
| tv_sma | ind_sma, SMA | 技术 | close 的 n 日简单均线（趋势基准） | scripts/tv_assets.py::tv_indicators.ind_sma | {"length": {"min": 5, "max": 120, "step": 5, "bucket": "Signal"}} |
| tv_ema | ind_ema, EMA | 技术 | 指数加权均线（span=length） | scripts/tv_assets.py::tv_indicators.ind_ema | {"length": {"min": 5, "max": 120, "step": 5, "bucket": "Signal"}} |
| tv_wma | ind_wma, WMA | 技术 | 线性加权均线（权重 1..n） | scripts/tv_assets.py::tv_indicators.ind_wma | {"length": {"min": 5, "max": 120, "step": 5, "bucket": "Signal"}} |
| tv_rsi | ind_rsi, RSI | 动量 | Wilder RSI（rma 平滑） | scripts/tv_assets.py::tv_indicators.ind_rsi | {"length": {"min": 5, "max": 30, "step": 1, "bucket": "Signal"}, "overbought": { |
| tv_macd | ind_macd, MACD | 动量 | EMA(fast)-EMA(slow)，取 hist=line-signal | scripts/tv_assets.py::tv_indicators.ind_macd | {"fast": {"min": 6, "max": 20, "step": 2, "bucket": "Signal"}, "slow": {"min": 2 |
| tv_bb | ind_bb, Bollinger Bands %b | 波动 | 布林带内相对位置 %b=(close-lower)/(upper-lower) | scripts/tv_assets.py::tv_indicators.ind_bb | {"length": {"min": 10, "max": 60, "step": 5, "bucket": "Signal"}, "mult": {"min" |
| tv_atr | ind_atr, ATR | 波动 | 平均真实波幅（RMA） | scripts/tv_assets.py::tv_indicators.ind_atr | {"length": {"min": 5, "max": 30, "step": 1, "bucket": "Signal"}} |
| tv_adx | ind_adx, ADX | 动量 | 趋势强度 ADX（DMI 第三输出） | scripts/tv_assets.py::tv_indicators.ind_adx | {"di_len": {"min": 5, "max": 30, "step": 1, "bucket": "Signal"}, "adx_len": {"mi |
| tv_sar | ind_sar, Parabolic SAR | 技术 | 抛物线 SAR（收盘相对 SAR 的距离） | scripts/tv_assets.py::tv_indicators.ind_sar | {"step": {"min": 0.01, "max": 0.05, "step": 0.01, "bucket": "Signal"}, "max_step |
| tv_stoch | ind_stoch, Stochastic %K | 动量 | 随机指标 %K=(close-lowest)/(highest-lowest)*100 | scripts/tv_assets.py::tv_indicators.ind_stoch | {"k": {"min": 5, "max": 30, "step": 1, "bucket": "Signal"}, "d": {"min": 2, "max |
| tv_cci | ind_cci, CCI | 动量 | 顺势指标 (tp-sma(tp))/(0.015*dev) | scripts/tv_assets.py::tv_indicators.ind_cci | {"length": {"min": 10, "max": 40, "step": 5, "bucket": "Signal"}} |
| tv_roc | ind_roc, ROC | 动量 | n 日变动率 % | scripts/tv_assets.py::tv_indicators.ind_roc | {"length": {"min": 5, "max": 60, "step": 5, "bucket": "Signal"}} |
| tv_obv | ind_obv, OBV | 量价 | 能量潮 OBV 的 n 日变化 | scripts/tv_assets.py::tv_indicators.ind_obv | {"length": {"min": 5, "max": 60, "step": 5, "bucket": "Signal"}} |
| tv_mfi | ind_mfi, MFI | 量价 | 资金流量指标（价×量 的 RSI 化） | scripts/tv_assets.py::tv_indicators.ind_mfi | {"length": {"min": 5, "max": 30, "step": 1, "bucket": "Signal"}} |
| tv_dmi | ind_dmi, DMI (+DI - -DI) | 动量 | +DI 减 -DI | scripts/tv_assets.py::tv_indicators.ind_dmi | {"di_len": {"min": 5, "max": 30, "step": 1, "bucket": "Signal"}, "adx_len": {"mi |
| tv_supertrend | ind_supertrend, Supertrend direction | 技术 | Supertrend 方向（+1 多 / -1 空） | scripts/tv_assets.py::tv_indicators.ind_supertrend | {"factor": {"min": 1.0, "max": 4.0, "step": 0.5, "bucket": "Signal"}, "period":  |
| tv_kama | ind_kama, KAMA | 技术 | 考夫曼自适应均线 → 收盘相对偏离 | scripts/tv_assets.py::tv_indicators.ind_kama | {"er": {"min": 5, "max": 20, "step": 1, "bucket": "Signal"}, "fast": {"min": 2,  |
| tv_alma | ind_alma, ALMA | 技术 | Arnaud Legoux 高斯加权均线 → 相对偏离 | scripts/tv_assets.py::tv_indicators.ind_alma | {"length": {"min": 5, "max": 30, "step": 2, "bucket": "Signal"}, "offset": {"min |
| tv_trix | ind_trix, TRIX | 动量 | 三重 EMA 的变动率 (%) | scripts/tv_assets.py::tv_indicators.ind_trix | {"length": {"min": 5, "max": 30, "step": 1, "bucket": "Signal"}} |
| tv_pmo | ind_pmo, PMO | 动量 | Price Momentum Oscillator | scripts/tv_assets.py::tv_indicators.ind_pmo | {"l1": {"min": 20, "max": 50, "step": 5, "bucket": "Signal"}, "l2": {"min": 10,  |
| tv_smi | ind_smi, SMI | 动量 | Stochastic Momentum Index | scripts/tv_assets.py::tv_indicators.ind_smi | {"length": {"min": 5, "max": 30, "step": 2, "bucket": "Signal"}} |
| tv_ulcer | ind_ulcer, Ulcer Index | 波动 | 回撤平方均根（Ulcer） | scripts/tv_assets.py::tv_indicators.ind_ulcer | {"length": {"min": 5, "max": 40, "step": 1, "bucket": "Signal"}} |
| tv_vwap | ind_vwap, VWAP distance | 量价 | 滚动 VWAP → 收盘相对偏离 | scripts/tv_assets.py::tv_indicators.ind_vwap | {"length": {"min": 5, "max": 60, "step": 5, "bucket": "Signal"}} |
| tv_nvi | ind_nvi, NVI slope | 量价 | 负成交量指数 n 日变化 | scripts/tv_assets.py::tv_indicators.ind_nvi | {"length": {"min": 5, "max": 60, "step": 5, "bucket": "Signal"}} |
| tv_pvi | ind_pvi, PVI slope | 量价 | 正成交量指数 n 日变化 | scripts/tv_assets.py::tv_indicators.ind_pvi | {"length": {"min": 5, "max": 60, "step": 5, "bucket": "Signal"}} |
| tv_hma | ind_hma, HMA | 技术 | Hull 均线 → 相对偏离 | scripts/tv_assets.py::tv_indicators.ind_hma | {"length": {"min": 5, "max": 60, "step": 5, "bucket": "Signal"}} |
| tv_rma | ind_rma, RMA | 技术 | Wilder 平滑均线 → 相对偏离 | scripts/tv_assets.py::tv_indicators.ind_rma | {"length": {"min": 5, "max": 60, "step": 5, "bucket": "Signal"}} |
| tv_tsi | ind_tsi, TSI | 动量 | True Strength Index | scripts/tv_assets.py::tv_indicators.ind_tsi | {"long": {"min": 20, "max": 40, "step": 5, "bucket": "Signal"}, "short": {"min": |
| tv_wpr | ind_wpr, Williams %R | 技术 | Williams %R (-100..0) | scripts/tv_assets.py::tv_indicators.ind_wpr | {"length": {"min": 5, "max": 30, "step": 1, "bucket": "Signal"}} |
| tv_ao | ind_ao, Awesome Oscillator | 技术 | SMA(hl2,5) - SMA(hl2,34) | scripts/tv_assets.py::tv_indicators.ind_ao | {"fast": {"min": 3, "max": 10, "step": 1, "bucket": "Signal"}, "slow": {"min": 2 |
| tv_cmo | ind_cmo, CMO | 动量 | Chande 动量振荡器 | scripts/tv_assets.py::tv_indicators.ind_cmo | {"length": {"min": 5, "max": 30, "step": 2, "bucket": "Signal"}} |
| tv_dpo | ind_dpo, DPO | 技术 | Detrended Price Oscillator（近似：close-sma） | scripts/tv_assets.py::tv_indicators.ind_dpo | {"length": {"min": 10, "max": 60, "step": 5, "bucket": "Signal"}} |
| tv_efi | ind_efi, Elder Force Index | 技术 | EMA(change(close)*volume) | scripts/tv_assets.py::tv_indicators.ind_efi | {"length": {"min": 5, "max": 30, "step": 1, "bucket": "Signal"}} |
| tv_eom | ind_eom, Ease of Movement | 技术 | SMA(dist*(high-low)/volume) | scripts/tv_assets.py::tv_indicators.ind_eom | {"length": {"min": 5, "max": 30, "step": 1, "bucket": "Signal"}} |
| tv_fisher | ind_fisher, Fisher Transform | 动量 | Ehlers Fisher 变换 | scripts/tv_assets.py::tv_indicators.ind_fisher | {"length": {"min": 5, "max": 30, "step": 1, "bucket": "Signal"}} |
| tv_kst | ind_kst, KST | 动量 | Know Sure Thing（4 个 ROC 的加权平滑和） | scripts/tv_assets.py::tv_indicators.ind_kst | {"r1": {"min": 5, "max": 20, "step": 1, "bucket": "Signal"}, "r2": {"min": 10, " |
| tv_mass | ind_mass, Mass Index | 技术 | sum(range,n)/sum(range,n2) | scripts/tv_assets.py::tv_indicators.ind_mass | {"n": {"min": 15, "max": 30, "step": 1, "bucket": "Signal"}, "n2": {"min": 5, "m |
| tv_pgo | ind_pgo, Pretty Good Oscillator | 技术 | (close-sma)/ATR | scripts/tv_assets.py::tv_indicators.ind_pgo | {"length": {"min": 5, "max": 30, "step": 1, "bucket": "Signal"}} |
| tv_ppo | ind_ppo, PPO | 动量 | Percentage Price Oscillator | scripts/tv_assets.py::tv_indicators.ind_ppo | {"fast": {"min": 6, "max": 20, "step": 2, "bucket": "Signal"}, "slow": {"min": 2 |
| tv_qstick | ind_qstick, Qstick | 量价 | SMA(close-open,n) 多头力度 | scripts/tv_assets.py::tv_indicators.ind_qstick | {"length": {"min": 3, "max": 30, "step": 1, "bucket": "Signal"}} |
| tv_rvi | ind_rvi, Relative Vigor Index | 技术 | RVI（SMA 近似） | scripts/tv_assets.py::tv_indicators.ind_rvi | {"length": {"min": 5, "max": 30, "step": 1, "bucket": "Signal"}} |
| tv_stc | ind_stc, Schaff Trend Cycle | 技术 | STC（MACD 的循环随机化，近似实现） | scripts/tv_assets.py::tv_indicators.ind_stc | {"fast": {"min": 10, "max": 30, "step": 1, "bucket": "Signal"}, "slow": {"min":  |
| tv_stochrsi | ind_stochrsi, Stochastic RSI | 动量 | RSI 的随机化 | scripts/tv_assets.py::tv_indicators.ind_stochrsi | {"rsi_n": {"min": 7, "max": 21, "step": 1, "bucket": "Signal"}, "stoch_n": {"min |
| tv_uo | ind_uo, Ultimate Oscillator | 技术 | Ultimate Oscillator | scripts/tv_assets.py::tv_indicators.ind_uo | {"n1": {"min": 5, "max": 10, "step": 1, "bucket": "Signal"}, "n2": {"min": 10, " |
| tv_vortex | ind_vortex, Vortex Indicator | 动量 | VI+ - VI- | scripts/tv_assets.py::tv_indicators.ind_vortex | {"length": {"min": 5, "max": 30, "step": 1, "bucket": "Signal"}} |
| tv_aroon | ind_aroon, Aroon oscillator | 动量 | Aroon up - down (-100..100) | scripts/tv_assets.py::tv_indicators.ind_aroon | {"length": {"min": 5, "max": 40, "step": 1, "bucket": "Signal"}} |
| tv_kc | ind_kc, Keltner position | 技术 | Keltner 通道内相对位置 | scripts/tv_assets.py::tv_indicators.ind_kc | {"length": {"min": 10, "max": 40, "step": 5, "bucket": "Signal"}, "mult": {"min" |
| tv_linreg | ind_linreg, Linear Regression resid | 技术 | 滚动线性回归残差（price - fit） | scripts/tv_assets.py::tv_indicators.ind_linreg | {"length": {"min": 5, "max": 40, "step": 1, "bucket": "Signal"}} |
| tv_stdev | ind_stdev, Stdev % | 波动 | close 的 n 日标准差 / close | scripts/tv_assets.py::tv_indicators.ind_stdev | {"length": {"min": 5, "max": 60, "step": 5, "bucket": "Signal"}} |
| tv_donchian | ind_donchian, Donchian position | 波动 | Donchian 通道内相对位置 | scripts/tv_assets.py::tv_indicators.ind_donchian | {"length": {"min": 10, "max": 60, "step": 5, "bucket": "Signal"}} |
| tv_c_dema | c_dema, DEMA | 技术 | 2*EMA-EMA(EMA) | scripts/tv_assets.py::tv_community.c_dema | {"length": {"min": 5, "max": 50, "step": 2, "bucket": "Signal"}} |
| tv_c_alma | c_alma, ALMA (community) | 技术 | ALMA 源码实现 | scripts/tv_assets.py::tv_community.c_alma | {"length": {"min": 5, "max": 30, "step": 2, "bucket": "Signal"}} |
| tv_c_lwma | c_lwma, LWMA | 技术 | 线性加权均线 | scripts/tv_assets.py::tv_community.c_lwma | {"length": {"min": 5, "max": 60, "step": 5, "bucket": "Signal"}} |
| tv_c_ao | c_ao, AO (community) | 动量 | Awesome Oscillator 源码实现 | scripts/tv_assets.py::tv_community.c_ao | {"fast": {"min": 3, "max": 10, "step": 1, "bucket": "Signal"}, "slow": {"min": 2 |
| tv_c_cmo | c_cmo, CMO (community) | 动量 | Chande CMO | scripts/tv_assets.py::tv_community.c_cmo | {"length": {"min": 5, "max": 30, "step": 2, "bucket": "Signal"}} |
| tv_c_coppock | c_coppock, Coppock | 动量 | Coppock Curve | scripts/tv_assets.py::tv_community.c_coppock | {"length": {"min": 5, "max": 20, "step": 1, "bucket": "Signal"}, "l1": {"min": 1 |
| tv_c_demarker | c_demarker, DeMarker | 技术 | DeMarker | scripts/tv_assets.py::tv_community.c_demarker | {"length": {"min": 5, "max": 30, "step": 1, "bucket": "Signal"}} |
| tv_c_kairi | c_kairi, Kairi | 技术 | Kairi Relative Index | scripts/tv_assets.py::tv_community.c_kairi | {"length": {"min": 5, "max": 30, "step": 1, "bucket": "Signal"}} |
| tv_c_ppo | c_ppo, PPO (community) | 动量 | PPO 源码实现 | scripts/tv_assets.py::tv_community.c_ppo | {"fast": {"min": 6, "max": 20, "step": 2, "bucket": "Signal"}, "slow": {"min": 2 |
| tv_c_pgo | c_pgo, PGO (community) | 动量 | Pretty Good Oscillator | scripts/tv_assets.py::tv_community.c_pgo | {"length": {"min": 5, "max": 30, "step": 1, "bucket": "Signal"}} |
| tv_c_damping | c_damping, Damping Index | 量价 | sma[1]/sma[6] 阻尼 | scripts/tv_assets.py::tv_community.c_damping | {"n": {"min": 3, "max": 10, "step": 1, "bucket": "Signal"}} |
| tv_c_natr | c_natr, NATR | 波动 | 100*ATR/close | scripts/tv_assets.py::tv_community.c_natr | {"length": {"min": 5, "max": 30, "step": 1, "bucket": "Signal"}} |
| tv_c_volratio | c_volratio, Volatility Ratio | 波动 | tr/(max-min) | scripts/tv_assets.py::tv_community.c_volratio | {"length": {"min": 5, "max": 30, "step": 1, "bucket": "Signal"}} |
| tv_c_mayer | c_mayer, Mayer Multiple | 技术 | price/SMA | scripts/tv_assets.py::tv_community.c_mayer | {"length": {"min": 50, "max": 250, "step": 50, "bucket": "Signal"}} |
| tv_c_klinger | c_klinger, Klinger VO | 量价 | Klinger Volume Oscillator | scripts/tv_assets.py::tv_community.c_klinger | {"fast": {"min": 20, "max": 50, "step": 2, "bucket": "Signal"}, "slow": {"min":  |
| tv_c_nvi | c_nvi, NVI (community) | 量价 | Negative Volume Index（初始 100） | scripts/tv_assets.py::tv_community.c_nvi | {} |
| tv_c_pvi | c_pvi, PVI (community) | 量价 | Positive Volume Index（初始 100） | scripts/tv_assets.py::tv_community.c_pvi | {} |
| tv_c_pvt | c_pvt, PVT | 量价 | Price Volume Trend（累计） | scripts/tv_assets.py::tv_community.c_pvt | {} |
| tv_c_netvol | c_netvol, Net Volume | 量价 | sign(Δclose)*volume | scripts/tv_assets.py::tv_community.c_netvol | {} |
| tv_c_kurtosis | c_kurtosis, Kurtosis | 技术 | Kurtosis (FK-FSK) | scripts/tv_assets.py::tv_community.c_kurtosis | {"mom_len": {"min": 2, "max": 6, "step": 1, "bucket": "Signal"}, "fast": {"min": |
| tv_c_kendall | c_kendall, Kendall tau(c,v) | 技术 | 滚动 Kendall tau（close vs volume，原跨品种→同标的两序列适配） | scripts/tv_assets.py::tv_community.c_kendall | {"n": {"min": 10, "max": 40, "step": 5, "bucket": "Signal"}} |
| tv_c_mad | c_mad, MAD | 技术 | Mean Absolute Deviation | scripts/tv_assets.py::tv_community.c_mad | {"n": {"min": 5, "max": 30, "step": 1, "bucket": "Signal"}} |
| tv_c_accel_bands | c_accel_bands, Acceleration Bands | 波动 | Acceleration Bands 位置 | scripts/tv_assets.py::tv_community.c_accel_bands | {"n": {"min": 10, "max": 40, "step": 5, "bucket": "Signal"}, "factor": {"min": 0 |
| tv_c_iqr_bands | c_iqr_bands, IQR Bands | 波动 | 四分位带位置 | scripts/tv_assets.py::tv_community.c_iqr_bands | {"n": {"min": 7, "max": 30, "step": 1, "bucket": "Signal"}, "mult": {"min": 1.0, |
| tv_c_zscore | c_zscore, Z-Score | 技术 | z=(close-sma)/stdev | scripts/tv_assets.py::tv_community.c_zscore | {"n": {"min": 5, "max": 60, "step": 5, "bucket": "Signal"}} |
| tv_c_ulcer | c_ulcer, Ulcer (community) | 波动 | Ulcer Index 源码实现 | scripts/tv_assets.py::tv_community.c_ulcer | {"n": {"min": 5, "max": 40, "step": 1, "bucket": "Signal"}} |
| tv_c_vortex_bands | c_vortex_bands, Vortex Bands | 波动 | Vortex Bands (close-basis)/dev | scripts/tv_assets.py::tv_community.c_vortex_bands | {"n": {"min": 10, "max": 40, "step": 5, "bucket": "Signal"}, "mult": {"min": 1.0 |
| tv_exp_adema | exp_adema, Alpha-Decreasing EMA | 技术 | Alpha-Decreasing EMA | scripts/tv_expand.py::exp_adema | {} |
| tv_exp_lsma | exp_lsma, Least Squares MA | 技术 | Least Squares MA | scripts/tv_expand.py::exp_lsma | {"n": {"min": 14, "max": 14, "step": 0, "default": 14}} |
| tv_exp_vhf | exp_vhf, Vertical Horizontal Filter | 技术 | Vertical Horizontal Filter | scripts/tv_expand.py::exp_vhf | {"n": {"min": 28, "max": 28, "step": 0, "default": 28}} |
| tv_exp_gapo | exp_gapo, Gopalakrishnan Range Index | 技术 | Gopalakrishnan Range Index | scripts/tv_expand.py::exp_gapo | {"n": {"min": 5, "max": 5, "step": 0, "default": 5}} |
| tv_exp_mgm | exp_mgm, Moving Geometric Mean | 量价 | Moving Geometric Mean | scripts/tv_expand.py::exp_mgm | {"n": {"min": 14, "max": 14, "step": 0, "default": 14}} |
| tv_exp_rms | exp_rms, Moving Quadratic Mean (RMS) | 技术 | Moving Quadratic Mean (RMS) | scripts/tv_expand.py::exp_rms | {"n": {"min": 14, "max": 14, "step": 0, "default": 14}} |
| tv_exp_rwi | exp_rwi, Random Walk Index (hi-lo) | 技术 | Random Walk Index (hi-lo) | scripts/tv_expand.py::exp_rwi | {"n": {"min": 14, "max": 14, "step": 0, "default": 14}} |
| tv_exp_dwma | exp_dwma, Double Weighted MA | 技术 | Double Weighted MA | scripts/tv_expand.py::exp_dwma | {"n": {"min": 10, "max": 10, "step": 0, "default": 10}} |
| tv_exp_lma | exp_lma, Leo Moving Average | 技术 | Leo Moving Average | scripts/tv_expand.py::exp_lma | {"n": {"min": 14, "max": 14, "step": 0, "default": 14}} |
| tv_exp_median | exp_median, Moving Median | 技术 | Moving Median | scripts/tv_expand.py::exp_median | {"n": {"min": 14, "max": 14, "step": 0, "default": 14}} |
| tv_exp_tma | exp_tma, Triangular MA | 技术 | Triangular MA | scripts/tv_expand.py::exp_tma | {"n": {"min": 20, "max": 20, "step": 0, "default": 20}} |
| tv_exp_disparity | exp_disparity, Disparity Index | 技术 | Disparity Index | scripts/tv_expand.py::exp_disparity | {"n": {"min": 14, "max": 14, "step": 0, "default": 14}} |
| tv_exp_ac | exp_ac, Accelerator Oscillator | 技术 | Accelerator Oscillator | scripts/tv_expand.py::exp_ac | {"fast": {"min": 5, "max": 5, "step": 0, "default": 5}, "slow": {"min": 34, "max |
| tv_exp_trd | exp_trd, True Range Double | 技术 | True Range Double | scripts/tv_expand.py::exp_trd | {} |
| tv_exp_ahma | exp_ahma, Ahrens Moving Average | 技术 | Ahrens Moving Average | scripts/tv_expand.py::exp_ahma | {"n": {"min": 9, "max": 9, "step": 0, "default": 9}} |
| tv_exp_madb | exp_madb, Mean Absolute Deviation Bands | 波动 | Mean Absolute Deviation Bands | scripts/tv_expand.py::exp_madb | {"n": {"min": 20, "max": 20, "step": 0, "default": 20}, "mult": {"min": 2.0, "ma |
| tv_exp_distwma | exp_distwma, Distance Weighted MA | 技术 | Distance Weighted MA | scripts/tv_expand.py::exp_distwma | {"n": {"min": 14, "max": 14, "step": 0, "default": 14}} |
| tv_exp_cma | exp_cma, Corrected MA | 技术 | Corrected MA | scripts/tv_expand.py::exp_cma | {"n": {"min": 35, "max": 35, "step": 0, "default": 35}} |
| tv_exp_fwma | exp_fwma, Fibonacci Weighted MA | 动量 | Fibonacci Weighted MA | scripts/tv_expand.py::exp_fwma | {"n": {"min": 14, "max": 14, "step": 0, "default": 14}} |
| tv_exp_swma_s | exp_swma_s, Sine Weighted MA | 技术 | Sine Weighted MA | scripts/tv_expand.py::exp_swma_s | {"n": {"min": 14, "max": 14, "step": 0, "default": 14}} |
| tv_exp_sewma | exp_sewma, Self Weighted MA | 技术 | Self Weighted MA | scripts/tv_expand.py::exp_sewma | {"n": {"min": 14, "max": 14, "step": 0, "default": 14}} |
| tv_exp_mhlma | exp_mhlma, Middle High Low MA | 技术 | Middle High Low MA | scripts/tv_expand.py::exp_mhlma | {"n": {"min": 14, "max": 14, "step": 0, "default": 14}, "rng": {"min": 10, "max" |
| tv_exp_hema | exp_hema, Holt EMA | 技术 | Holt EMA | scripts/tv_expand.py::exp_hema | {"n": {"min": 20, "max": 20, "step": 0, "default": 20}} |
| tv_exp_mhm | exp_mhm, Moving Harmonic Mean | 技术 | Moving Harmonic Mean | scripts/tv_expand.py::exp_mhm | {"n": {"min": 14, "max": 14, "step": 0, "default": 14}} |
| tv_exp_trimean | exp_trimean, Trimean | 技术 | Trimean | scripts/tv_expand.py::exp_trimean | {"n": {"min": 14, "max": 14, "step": 0, "default": 14}} |
| tv_exp_pema | exp_pema, Pentuple EMA | 技术 | Pentuple EMA | scripts/tv_expand.py::exp_pema | {"n": {"min": 20, "max": 20, "step": 0, "default": 20}} |
| tv_exp_qma | exp_qma, Quick MA | 技术 | Quick MA | scripts/tv_expand.py::exp_qma | {"n": {"min": 14, "max": 14, "step": 0, "default": 14}} |
| tv_exp_zlema | exp_zlema, Zero Lag EMA | 技术 | Zero Lag EMA | scripts/tv_expand.py::exp_zlema | {"n": {"min": 14, "max": 14, "step": 0, "default": 14}} |
| tv_exp_spma15 | exp_spma15, Spencer 15-Point MA | 技术 | Spencer 15-Point MA | scripts/tv_expand.py::exp_spma15 | {"n": {"min": 15, "max": 15, "step": 0, "default": 15}} |
| tv_exp_dosc | exp_dosc, Derivative Oscillator | 技术 | Derivative Oscillator | scripts/tv_expand.py::exp_dosc | {"n": {"min": 14, "max": 14, "step": 0, "default": 14}} |
| tv_exp_didi | exp_didi, Didi Index | 技术 | Didi Index | scripts/tv_expand.py::exp_didi | {} |
| tv_exp_inertia | exp_inertia, Dorsey Inertia | 技术 | Dorsey Inertia | scripts/tv_expand.py::exp_inertia | {} |
| tv_exp_tii | exp_tii, Trend Intensity Index | 技术 | Trend Intensity Index | scripts/tv_expand.py::exp_tii | {} |
| tv_exp_tdi | exp_tdi, Trend Detection Index | 技术 | Trend Detection Index | scripts/tv_expand.py::exp_tdi | {"n": {"min": 20, "max": 20, "step": 0, "default": 20}} |
| tv_exp_tpi | exp_tpi, Total Power Indicator | 技术 | Total Power Indicator | scripts/tv_expand.py::exp_tpi | {} |
| tv_exp_rrsi | exp_rrsi, Rapid RSI | 动量 | Rapid RSI | scripts/tv_expand.py::exp_rrsi | {"n": {"min": 14, "max": 14, "step": 0, "default": 14}} |
| tv_exp_rmi | exp_rmi, Relative Momentum Index | 动量 | Relative Momentum Index | scripts/tv_expand.py::exp_rmi | {"n": {"min": 14, "max": 14, "step": 0, "default": 14}} |
| tv_exp_sroc | exp_sroc, Smoothed Rate of Change | 技术 | Smoothed Rate of Change | scripts/tv_expand.py::exp_sroc | {} |
| tv_exp_rosc | exp_rosc, Regression Oscillator | 技术 | Regression Oscillator | scripts/tv_expand.py::exp_rosc | {"n": {"min": 63, "max": 63, "step": 0, "default": 63}} |
| tv_exp_repulse | exp_repulse, Repulse | 技术 | Repulse | scripts/tv_expand.py::exp_repulse | {} |
| tv_exp_stiff | exp_stiff, Stiffness Indicator | 技术 | Stiffness Indicator | scripts/tv_expand.py::exp_stiff | {} |
| tv_exp_tscore | exp_tscore, Trendscore | 技术 | Trendscore | scripts/tv_expand.py::exp_tscore | {} |
| tv_exp_rocket | exp_rocket, Rocket RSI | 动量 | Rocket RSI | scripts/tv_expand.py::exp_rocket | {"n": {"min": 10, "max": 10, "step": 0, "default": 10}, "smooth": {"min": 8, "ma |
| tv_exp_pwma | exp_pwma, Parabolic WMA | 技术 | Parabolic WMA | scripts/tv_expand.py::exp_pwma | {"n": {"min": 14, "max": 14, "step": 0, "default": 14}, "power": {"min": 2, "max |
| tv_exp_idwma | exp_idwma, Inverse Distance WMA | 技术 | Inverse Distance WMA | scripts/tv_expand.py::exp_idwma | {"n": {"min": 14, "max": 14, "step": 0, "default": 14}} |
| tv_exp_wmma | exp_wmma, Wilder Modified MA | 技术 | Wilder Modified MA | scripts/tv_expand.py::exp_wmma | {"n": {"min": 14, "max": 14, "step": 0, "default": 14}} |
| tv_exp_shmma | exp_shmma, Sharp Modified MA | 技术 | Sharp Modified MA | scripts/tv_expand.py::exp_shmma | {"n": {"min": 14, "max": 14, "step": 0, "default": 14}} |
| tv_exp_hwma | exp_hwma, Henderson WMA | 技术 | Henderson WMA | scripts/tv_expand.py::exp_hwma | {"n": {"min": 7, "max": 7, "step": 0, "default": 7}} |
| tv_exp_mcginley | exp_mcginley, McGinley Dynamic | 技术 | McGinley Dynamic | scripts/tv_expand.py::exp_mcginley | {"n": {"min": 14, "max": 14, "step": 0, "default": 14}} |
| tv_exp_regema | exp_regema, Regularized EMA | 技术 | Regularized EMA | scripts/tv_expand.py::exp_regema | {"n": {"min": 14, "max": 14, "step": 0, "default": 14}} |
| tv_exp_pvo | exp_pvo, Percentage Volume Oscillator | 量价 | Percentage Volume Oscillator | scripts/tv_expand.py::exp_pvo | {} |
| tv_exp_cog | exp_cog, Center of Gravity Oscillator | 技术 | Center of Gravity Oscillator | scripts/tv_expand.py::exp_cog | {"n": {"min": 10, "max": 10, "step": 0, "default": 10}} |
| tv_exp_rmta | exp_rmta, Recursive Moving Trend Average | 动量 | Recursive Moving Trend Average | scripts/tv_expand.py::exp_rmta | {"n": {"min": 14, "max": 14, "step": 0, "default": 14}} |
| tv_exp_asi | exp_asi, Accumulative Swing Index | 技术 | Accumulative Swing Index | scripts/tv_expand.py::exp_asi | {} |
| tv_exp_arsi | exp_arsi, Asymmetrical RSI | 动量 | Asymmetrical RSI | scripts/tv_expand.py::exp_arsi | {"n": {"min": 14, "max": 14, "step": 0, "default": 14}} |
| tv_exp_dmidyn | exp_dmidyn, Dynamic Momentum Index | 动量 | Dynamic Momentum Index | scripts/tv_expand.py::exp_dmidyn | {} |
| tv_exp_ergodic | exp_ergodic, Ergodic Oscillator | 技术 | Ergodic Oscillator | scripts/tv_expand.py::exp_ergodic | {} |
| tv_exp_imi | exp_imi, Intraday Momentum Index | 动量 | Intraday Momentum Index | scripts/tv_expand.py::exp_imi | {"n": {"min": 14, "max": 14, "step": 0, "default": 14}} |
| tv_exp_pmo | exp_pmo, Price Momentum Oscillator | 动量 | Price Momentum Oscillator | scripts/tv_expand.py::exp_pmo | {} |
| tv_exp_smi | exp_smi, Stochastic Momentum Index | 动量 | Stochastic Momentum Index | scripts/tv_expand.py::exp_smi | {} |
| tv_exp_vmacd | exp_vmacd, V-MACD | 动量 | V-MACD | scripts/tv_expand.py::exp_vmacd | {} |
| tv_exp_vwmacd | exp_vwmacd, VW-MACD | 动量 | VW-MACD | scripts/tv_expand.py::exp_vwmacd | {} |
| tv_exp_rss | exp_rss, Relative Spread Strength | 技术 | Relative Spread Strength | scripts/tv_expand.py::exp_rss | {} |
| tv_exp_kband | exp_kband, Kirshenbaum Bands (band posit | 波动 | Kirshenbaum Bands (band position) | scripts/tv_expand.py::exp_kband | {"n": {"min": 30, "max": 30, "step": 0, "default": 30}, "reg": {"min": 20, "max" |
| tv_exp_machan | exp_machan, Moving Average Channel (posi | 技术 | Moving Average Channel (position) | scripts/tv_expand.py::exp_machan | {"n": {"min": 20, "max": 20, "step": 0, "default": 20}} |
| tv_exp_starc | exp_starc, STARC Bands (band position) | 波动 | STARC Bands (band position) | scripts/tv_expand.py::exp_starc | {"n": {"min": 6, "max": 6, "step": 0, "default": 6}, "mult": {"min": 1.33, "max" |
| tv_exp_ao | exp_ao, Awesome Oscillator | 技术 | Awesome Oscillator | scripts/tv_expand.py::exp_ao | {"fast": {"min": 5, "max": 5, "step": 0, "default": 5}, "slow": {"min": 34, "max |
| tv_exp_cmo | exp_cmo, Chande Momentum Oscillator | 动量 | Chande Momentum Oscillator | scripts/tv_expand.py::exp_cmo | {"n": {"min": 9, "max": 9, "step": 0, "default": 9}} |
| tv_exp_coppock | exp_coppock, Coppock Curve | 动量 | Coppock Curve | scripts/tv_expand.py::exp_coppock | {"n": {"min": 10, "max": 10, "step": 0, "default": 10}, "long": {"min": 14, "max |
| tv_exp_demarker | exp_demarker, DeMarker | 技术 | DeMarker | scripts/tv_expand.py::exp_demarker | {"n": {"min": 14, "max": 14, "step": 0, "default": 14}} |
| tv_exp_kri | exp_kri, Kairi Relative Index | 技术 | Kairi Relative Index | scripts/tv_expand.py::exp_kri | {"n": {"min": 14, "max": 14, "step": 0, "default": 14}} |
| tv_exp_dema | exp_dema, Double EMA | 技术 | Double EMA | scripts/tv_expand.py::exp_dema | {"n": {"min": 14, "max": 14, "step": 0, "default": 14}} |
| tv_exp_lwma | exp_lwma, Linear Weighted MA | 技术 | Linear Weighted MA | scripts/tv_expand.py::exp_lwma | {"n": {"min": 14, "max": 14, "step": 0, "default": 14}} |
| tv_exp_qema | exp_qema, Quadruple EMA | 技术 | Quadruple EMA | scripts/tv_expand.py::exp_qema | {"n": {"min": 20, "max": 20, "step": 0, "default": 20}} |
| tv_exp_spma21 | exp_spma21, Spencer 21-Point MA | 技术 | Spencer 21-Point MA | scripts/tv_expand.py::exp_spma21 | {} |
| tv_exp_t3 | exp_t3, T3 Moving Average | 技术 | T3 Moving Average | scripts/tv_expand.py::exp_t3 | {"n": {"min": 5, "max": 5, "step": 0, "default": 5}, "factor": {"min": 0.7, "max |
| tv_exp_mnma | exp_mnma, McNicholl Moving Average | 技术 | McNicholl Moving Average | scripts/tv_expand.py::exp_mnma | {"n": {"min": 20, "max": 20, "step": 0, "default": 20}} |
| tv_exp_mhma | exp_mhma, Multiple Hull MA (1st) | 技术 | Multiple Hull MA (1st) | scripts/tv_expand.py::exp_mhma | {"n": {"min": 20, "max": 20, "step": 0, "default": 20}} |
| tv_exp_rmf | exp_rmf, Recursive Median Filter | 动量 | Recursive Median Filter | scripts/tv_expand.py::exp_rmf | {"median_n": {"min": 5, "max": 5, "step": 0, "default": 5}, "lowpass": {"min": 1 |
| tv_exp_gf | exp_gf, Gaussian Filter | 技术 | Gaussian Filter | scripts/tv_expand.py::exp_gf | {"n": {"min": 14, "max": 14, "step": 0, "default": 14}, "poles": {"min": 4, "max |
| tv_exp_evwma | exp_evwma, Elastic Volume Weighted MA | 量价 | Elastic Volume Weighted MA | scripts/tv_expand.py::exp_evwma | {"n": {"min": 14, "max": 14, "step": 0, "default": 14}} |
| tv_exp_vidya | exp_vidya, VIDYA | 技术 | VIDYA | scripts/tv_expand.py::exp_vidya | {"n": {"min": 14, "max": 14, "step": 0, "default": 14}} |
| tv_exp_essf | exp_essf, Ehlers Super Smoother Filter | 技术 | Ehlers Super Smoother Filter | scripts/tv_expand.py::exp_essf | {"n": {"min": 15, "max": 15, "step": 0, "default": 15}, "poles": {"min": 2, "max |
| tv_exp_firf | exp_firf, FIR Filter | 技术 | FIR Filter | scripts/tv_expand.py::exp_firf | {} |
| tv_exp_edcf | exp_edcf, Ehlers Distance Coefficient Fi | 技术 | Ehlers Distance Coefficient Filter | scripts/tv_expand.py::exp_edcf | {"n": {"min": 14, "max": 14, "step": 0, "default": 14}} |
| tv_exp_gator | exp_gator, Gator Oscillator (upper) | 技术 | Gator Oscillator (upper) | scripts/tv_expand.py::exp_gator | {} |
| tv_exp_rvi | exp_rvi, Relative Volatility Index | 波动 | Relative Volatility Index | scripts/tv_expand.py::exp_rvi | {} |
| tv_exp_rsi_pc | exp_rsi_pc, RSI (pinecoders) | 动量 | RSI (pinecoders) | scripts/tv_expand.py::exp_rsi_pc | {"n": {"min": 14, "max": 14, "step": 0, "default": 14}} |
| tv_exp_scrsi | exp_scrsi, Stochastic Connors RSI (K) | 动量 | Stochastic Connors RSI (K) | scripts/tv_expand.py::exp_scrsi | {} |
| tv_exp_tlmo | exp_tlmo, Tick Line Momentum Oscillator | 动量 | Tick Line Momentum Oscillator | scripts/tv_expand.py::exp_tlmo | {} |
| tv_exp_tcf | exp_tcf, Trend Continuation Factor (+TCF | 技术 | Trend Continuation Factor (+TCF) | scripts/tv_expand.py::exp_tcf | {"n": {"min": 35, "max": 35, "step": 0, "default": 35}} |
| tv_exp_ttf | exp_ttf, Trend Trigger Factor | 技术 | Trend Trigger Factor | scripts/tv_expand.py::exp_ttf | {"n": {"min": 15, "max": 15, "step": 0, "default": 15}} |
| tv_exp_pci | exp_pci, Phase Change Index | 技术 | Phase Change Index | scripts/tv_expand.py::exp_pci | {"n": {"min": 35, "max": 35, "step": 0, "default": 35}} |
| tv_exp_ravi | exp_ravi, RAVI | 技术 | RAVI | scripts/tv_expand.py::exp_ravi | {"fast": {"min": 7, "max": 7, "step": 0, "default": 7}, "slow": {"min": 65, "max |
| tv_exp_nrvi | exp_nrvi, Normalized Relative Vigor Inde | 技术 | Normalized Relative Vigor Index | scripts/tv_expand.py::exp_nrvi | {"n": {"min": 10, "max": 10, "step": 0, "default": 10}} |
| tv_exp_psk | exp_psk, Pring Special K | 技术 | Pring Special K | scripts/tv_expand.py::exp_psk | {} |
| tv_exp_pvol | exp_pvol, % Volume | 量价 | % Volume | scripts/tv_expand.py::exp_pvol | {"n": {"min": 21, "max": 21, "step": 0, "default": 21}} |
| tv_exp_accdist | exp_accdist, Accumulation/Distribution L | 技术 | Accumulation/Distribution Line | scripts/tv_expand.py::exp_accdist | {} |
| tv_exp_mom_pc | exp_mom_pc, Momentum (research) | 动量 | Momentum (research) | scripts/tv_expand.py::exp_mom_pc | {"n": {"min": 7, "max": 7, "step": 0, "default": 7}} |
| tv_exp_roc_pc | exp_roc_pc, Rate of Change (research) | 技术 | Rate of Change (research) | scripts/tv_expand.py::exp_roc_pc | {"n": {"min": 7, "max": 7, "step": 0, "default": 7}} |
| tv_exp_prank_shim | exp_prank_shim, Percentrank shim (resear | 技术 | Percentrank shim (research) | scripts/tv_expand.py::exp_prank_shim | {"n": {"min": 14, "max": 14, "step": 0, "default": 14}} |
| tv_exp_nrtr | exp_nrtr, Nick Rypock Trailing Reverse | 技术 | Nick Rypock Trailing Reverse | scripts/tv_expand.py::exp_nrtr | {"pct": {"min": 2.0, "max": 2.0, "step": 0, "default": 2.0}} |
| tv_exp_decycler | exp_decycler, Ehlers Decycler Oscillator | 技术 | Ehlers Decycler Oscillator | scripts/tv_expand.py::exp_decycler | {"hp_period": {"min": 125, "max": 125, "step": 0, "default": 125}, "k": {"min":  |
| tv_exp_roofing | exp_roofing, Ehlers Roofing Filter | 技术 | Ehlers Roofing Filter | scripts/tv_expand.py::exp_roofing | {"hp_len": {"min": 48, "max": 48, "step": 0, "default": 48}, "ssf_len": {"min":  |
| tv_exp_cyber | exp_cyber, Ehlers Cyber Cycle | 技术 | Ehlers Cyber Cycle | scripts/tv_expand.py::exp_cyber | {"n": {"min": 14, "max": 14, "step": 0, "default": 14}, "alpha": {"min": 0.7, "m |
| tv_exp_eli | exp_eli, Ehlers Leading Indicator | 技术 | Ehlers Leading Indicator | scripts/tv_expand.py::exp_eli | {"a1": {"min": 0.25, "max": 0.25, "step": 0, "default": 0.25}, "a2": {"min": 0.3 |
| tv_exp_edsma | exp_edsma, Ehlers Deviation-Scaled MA | 技术 | Ehlers Deviation-Scaled MA | scripts/tv_expand.py::exp_edsma | {"n": {"min": 40, "max": 40, "step": 0, "default": 40}, "ssf_len": {"min": 20, " |
| tv_exp_estoch | exp_estoch, Ehlers Stochastic | 动量 | Ehlers Stochastic | scripts/tv_expand.py::exp_estoch | {} |
| tv_exp_escc | exp_escc, Ehlers Stochastic Cyber Cycle | 动量 | Ehlers Stochastic Cyber Cycle | scripts/tv_expand.py::exp_escc | {} |
| tv_exp_espf | exp_espf, Ehlers Super Passband Filter | 波动 | Ehlers Super Passband Filter | scripts/tv_expand.py::exp_espf | {"fast": {"min": 40, "max": 40, "step": 0, "default": 40}, "slow": {"min": 60, " |
| tv_exp_tdld | exp_tdld, Ehlers Triple Delay-Line Detre | 技术 | Ehlers Triple Delay-Line Detrender | scripts/tv_expand.py::exp_tdld | {} |
| tv_exp_bf | exp_bf, Butterworth Filter | 技术 | Butterworth Filter | scripts/tv_expand.py::exp_bf | {"n": {"min": 14, "max": 14, "step": 0, "default": 14}, "poles": {"min": 2, "max |
| tv_exp_hampel | exp_hampel, Hampel Filter | 技术 | Hampel Filter | scripts/tv_expand.py::exp_hampel | {"n": {"min": 14, "max": 14, "step": 0, "default": 14}, "scale": {"min": 3.0, "m |
| tv_exp_fswma | exp_fswma, Farey Sequence WMA (order5) | 技术 | Farey Sequence WMA (order5) | scripts/tv_expand.py::exp_fswma | {} |
| tv_exp_arsima | exp_arsima, Adaptive RSI MA | 动量 | Adaptive RSI MA | scripts/tv_expand.py::exp_arsima | {"n": {"min": 14, "max": 14, "step": 0, "default": 14}} |
| tv_exp_bama | exp_bama, Bryant Adaptive MA | 技术 | Bryant Adaptive MA | scripts/tv_expand.py::exp_bama | {"n": {"min": 14, "max": 14, "step": 0, "default": 14}} |
| tv_exp_frama | exp_frama, Fractal Adaptive MA | 技术 | Fractal Adaptive MA | scripts/tv_expand.py::exp_frama | {"n": {"min": 14, "max": 14, "step": 0, "default": 14}} |
| tv_exp_aama | exp_aama, Apirine Adaptive MA | 技术 | Apirine Adaptive MA | scripts/tv_expand.py::exp_aama | {"n": {"min": 14, "max": 14, "step": 0, "default": 14}} |
| tv_exp_aema | exp_aema, Apirine Adaptive EMA | 技术 | Apirine Adaptive EMA | scripts/tv_expand.py::exp_aema | {"n": {"min": 10, "max": 10, "step": 0, "default": 10}, "hl": {"min": 10, "max": |
| tv_exp_laguerre | exp_laguerre, Laguerre Filter | 技术 | Laguerre Filter | scripts/tv_expand.py::exp_laguerre | {"alpha": {"min": 0.7, "max": 0.7, "step": 0, "default": 0.7}} |
| tv_exp_iirf | exp_iirf, IIR Filter | 技术 | IIR Filter | scripts/tv_expand.py::exp_iirf | {"n": {"min": 14, "max": 14, "step": 0, "default": 14}} |
| tv_exp_rmf_osc | exp_rmf_osc, Recursive Median Filter (mo | 动量 | Recursive Median Filter (movings 版) | scripts/tv_expand.py::exp_rmf_osc | {} |
| tv_exp_fosc | exp_fosc, Forecast Oscillator | 技术 | Forecast Oscillator | scripts/tv_expand.py::exp_fosc | {"n": {"min": 14, "max": 14, "step": 0, "default": 14}} |
| tv_exp_dcf2 | exp_dcf2, Distance Coefficient Filter (m | 技术 | Distance Coefficient Filter (movings 版) | scripts/tv_expand.py::exp_dcf2 | {"n": {"min": 14, "max": 14, "step": 0, "default": 14}} |
| tv_exp_lrsi | exp_lrsi, Laguerre RSI | 动量 | Laguerre RSI | scripts/tv_expand.py::exp_lrsi | {"alpha": {"min": 0.7, "max": 0.7, "step": 0, "default": 0.7}} |
| tv_exp_sarsi | exp_sarsi, Self-Adjusting RSI (SMA 平滑) | 动量 | Self-Adjusting RSI (SMA 平滑) | scripts/tv_expand.py::exp_sarsi | {"n": {"min": 14, "max": 14, "step": 0, "default": 14}, "smooth": {"min": 21, "m |
| tv_exp_rainbow | exp_rainbow, Rainbow Oscillator | 技术 | Rainbow Oscillator | scripts/tv_expand.py::exp_rainbow | {"n": {"min": 2, "max": 2, "step": 0, "default": 2}, "hi": {"min": 10, "max": 10 |
| tv_exp_efdso | exp_efdso, Ehlers Fisherized Deviation-S | 动量 | Ehlers Fisherized Deviation-Scaled Oscillator | scripts/tv_expand.py::exp_efdso | {} |
| tv_exp_oef | exp_oef, Ehlers Optimum Elliptic Filter | 技术 | Ehlers Optimum Elliptic Filter | scripts/tv_expand.py::exp_oef | {} |
| tv_exp_moef | exp_moef, Ehlers Modified Optimum Ellipt | 技术 | Ehlers Modified Optimum Elliptic Filter | scripts/tv_expand.py::exp_moef | {} |
| tv_exp_jma | exp_jma, Jurik Moving Average | 技术 | Jurik Moving Average | scripts/tv_expand.py::exp_jma | {"n": {"min": 7, "max": 7, "step": 0, "default": 7}, "phase": {"min": 50, "max": |
| tv_exp_rmo | exp_rmo, Recursive Median Oscillator | 动量 | Recursive Median Oscillator | scripts/tv_expand.py::exp_rmo | {} |
| tv_exp_ath_drop | exp_ath_drop, All-Time High % Drop | 技术 | All-Time High % Drop | scripts/tv_expand.py::exp_ath_drop | {} |
| tv_exp_ath_days | exp_ath_days, All-Time High Days | 技术 | All-Time High Days | scripts/tv_expand.py::exp_ath_days | {} |
| tv_exp_ytd | exp_ytd, YTD % Return | 技术 | YTD % Return | scripts/tv_expand.py::exp_ytd | {} |
| tv_exp_rsx | exp_rsx, Jurik RSX | 技术 | Jurik RSX | scripts/tv_expand.py::exp_rsx | {"n": {"min": 14, "max": 14, "step": 0, "default": 14}} |
| tv_exp_jurik_rsx | exp_jurik_rsx, Jurik RSX (jurik_rsx.pine | 技术 | Jurik RSX (jurik_rsx.pine, 与 rsx 同内容) | scripts/tv_expand.py::exp_jurik_rsx | {"n": {"min": 14, "max": 14, "step": 0, "default": 14}} |
| tv_exp_lrsi_fe | exp_lrsi_fe, Laguerre RSI (self-adjustin | 动量 | Laguerre RSI (self-adjusting alpha, fractals energ | scripts/tv_expand.py::exp_lrsi_fe | {} |
| tv_exp_mesa | exp_mesa, Ehlers MESA Adaptive MA (MAMA) | 技术 | Ehlers MESA Adaptive MA (MAMA) | scripts/tv_expand.py::exp_mesa | {"fast": {"min": 0.5, "max": 0.5, "step": 0, "default": 0.5}, "slow": {"min": 0. |
| tv_exp_esam | exp_esam, Ehlers Smoothed Adaptive Momen | 动量 | Ehlers Smoothed Adaptive Momentum | scripts/tv_expand.py::exp_esam | {"n": {"min": 8, "max": 8, "step": 0, "default": 8}, "alpha": {"min": 0.7, "max" |
| tv_exp_halftrend | exp_halftrend, HalfTrend (ht) | 技术 | HalfTrend (ht) | scripts/tv_expand.py::exp_halftrend | {"amplitude": {"min": 2, "max": 2, "step": 0, "default": 2}, "dev_mult": {"min": |

## std_* 基础因子（110）

| id | aliases | units | panel_column | definition |
|---|---|---|---|---|
| std_open | open | 元 | open | 复权开盘价 |
| std_high | high | 元 | high | 复权最高价 |
| std_low | low | 元 | low | 复权最低价 |
| std_close | close | 元 | close | 复权收盘价（= kline_daily close × ex_factor） |
| std_volume | volume | 股 | volume | 成交量 |
| std_amount | amount | 元 | amount | 成交额 |
| std_raw_close | raw_close | 元 | raw_close | 原始收盘价 |
| std_raw_high | raw_high | 元 | raw_high | 原始最高价 |
| std_raw_low | raw_low | 元 | raw_low | 原始最低价 |
| std_turnover_rate | turnover_rate | % | turnover_rate | 换手率 |
| std_consecutive_limit_ups | consecutive_limit_ups | 次日 | consecutive_limit_ups | 连续涨停天数 |
| std_consecutive_limit_downs | consecutive_limit_downs | 次日 | consecutive_limit_downs | 连续跌停天数 |
| std_quote_ts | quote_ts | ms | quote_ts | 行情时间戳 |
| std_mkt_ret_1d | mkt_ret_1d | 比例 | mkt_ret_1d | 全市场等权均价日收益 |
| std_prev_close | prev_close | 元 | prev_close | 前收盘（复权口径） |
| std_ma5 | ma5 | 无量纲 | ma5 | 基础技术因子 ma5 |
| std_ma10 | ma10 | 无量纲 | ma10 | 基础技术因子 ma10 |
| std_ma20 | ma20 | 无量纲 | ma20 | 基础技术因子 ma20 |
| std_ma30 | ma30 | 无量纲 | ma30 | 基础技术因子 ma30 |
| std_ma60 | ma60 | 无量纲 | ma60 | 基础技术因子 ma60 |
| std_ema5 | ema5 | 无量纲 | ema5 | 基础技术因子 ema5 |
| std_ema10 | ema10 | 无量纲 | ema10 | 基础技术因子 ema10 |
| std_ema20 | ema20 | 无量纲 | ema20 | 基础技术因子 ema20 |
| std_ema30 | ema30 | 无量纲 | ema30 | 基础技术因子 ema30 |
| std_ema60 | ema60 | 无量纲 | ema60 | 基础技术因子 ema60 |
| std_vol_ma5 | vol_ma5 | 无量纲 | vol_ma5 | 基础技术因子 vol_ma5 |
| std_vol_ma10 | vol_ma10 | 无量纲 | vol_ma10 | 基础技术因子 vol_ma10 |
| std_high_60d | high_60d | 无量纲 | high_60d | 基础技术因子 high_60d |
| std_low_60d | low_60d | 无量纲 | low_60d | 基础技术因子 low_60d |
| std_macd_dif | macd_dif | 无量纲 | macd_dif | 基础技术因子 macd_dif |
| std_boll_upper | boll_upper | 无量纲 | boll_upper | 基础技术因子 boll_upper |
| std_boll_lower | boll_lower | 无量纲 | boll_lower | 基础技术因子 boll_lower |
| std_macd_dea | macd_dea | 无量纲 | macd_dea | 基础技术因子 macd_dea |
| std_macd_hist | macd_hist | 无量纲 | macd_hist | 基础技术因子 macd_hist |
| std_kdj_k | kdj_k | 无量纲 | kdj_k | 基础技术因子 kdj_k |
| std_kdj_d | kdj_d | 无量纲 | kdj_d | 基础技术因子 kdj_d |
| std_kdj_j | kdj_j | 无量纲 | kdj_j | 基础技术因子 kdj_j |
| std_atr_14 | atr_14 | 无量纲 | atr_14 | 基础技术因子 atr_14 |
| std_vol_ratio_5d | vol_ratio_5d | 无量纲 | vol_ratio_5d | 基础技术因子 vol_ratio_5d |
| std_momentum_5d | momentum_5d | 无量纲 | momentum_5d | 基础技术因子 momentum_5d |
| std_momentum_10d | momentum_10d | 无量纲 | momentum_10d | 基础技术因子 momentum_10d |
| std_momentum_20d | momentum_20d | 无量纲 | momentum_20d | 基础技术因子 momentum_20d |
| std_momentum_30d | momentum_30d | 无量纲 | momentum_30d | 基础技术因子 momentum_30d |
| std_momentum_60d | momentum_60d | 无量纲 | momentum_60d | 基础技术因子 momentum_60d |
| std_change_pct | change_pct | 比例 | change_pct | 日涨跌幅（小数，0.05=5%；= close/prev_close-1） |
| std_change_amount | change_amount | 无量纲 | change_amount | 基础技术因子 change_amount |
| std_amplitude | amplitude | 比例 | amplitude | 振幅（小数；= (high-low)/prev_close） |
| std_annual_vol_20d | annual_vol_20d | 无量纲 | annual_vol_20d | 基础技术因子 annual_vol_20d |
| std_rsi_6 | rsi_6 | 无量纲 | rsi_6 | 基础技术因子 rsi_6 |
| std_rsi_14 | rsi_14 | 无量纲 | rsi_14 | 基础技术因子 rsi_14 |
| std_rsi_24 | rsi_24 | 无量纲 | rsi_24 | 基础技术因子 rsi_24 |
| std_debt_ratio_latest | debt_ratio_latest | 无量纲 | debt_ratio_latest | 基础技术因子 debt_ratio_latest |
| std_gross_margin_latest | gross_margin_latest | 无量纲 | gross_margin_latest | 基础技术因子 gross_margin_latest |
| std_net_income_yoy_latest | net_income_yoy_latest | 无量纲 | net_income_yoy_latest | 基础技术因子 net_income_yoy_latest |
| std_net_margin_latest | net_margin_latest | 无量纲 | net_margin_latest | 基础技术因子 net_margin_latest |
| std_pb_latest | pb_latest | 无量纲 | pb_latest | 基础技术因子 pb_latest |
| std_revenue_yoy_latest | revenue_yoy_latest | 无量纲 | revenue_yoy_latest | 基础技术因子 revenue_yoy_latest |
| std_roe_latest | roe_latest | 无量纲 | roe_latest | 基础技术因子 roe_latest |
| std_amihud_20d | amihud_20d | 无量纲 | amihud_20d | 基础技术因子 amihud_20d |
| std_amount_mean_20d | amount_mean_20d | 无量纲 | amount_mean_20d | 基础技术因子 amount_mean_20d |
| std_amount_ratio_5d | amount_ratio_5d | 无量纲 | amount_ratio_5d | 基础技术因子 amount_ratio_5d |
| std_amplitude_trend_20_60 | amplitude_trend_20_60 | 无量纲 | amplitude_trend_20_60 | 基础技术因子 amplitude_trend_20_60 |
| std_atr_pct | atr_pct | 无量纲 | atr_pct | 基础技术因子 atr_pct |
| std_boll_position | boll_position | 无量纲 | boll_position | 基础技术因子 boll_position |
| std_boll_width | boll_width | 无量纲 | boll_width | 基础技术因子 boll_width |
| std_close_position | close_position | 无量纲 | close_position | 基础技术因子 close_position |
| std_distance_from_low_60d | distance_from_low_60d | 无量纲 | distance_from_low_60d | 基础技术因子 distance_from_low_60d |
| std_distance_to_high_240d | distance_to_high_240d | 无量纲 | distance_to_high_240d | 基础技术因子 distance_to_high_240d |
| std_distance_to_high_60d | distance_to_high_60d | 无量纲 | distance_to_high_60d | 基础技术因子 distance_to_high_60d |
| std_downside_vol_20d | downside_vol_20d | 无量纲 | downside_vol_20d | 基础技术因子 downside_vol_20d |
| std_ema10_bias | ema10_bias | 无量纲 | ema10_bias | 基础技术因子 ema10_bias |
| std_ema20_bias | ema20_bias | 无量纲 | ema20_bias | 基础技术因子 ema20_bias |
| std_ema30_bias | ema30_bias | 无量纲 | ema30_bias | 基础技术因子 ema30_bias |
| std_ema5_bias | ema5_bias | 无量纲 | ema5_bias | 基础技术因子 ema5_bias |
| std_ema60_bias | ema60_bias | 无量纲 | ema60_bias | 基础技术因子 ema60_bias |
| std_gap_return | gap_return | 无量纲 | gap_return | 基础技术因子 gap_return |
| std_intraday_ret_20d | intraday_ret_20d | 无量纲 | intraday_ret_20d | 基础技术因子 intraday_ret_20d |
| std_intraday_return | intraday_return | 无量纲 | intraday_return | 基础技术因子 intraday_return |
| std_kdj_kd_diff | kdj_kd_diff | 无量纲 | kdj_kd_diff | 基础技术因子 kdj_kd_diff |
| std_limit_up_count_20d | limit_up_count_20d | 无量纲 | limit_up_count_20d | 基础技术因子 limit_up_count_20d |
| std_limit_up_count_60d | limit_up_count_60d | 无量纲 | limit_up_count_60d | 基础技术因子 limit_up_count_60d |
| std_log_amount | log_amount | log(元) | log_amount | log 成交额 |
| std_log_float_mv | log_float_mv | log(元) | log_float_mv | log 流通市值 |
| std_ma10_bias | ma10_bias | 无量纲 | ma10_bias | 基础技术因子 ma10_bias |
| std_ma20_bias | ma20_bias | 无量纲 | ma20_bias | 基础技术因子 ma20_bias |
| std_ma30_bias | ma30_bias | 无量纲 | ma30_bias | 基础技术因子 ma30_bias |
| std_ma5_bias | ma5_bias | 无量纲 | ma5_bias | 基础技术因子 ma5_bias |
| std_ma60_bias | ma60_bias | 无量纲 | ma60_bias | 基础技术因子 ma60_bias |
| std_macd_dea_pct | macd_dea_pct | 无量纲 | macd_dea_pct | 基础技术因子 macd_dea_pct |
| std_macd_dif_pct | macd_dif_pct | 无量纲 | macd_dif_pct | 基础技术因子 macd_dif_pct |
| std_macd_hist_pct | macd_hist_pct | 无量纲 | macd_hist_pct | 基础技术因子 macd_hist_pct |
| std_max_ret_20d | max_ret_20d | 无量纲 | max_ret_20d | 基础技术因子 max_ret_20d |
| std_mom_accel_20_60 | mom_accel_20_60 | 无量纲 | mom_accel_20_60 | 基础技术因子 mom_accel_20_60 |
| std_momentum_120d | momentum_120d | 无量纲 | momentum_120d | 基础技术因子 momentum_120d |
| std_obv_trend_20d | obv_trend_20d | 无量纲 | obv_trend_20d | 基础技术因子 obv_trend_20d |
| std_overnight_ret_20d | overnight_ret_20d | 无量纲 | overnight_ret_20d | 基础技术因子 overnight_ret_20d |
| std_position_240d | position_240d | 无量纲 | position_240d | 基础技术因子 position_240d |
| std_ret_skew_20d | ret_skew_20d | 无量纲 | ret_skew_20d | 基础技术因子 ret_skew_20d |
| std_rsi_14_delta_5d | rsi_14_delta_5d | 无量纲 | rsi_14_delta_5d | 基础技术因子 rsi_14_delta_5d |
| std_turnover_mean_20d | turnover_mean_20d | 无量纲 | turnover_mean_20d | 基础技术因子 turnover_mean_20d |
| std_turnover_ratio_5d | turnover_ratio_5d | 无量纲 | turnover_ratio_5d | 基础技术因子 turnover_ratio_5d |
| std_turnover_std_20d | turnover_std_20d | 无量纲 | turnover_std_20d | 基础技术因子 turnover_std_20d |
| std_turnover_z_60d | turnover_z_60d | 无量纲 | turnover_z_60d | 基础技术因子 turnover_z_60d |
| std_vwap_bias | vwap_bias | 无量纲 | vwap_bias | 基础技术因子 vwap_bias |
| std_up_days_20d | up_days_20d | 无量纲 | up_days_20d | 基础技术因子 up_days_20d |
| std_vol_price_corr_20d | vol_price_corr_20d | 无量纲 | vol_price_corr_20d | 基础技术因子 vol_price_corr_20d |
| std_vol_ratio_10d | vol_ratio_10d | 无量纲 | vol_ratio_10d | 基础技术因子 vol_ratio_10d |
| std_vol_regime_5_60 | vol_regime_5_60 | 无量纲 | vol_regime_5_60 | 基础技术因子 vol_regime_5_60 |
| std_vol_trend_5_10 | vol_trend_5_10 | 无量纲 | vol_trend_5_10 | 基础技术因子 vol_trend_5_10 |
| std_vol_trend_5_60 | vol_trend_5_60 | 无量纲 | vol_trend_5_60 | 基础技术因子 vol_trend_5_60 |
<!-- LEGACY_2010_2018_START -->

## 旧代际 2010-2018（F1）：95 个 uf_mid_* → mid_* 映射

- 旧文件：610 列 / 505 个 uf（其中 95 个 uf_mid_*）
- R16B 重建后：538 列 + factor_values_mid 101 列（同 2019+ 口径）
- 映射：uf_mid_xxx → mid_xxx（95/95 全部存在）；另新增 4 个 mid（mid_a052_tsrv, mid_489cd829, mid_quan_bp_corr, mid_quan_hfpv_corr）

| old (uf_mid_*) | new (mid_*) |
|---|---|
| uf_mid_rb_mk | mid_rb_mk |
| uf_mid_rb_ret | mid_rb_ret |
| uf_mid_a5_va10 | mid_a5_va10 |
| uf_mid_a5_r2 | mid_a5_r2 |
| uf_mid_a052_dmin5 | mid_a052_dmin5 |
| uf_mid_a052_longret | mid_a052_longret |
| uf_mid_022_delta | mid_022_delta |
| uf_mid_040_corr | mid_040_corr |
| uf_mid_709caf11 | mid_709caf11 |
| uf_mid_b660f8e5 | mid_b660f8e5 |
| uf_mid_b850fd75 | mid_b850fd75 |
| uf_mid_abshc | mid_abshc |
| uf_mid_abslc | mid_abslc |
| uf_mid_p3_55 | mid_p3_55 |
| uf_mid_p4_55 | mid_p4_55 |
| uf_mid_num137 | mid_num137 |
| uf_mid_c6984c61 | mid_c6984c61 |
| uf_mid_3f2a4f93 | mid_3f2a4f93 |
| uf_mid_21c1d760 | mid_21c1d760 |
| uf_mid_3615043f | mid_3615043f |
| uf_mid_6634eeb8 | mid_6634eeb8 |
| uf_mid_fa80feb2 | mid_fa80feb2 |
| uf_mid_sdbm_69 | mid_sdbm_69 |
| uf_mid_sdtm_69 | mid_sdtm_69 |
| uf_mid_98_s100 | mid_98_s100 |
| uf_mid_58939b52 | mid_58939b52 |
| uf_mid_abshl | mid_abshl |
| uf_mid_absco | mid_absco |
| uf_mid_144_ar | mid_144_ar |
| uf_mid_156_bin | mid_156_bin |
| uf_mid_157_rrd | mid_157_rrd |
| uf_mid_159_p1 | mid_159_p1 |
| uf_mid_159_p2 | mid_159_p2 |
| uf_mid_166_centered | mid_166_centered |
| uf_mid_166_mp | mid_166_mp |
| uf_mid_pos_hd14 | mid_pos_hd14 |
| uf_mid_pos_ld14 | mid_pos_ld14 |
| uf_mid_sum_tr14 | mid_sum_tr14 |
| uf_mid_181_ret | mid_181_ret |
| uf_mid_p1_190 | mid_p1_190 |
| uf_mid_p2_190 | mid_p2_190 |
| uf_mid_006_corr | mid_006_corr |
| uf_mid_0ab7cb7d | mid_0ab7cb7d |
| uf_mid_107128b3 | mid_107128b3 |
| uf_mid_114_part | mid_114_part |
| uf_mid_114_pd | mid_114_pd |
| uf_mid_3722c3c1 | mid_3722c3c1 |
| uf_mid_40df53e8 | mid_40df53e8 |
| uf_mid_922fb1da | mid_922fb1da |
| uf_mid_a5391fed | mid_a5391fed |
| uf_mid_a55_inner | mid_a55_inner |
| uf_mid_a90d26ef | mid_a90d26ef |
| uf_mid_b3a9f9f9 | mid_b3a9f9f9 |
| uf_mid_cd82e698 | mid_cd82e698 |
| uf_mid_db2e1336 | mid_db2e1336 |
| uf_mid_dbm_69 | mid_dbm_69 |
| uf_mid_din_69 | mid_din_69 |
| uf_mid_dtm_69 | mid_dtm_69 |
| uf_mid_efee085a | mid_efee085a |
| uf_mid_fec9eed5 | mid_fec9eed5 |
| uf_mid_quan_go_gapma | mid_quan_go_gapma |
| uf_mid_quan_lvlh2_sig | mid_quan_lvlh2_sig |
| uf_mid_quan_qgpt_rvdl | mid_quan_qgpt_rvdl |
| uf_mid_quan_str_ratio | mid_quan_str_ratio |
| uf_mid_sequ_hh60 | mid_sequ_hh60 |
| uf_mid_sequ_r120 | mid_sequ_r120 |
| uf_mid_sequ_r60 | mid_sequ_r60 |
| uf_mid_tr14 | mid_tr14 |
| uf_mid_rb_mr | mid_rb_mr |
| uf_mid_a5_r1 | mid_a5_r1 |
| uf_mid_conda_55 | mid_conda_55 |
| uf_mid_condb_55 | mid_condb_55 |
| uf_mid_var1_55 | mid_var1_55 |
| uf_mid_var2_55 | mid_var2_55 |
| uf_mid_var3_55 | mid_var3_55 |
| uf_mid_98_cond | mid_98_cond |
| uf_mid_114_den | mid_114_den |
| uf_mid_conda_137 | mid_conda_137 |
| uf_mid_condb_137 | mid_condb_137 |
| uf_mid_var1_137 | mid_var1_137 |
| uf_mid_var2_137 | mid_var2_137 |
| uf_mid_var3_137 | mid_var3_137 |
| uf_mid_154_a | mid_154_a |
| uf_mid_154_c | mid_154_c |
| uf_mid_157_lhs | mid_157_lhs |
| uf_mid_163_inner | mid_163_inner |
| uf_mid_sq_190 | mid_sq_190 |
| uf_mid_002_corr | mid_002_corr |
| uf_mid_042_den | mid_042_den |
| uf_mid_042_num | mid_042_num |
| uf_mid_a55_ri | mid_a55_ri |
| uf_mid_denom_55 | mid_denom_55 |
| uf_mid_corr_wv5 | mid_corr_wv5 |
| uf_mid_181_bcent | mid_181_bcent |
| uf_mid_042_div | mid_042_div |

<!-- LEGACY_2010_2018_END -->
