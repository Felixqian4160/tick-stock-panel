# 阻塞 / 待确认字段人工确认清单

生成时间：2026-12-26T00:36:50+08:00　来源：`hermes_bridge/TSP_FIELD_MAPPING.json`

- 总计 **214** 条：`blocked` **196**（语义不明或源缺失）、`pending` **18**（有候选但缺验证样本）
- 覆盖 16 张表；另有 **592** 条已 verified/derived，不在本清单

## 确认口径（不做的事）

本清单**不猜**。每条只给：字段名、当前判定理由、以及从真实 parquet 取到的实证（dtype / 行数 / 空值率 / 非空样本值 / 数值范围）。确认方据此判断该字段的语义与单位。

> `not_probed` 表示该表在本机没有对应 parquet 或该列不存在 —— 这本身也是信息：说明它是**声明了但没有落地**的字段。

## 按表汇总

| 表 | 条数 | blocked | pending | 有实证 |
|---|---:|---:|---:|---:|
| `factor_values_mid` | 99 | 99 | 0 | 99 |
| `factor_values` | 22 | 22 | 0 | 22 |
| `financials_income` | 15 | 13 | 2 | 15 |
| `financials_metrics` | 15 | 13 | 2 | 15 |
| `instruments` | 12 | 12 | 0 | 12 |
| `financials_balance_sheet` | 10 | 8 | 2 | 10 |
| `financials_cash_flow` | 8 | 6 | 2 | 8 |
| `adj_factor` | 6 | 5 | 1 | 6 |
| `kline_daily_enriched` | 6 | 0 | 6 | 6 |
| `yearly` | 6 | 6 | 0 | 6 |
| `ext_data/ext_gn_ths` | 4 | 4 | 0 | 4 |
| `ext_data/ext_hy_ths` | 4 | 4 | 0 | 4 |
| `financials_shares` | 3 | 1 | 2 | 3 |
| `ext_data/dyn_ic_score` | 2 | 2 | 0 | 2 |
| `kline_daily` | 1 | 0 | 1 | 0 |
| `kline_daily_raw` | 1 | 1 | 0 | 1 |

## `factor_values_mid`（99 条）

| 字段 | 状态 | 判定理由 | dtype | 空值率 | 样本值 / 范围 | 实证来源 |
|---|---|---|---|---:|---|---|
| `mid_002_corr` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.26% | -0.9985707748401702, -0.9971074404091474, -0.9959472238878045　range [-0.9986, 0.9995] | `data/factor_values_mid/2025.parquet` |
| `mid_006_corr` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.33% | -0.9912679545765619, -0.9912568719715217, -0.9835744874372908　range [-0.9913, 0.998] | `data/factor_values_mid/2025.parquet` |
| `mid_022_delta` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.35% | -1.9823537274949015, -1.9789141157155319, -1.9789109124548778　range [-1.982, 1.981] | `data/factor_values_mid/2025.parquet` |
| `mid_040_corr` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.33% | -0.9875561617696895, -0.9852215265593115, -0.9707839927493987　range [-0.9876, 0.9986] | `data/factor_values_mid/2025.parquet` |
| `mid_042_den` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.00% | 0.00125, 0.0012515644555694619, 0.0012531328320802004　range [0.00125, 1] | `data/factor_values_mid/2025.parquet` |
| `mid_042_div` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.00% | 0.00125, 0.0012515644555694619, 0.0012531328320802004　range [0.00125, 800] | `data/factor_values_mid/2025.parquet` |
| `mid_042_num` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.00% | 0.00125, 0.0012515644555694619, 0.0012531328320802004　range [0.00125, 1] | `data/factor_values_mid/2025.parquet` |
| `mid_0ab7cb7d` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.37% | -1.0, -0.99875, -0.9987484355444305　range [-1, -0.00125] | `data/factor_values_mid/2025.parquet` |
| `mid_107128b3` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 7.89% | -inf, -0.8266560647909474, -0.8171879577745875　range [-inf, inf] | `data/factor_values_mid/2025.parquet` |
| `mid_114_den` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.15% | -0.08179314403199264, -0.07868606426482844, -0.07336360649753922　range [-0.08179, -0] | `data/factor_values_mid/2025.parquet` |
| `mid_114_part` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.15% | 0.0, 0.00023724792408079824, 0.0007598399270553363　range [0, 0.5031] | `data/factor_values_mid/2025.parquet` |
| `mid_114_pd` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.22% | 0.0, 0.00023724792408079824, 0.0007598399270553363　range [0, 0.5031] | `data/factor_values_mid/2025.parquet` |
| `mid_144_ar` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.04% | 0.0, 1.5109417697750102e-09, 5.744016909060012e-09　range [0, 0.1316] | `data/factor_values_mid/2025.parquet` |
| `mid_154_a` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.55% | 0.0, 3.3246734566783065e-08, 6.554095359490031e-08　range [0, 5.329] | `data/factor_values_mid/2025.parquet` |
| `mid_154_c` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 7.35% | -0.9945474392901532, -0.9942006207621942, -0.9940698014885898　range [-0.9945, 0.9959] | `data/factor_values_mid/2025.parquet` |
| `mid_156_bin` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.00% | 1.259, 1.3, 1.31　range [1.259, 1511] | `data/factor_values_mid/2025.parquet` |
| `mid_157_lhs` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.22% | 0.00125, 0.0012515644555694619, 0.0012531328320802004　range [0.00125, 1] | `data/factor_values_mid/2025.parquet` |
| `mid_157_rrd` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.18% | 0.00125, 0.0012515644555694619, 0.0012531328320802004　range [0.00125, 1] | `data/factor_values_mid/2025.parquet` |
| `mid_159_p1` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.00% | 0.009348173473558985, 0.009565367606412245, 0.009630944389248608　range [0.009348, 150.4] | `data/factor_values_mid/2025.parquet` |
| `mid_159_p2` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.00% | 1.25, 1.3, 1.31　range [1.25, 1507] | `data/factor_values_mid/2025.parquet` |
| `mid_163_inner` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.70% | -412444584.10408276, -352910794.98153526, -314813742.2069154　range [-4.124e+08, 2.2e+09] | `data/factor_values_mid/2025.parquet` |
| `mid_166_centered` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.73% | -0.4413907535585123, -0.2619323904805312, -0.23407983292867784　range [-0.4414, 2.812] | `data/factor_values_mid/2025.parquet` |
| `mid_166_mp` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.73% | 0.9768968959956531, 0.9769279436411569, 0.9771824387577981　range [0.9769, 1.139] | `data/factor_values_mid/2025.parquet` |
| `mid_181_bcent` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.73% | -0.08260414998099572, -0.07875087466456632, -0.07857517023125567　range [-0.0826, 0.739] | `data/factor_values_mid/2025.parquet` |
| `mid_181_ret` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.04% | -0.46446280991735533, -0.2664306325144913, -0.20033812341504642　range [-0.4645, 2.951] | `data/factor_values_mid/2025.parquet` |
| `mid_21c1d760` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.00% | 0.00125, 0.0012515644555694619, 0.0012531328320802004　range [0.00125, 1] | `data/factor_values_mid/2025.parquet` |
| `mid_3615043f` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.00% | 0.00125, 0.0012515644555694619, 0.0012531328320802004　range [0.00125, 1] | `data/factor_values_mid/2025.parquet` |
| `mid_3722c3c1` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 4.10% | 1.5735294117647058, 1.6176470588235294, 1.6323529411764706　range [1.574, 17.88] | `data/factor_values_mid/2025.parquet` |
| `mid_3f2a4f93` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.00% | 0.00125, 0.0012515644555694619, 0.0012531328320802004　range [0.00125, 1] | `data/factor_values_mid/2025.parquet` |
| `mid_40df53e8` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.11% | 1.0, 1.5, 2.0　range [1, 4] | `data/factor_values_mid/2025.parquet` |
| `mid_489cd829` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 1.06% | 0.0018796992481203006, 0.0031289111389236545, 0.0037593984962406013　range [0.00188, 0.9987] | `data/factor_values_mid/2025.parquet` |
| `mid_58939b52` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.00% | 0.00125, 0.0012515644555694619, 0.0012531328320802004　range [0.00125, 1] | `data/factor_values_mid/2025.parquet` |
| `mid_6634eeb8` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.00% | 0.00125, 0.0012515644555694619, 0.0012531328320802004　range [0.00125, 1] | `data/factor_values_mid/2025.parquet` |
| `mid_709caf11` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.04% | 0.00125, 0.0012515644555694619, 0.0012531328320802004　range [0.00125, 1] | `data/factor_values_mid/2025.parquet` |
| `mid_922fb1da` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.11% | 1.0, 2.0, 3.0　range [1, 4] | `data/factor_values_mid/2025.parquet` |
| `mid_98_cond` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 7.47% | -0.6172925792921098, -0.5921964141906252, -0.5831880493652828　range [-0.6173, 2.486] | `data/factor_values_mid/2025.parquet` |
| `mid_98_s100` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 3.62% | 1.3883, 1.3884, 1.3885　range [1.388, 1411] | `data/factor_values_mid/2025.parquet` |
| `mid_a052_dmin5` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.26% | -125.23471030042924, -113.34495708154509, -92.96291531068937　range [-125.2, 295.7] | `data/factor_values_mid/2025.parquet` |
| `mid_a052_longret` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 7.50% | -0.7474192331235618, -0.7421363486186163, -0.7419546551664681　range [-0.7474, 3.034] | `data/factor_values_mid/2025.parquet` |
| `mid_a052_tsrv` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.15% | 1.0, 2.0, 2.5　range [1, 5] | `data/factor_values_mid/2025.parquet` |
| `mid_a5391fed` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.66% | 1.0, 2.0, 3.0　range [1, 19] | `data/factor_values_mid/2025.parquet` |
| `mid_a55_inner` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.26% | 0.0, 0.0002257846014899729, 0.00023635074450444578　range [0, 1] | `data/factor_values_mid/2025.parquet` |
| `mid_a55_ri` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.26% | 0.00125, 0.0012515644555694619, 0.0012531328320802004　range [0.00125, 1] | `data/factor_values_mid/2025.parquet` |
| `mid_a5_r1` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.15% | 0.00125, 0.0012515644555694619, 0.0012531328320802004　range [0.00125, 1] | `data/factor_values_mid/2025.parquet` |
| `mid_a5_r2` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.00% | 0.00125, 0.0012515644555694619, 0.0012531328320802004　range [0.00125, 1] | `data/factor_values_mid/2025.parquet` |
| `mid_a5_va10` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.15% | 1.338, 1.339, 1.3393333333333335　range [1.338, 1484] | `data/factor_values_mid/2025.parquet` |
| `mid_a90d26ef` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 2.27% | 1.0, 2.0, 3.0　range [1, 4] | `data/factor_values_mid/2025.parquet` |
| `mid_absco` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.04% | 0.0, 0.003281684796377249, 0.0047201675721701974　range [0, 116] | `data/factor_values_mid/2025.parquet` |
| `mid_abshc` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.04% | 0.0, 4.413354813159742e-06, 1.690652507946311e-05　range [0, 150.4] | `data/factor_values_mid/2025.parquet` |
| `mid_abshl` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.04% | 0.0, 0.0027377435024327212, 0.004591421322791334　range [0, 211.9] | `data/factor_values_mid/2025.parquet` |
| `mid_abslc` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.04% | 0.0, 6.904170124499842e-07, 8.566411100474625e-07　range [0, 149.5] | `data/factor_values_mid/2025.parquet` |
| `mid_b3a9f9f9` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.70% | 1.0, 2.0, 3.0　range [1, 20] | `data/factor_values_mid/2025.parquet` |
| `mid_b660f8e5` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.00% | 0.00125, 0.0012515644555694619, 0.0012531328320802004　range [0.00125, 1] | `data/factor_values_mid/2025.parquet` |
| `mid_b850fd75` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.29% | -inf, -1.0000000000000038, -1.0000000000000013　range [-inf, inf] | `data/factor_values_mid/2025.parquet` |
| `mid_c6984c61` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 3.15% | 0.00125, 0.0012515644555694619, 0.0012531328320802004　range [0.00125, 1] | `data/factor_values_mid/2025.parquet` |
| `mid_cd82e698` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.07% | 0.00125, 0.0012515644555694619, 0.0012531328320802004　range [0.00125, 1] | `data/factor_values_mid/2025.parquet` |
| `mid_conda_137` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.00% | 0.0　range [0, 0] | `data/factor_values_mid/2025.parquet` |
| `mid_conda_55` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.00% | 0.0　range [0, 0] | `data/factor_values_mid/2025.parquet` |
| `mid_condb_137` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.00% | 0.0, 1.0　range [0, 1] | `data/factor_values_mid/2025.parquet` |
| `mid_condb_55` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.00% | 0.0, 1.0　range [0, 1] | `data/factor_values_mid/2025.parquet` |
| `mid_corr_wv5` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.15% | -inf, -1.0000074967392216, -1.0000073589966183　range [-inf, inf] | `data/factor_values_mid/2025.parquet` |
| `mid_db2e1336` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 2.20% | 1.0, 2.0　range [1, 2] | `data/factor_values_mid/2025.parquet` |
| `mid_dbm_69` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.00% | 0.0, 0.0047016544616269584, 0.004720167572166645　range [0, 129.4] | `data/factor_values_mid/2025.parquet` |
| `mid_denom_55` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.04% | 0.00914939192924269, 0.009348173473558985, 0.009668630849219984　range [0.009149, 240.1] | `data/factor_values_mid/2025.parquet` |
| `mid_din_69` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.00% | 0.0, 0.0047016544616269584, 0.004720167572166645　range [0, 165] | `data/factor_values_mid/2025.parquet` |
| `mid_dtm_69` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.00% | 0.0, 0.006858984733234763, 0.007003695239930607　range [0, 165] | `data/factor_values_mid/2025.parquet` |
| `mid_efee085a` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.33% | 1.0, 2.0, 3.0　range [1, 10] | `data/factor_values_mid/2025.parquet` |
| `mid_fa80feb2` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 2.16% | 0.00125, 0.0012515644555694619, 0.0012531328320802004　range [0.00125, 1] | `data/factor_values_mid/2025.parquet` |
| `mid_fec9eed5` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 3.37% | -0.9707448121543926, -0.9634884820017986, -0.9618727125392642　range [-0.9707, 0.9715] | `data/factor_values_mid/2025.parquet` |
| `mid_num137` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.04% | -203.52736051502154, -120.80203862660949, -94.47424892703862　range [-203.5, 229.3] | `data/factor_values_mid/2025.parquet` |
| `mid_p1_190` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.04% | -0.46446280991735533, -0.2664306325144913, -0.20033812341504642　range [-0.4645, 2.951] | `data/factor_values_mid/2025.parquet` |
| `mid_p2_190` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.70% | -0.03074180464724452, -0.024120097358701242, -0.02337605124047437　range [-0.03074, 0.0731] | `data/factor_values_mid/2025.parquet` |
| `mid_p3_55` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.04% | 0.0, 0.0027377435024327212, 0.004591421322791334　range [0, 211.9] | `data/factor_values_mid/2025.parquet` |
| `mid_p4_55` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.04% | 0.0, 0.003281684796377249, 0.0047201675721701974　range [0, 116] | `data/factor_values_mid/2025.parquet` |
| `mid_pos_hd14` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.48% | 0.0, 0.009148558196600654, 0.00931071900358571　range [0, 643.8] | `data/factor_values_mid/2025.parquet` |
| `mid_pos_ld14` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.48% | 0.0, 0.009009649366635841, 0.00900964936663673　range [0, 265.1] | `data/factor_values_mid/2025.parquet` |
| `mid_quan_bp_corr` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.88% | -0.9410733631683428, -0.9295456458629435, -0.9291070746326148　range [-0.9411, 0.984] | `data/factor_values_mid/2025.parquet` |
| `mid_quan_go_gapma` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.18% | -0.031173703420730392, -0.02874849520063476, -0.028233402139102397　range [-0.03117, 0.1442] | `data/factor_values_mid/2025.parquet` |
| `mid_quan_hfpv_corr` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.73% | -0.9274758240298449, -0.9164344181164409, -0.9102742570348578　range [-0.9275, 0.9912] | `data/factor_values_mid/2025.parquet` |
| `mid_quan_lvlh2_sig` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.00% | -1.0, 1.0　range [-1, 1] | `data/factor_values_mid/2025.parquet` |
| `mid_quan_qgpt_rvdl` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.48% | -0.30167428707216315, -0.2337227923011131, -0.22983965810802287　range [-0.3017, 4.366] | `data/factor_values_mid/2025.parquet` |
| `mid_quan_str_ratio` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.37% | 0.016968865790874633, 0.01752032986298802, 0.01820254238094846　range [0.01697, 0.892] | `data/factor_values_mid/2025.parquet` |
| `mid_rb_mk` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.00% | 28.50194053168772, 28.800252947754583, 28.931198017281638　range [28.5, 43.26] | `data/factor_values_mid/2025.parquet` |
| `mid_rb_mr` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.04% | -0.08478940495534015, -0.05146184990945768, -0.0491079855026153　range [-0.08479, 0.7748] | `data/factor_values_mid/2025.parquet` |
| `mid_rb_ret` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.04% | -0.46446280991735533, -0.2664306325144913, -0.20033812341504642　range [-0.4645, 2.951] | `data/factor_values_mid/2025.parquet` |
| `mid_sdbm_69` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.70% | 0.010000000000000009, 0.01985856703624389, 0.020000000000000018　range [0.01, 401.5] | `data/factor_values_mid/2025.parquet` |
| `mid_sdtm_69` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.70% | 0.04834315424610014, 0.04940414750867994, 0.056089040841354576　range [0.04834, 660.5] | `data/factor_values_mid/2025.parquet` |
| `mid_sequ_hh60` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 2.16% | 1.43, 1.44, 1.46　range [1.43, 1535] | `data/factor_values_mid/2025.parquet` |
| `mid_sequ_r120` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 4.40% | -0.5557740765779609, -0.5490478576797795, -0.5486778846153846　range [-0.5558, 6.756] | `data/factor_values_mid/2025.parquet` |
| `mid_sequ_r60` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 2.20% | -0.5656836461126005, -0.46991073999424127, -0.46616541353383467　range [-0.5657, 4.296] | `data/factor_values_mid/2025.parquet` |
| `mid_sq_190` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.70% | 0.0, 1.0473281849377432e-13, 1.6222515258581815e-13　range [0, 8.35] | `data/factor_values_mid/2025.parquet` |
| `mid_sum_tr14` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.48% | 0.2500000000000002, 0.25138440207972246, 0.2513844020797227　range [0.25, 1346] | `data/factor_values_mid/2025.parquet` |
| `mid_tr14` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.00% | 0.009348173473558985, 0.009565367606412245, 0.009630944389248608　range [0.009348, 150.4] | `data/factor_values_mid/2025.parquet` |
| `mid_var1_137` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.04% | 0.0046740867367794925, 0.004881298676925994, 0.0050000000000000044　range [0.004674, 224.5] | `data/factor_values_mid/2025.parquet` |
| `mid_var1_55` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.04% | 0.0046740867367794925, 0.004881298676925994, 0.0050000000000000044　range [0.004674, 224.5] | `data/factor_values_mid/2025.parquet` |
| `mid_var2_137` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.04% | 0.0047826838032061225, 0.004834315424609992, 0.004834315424610103　range [0.004783, 222] | `data/factor_values_mid/2025.parquet` |
| `mid_var2_55` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.04% | 0.0047826838032061225, 0.004834315424609992, 0.004834315424610103　range [0.004783, 222] | `data/factor_values_mid/2025.parquet` |
| `mid_var3_137` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.04% | 0.0, 0.002159546995211592, 0.002219018810851736　range [0, 240.1] | `data/factor_values_mid/2025.parquet` |
| `mid_var3_55` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.04% | 0.0, 0.002159546995211592, 0.002219018810851736　range [0, 240.1] | `data/factor_values_mid/2025.parquet` |

## `factor_values`（22 条）

| 字段 | 状态 | 判定理由 | dtype | 空值率 | 样本值 / 范围 | 实证来源 |
|---|---|---|---|---:|---|---|
| `consecutive_limit_downs` | blocked | 非源层且无 inputs / 无公式，语义不明 | UInt32 | 0.00% | 0, 1, 2　range [0, 3] | `data/factor_values/2025.parquet` |
| `consecutive_limit_ups` | blocked | 非源层且无 inputs / 无公式，语义不明 | UInt32 | 0.00% | 0, 1, 2　range [0, 9] | `data/factor_values/2025.parquet` |
| `prev_close` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.04% | 1.31, 1.32, 1.33　range [1.31, 1517] | `data/factor_values/2025.parquet` |
| `quote_ts` | blocked | 非源层且无 inputs / 无公式，语义不明 | Int64 | 100.00% | （全空） | `data/factor_values/2025.parquet` |
| `raw_close` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.00% | 1.31, 1.32, 1.33　range [1.31, 1638] | `data/factor_values/2025.parquet` |
| `raw_high` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.00% | 1.34, 1.35, 1.36　range [1.34, 1658] | `data/factor_values/2025.parquet` |
| `raw_low` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.00% | 1.25, 1.3, 1.31　range [1.25, 1627] | `data/factor_values/2025.parquet` |
| `uf_alph_alpha005_v2` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.15% | -1.0, -0.99875, -0.9987484355444305　range [-1, -1.563e-06] | `data/factor_values/2025.parquet` |
| `uf_gtja_001` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.22% | -0.9996048784633991, -0.9993132835607472, -0.9991097662556426　range [-0.9996, 0.9964] | `data/factor_values/2025.parquet` |
| `uf_gtja_005` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.37% | -inf, -1.000000000000023, -1.0000000000000226　range [-inf, 1] | `data/factor_values/2025.parquet` |
| `uf_gtja_055` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.73% | -4927.118369804741, -4684.4641189673775, -4673.756419889682　range [-4927, 1.419e+04] | `data/factor_values/2025.parquet` |
| `uf_gtja_064` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.22% | -1.0, -0.999375, -0.9993742177722152　range [-1, -0.008135] | `data/factor_values/2025.parquet` |
| `uf_gtja_069` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.70% | -0.9296028880866427, -0.9150521609537999, -0.9128440366972472　range [-0.9296, 0.9983] | `data/factor_values/2025.parquet` |
| `uf_gtja_090` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.15% | -1.0, -0.999375, -0.9993742177722152　range [-1, -0.00125] | `data/factor_values/2025.parquet` |
| `uf_gtja_137` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.04% | -3096.7403917092147, -1508.0819683710974, -1257.5932904861863　range [-3097, 2827] | `data/factor_values/2025.parquet` |
| `uf_gtja_154` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.00% | -1.0, 1.0　range [-1, 1] | `data/factor_values/2025.parquet` |
| `uf_gtja_163` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.70% | 0.00125, 0.0012515644555694619, 0.0012531328320802004　range [0.00125, 1] | `data/factor_values/2025.parquet` |
| `uf_gtja_166` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 1.43% | -0.09511523369230425, -0.08783219288767356, -0.0819898024735467　range [-0.09512, 0.1599] | `data/factor_values/2025.parquet` |
| `uf_gtja_172` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.66% | 1.261338004281965, 1.442577030812383, 1.500297088532421　range [1.261, 100] | `data/factor_values/2025.parquet` |
| `uf_gtja_181` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 1.43% | -4551299.042035421, -3718494.3463692926, -3707355.9845717396　range [-4.551e+06, 3.637e+07] | `data/factor_values/2025.parquet` |
| `uf_gtja_186` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.88% | 4.133653304769335, 4.264391654097806, 4.303398367530991　range [4.134, 99.18] | `data/factor_values/2025.parquet` |
| `uf_gtja_190` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.84% | -10.564881625547399, -7.114500434114038, -7.0132778890634055　range [-10.56, 4.674] | `data/factor_values/2025.parquet` |

## `financials_income`（15 条）

| 字段 | 状态 | 判定理由 | dtype | 空值率 | 样本值 / 范围 | 实证来源 |
|---|---|---|---|---:|---|---|
| `admin_expense` | blocked | 源层字段但无别名记录，需人工确认源站列名 | Float64 | 1.04% | -1954793882.0, -355562616.03, -305588149.35　range [-1.955e+09, 2.352e+11] | `data/financials/income/part.parquet` |
| `announce_date` | pending | 源层字段但无别名记录，需人工确认源站列名 | String | 0.00% | 2024-08-13, 2012-04-14, 2009-04-29 | `data/financials/income/part.parquet` |
| `basic_eps` | blocked | 源层字段但无别名记录，需人工确认源站列名 | Float64 | 11.41% | -65.88, -24.7834, -22.91　range [-65.88, 136.9] | `data/financials/income/part.parquet` |
| `financial_expense` | blocked | 源层字段但无别名记录，需人工确认源站列名 | Float64 | 2.56% | -10849000000.0, -8605000000.0, -8096000000.0　range [-1.085e+10, 2.782e+10] | `data/financials/income/part.parquet` |
| `income_tax` | blocked | 源层字段但无别名记录，需人工确认源站列名 | Float64 | 3.92% | -11341000000.0, -10755000000.0, -9467000000.0　range [-1.134e+10, 8.552e+10] | `data/financials/income/part.parquet` |
| `net_income` | blocked | 源层字段但无别名记录，需人工确认源站列名 | Float64 | 0.26% | -91810091101.49, -68742559000.0, -58862178598.47　range [-9.181e+10, 3.708e+11] | `data/financials/income/part.parquet` |
| `net_income_attributable` | blocked | 源层字段但无别名记录，需人工确认源站列名 | Float64 | 0.08% | -88556470495.64, -64003308000.0, -49478429211.96　range [-8.856e+10, 3.686e+11] | `data/financials/income/part.parquet` |
| `operating_cost` | blocked | 源层字段但无别名记录，需人工确认源站列名 | Float64 | 2.72% | -89903710.49, -28010000.0, -25346544.43　range [-8.99e+07, 2.819e+12] | `data/financials/income/part.parquet` |
| `operating_profit` | blocked | 源层字段但无别名记录，需人工确认源站列名 | Float64 | 0.42% | -71550910000.0, -70999044405.37, -58848914368.0　range [-7.155e+10, 4.241e+11] | `data/financials/income/part.parquet` |
| `period_end` | blocked | 源层字段但无别名记录，需人工确认源站列名 | String | 0.00% | 2025-09-30, 2001-09-30, 2020-04-30 | `data/financials/income/part.parquet` |
| `rd_expense` | blocked | 源层字段但无别名记录，需人工确认源站列名 | Float64 | 54.24% | -16028759.31, -5333124.76, -4650345.34　range [-1.603e+07, 5.798e+10] | `data/financials/income/part.parquet` |
| `report_date` | pending | 源层字段但无别名记录，需人工确认源站列名 | String | 0.00% | 2025-04-01, 2007-10-15, 2020-05-01 | `data/financials/income/part.parquet` |
| `revenue` | blocked | 源层字段但无别名记录，需人工确认源站列名 | Float64 | 0.14% | -984148414.88, -840796454.59, -837992942.19　range [-9.841e+08, 3.318e+12] | `data/financials/income/part.parquet` |
| `selling_expense` | blocked | 源层字段但无别名记录，需人工确认源站列名 | Float64 | 4.97% | -2111836000.0, -920411000.0, -571218000.0　range [-2.112e+09, 7.411e+10] | `data/financials/income/part.parquet` |
| `total_profit` | blocked | 源层字段但无别名记录，需人工确认源站列名 | Float64 | 0.24% | -73923814314.97, -71301881000.0, -58837106730.37　range [-7.392e+10, 4.249e+11] | `data/financials/income/part.parquet` |

## `financials_metrics`（15 条）

| 字段 | 状态 | 判定理由 | dtype | 空值率 | 样本值 / 范围 | 实证来源 |
|---|---|---|---|---:|---|---|
| `announce_date` | pending | 源层字段但无别名记录，需人工确认源站列名 | String | 0.00% | 2022-03-18, 2016-02-16, 2026-06-19 | `data/financials/metrics/part.parquet` |
| `basic_eps` | blocked | 源层字段但无别名记录，需人工确认源站列名 | Float64 | 4.79% | -65.88, -27.74, -24.7834　range [-65.88, 68.64] | `data/financials/metrics/part.parquet` |
| `bps` | blocked | 源层字段但无别名记录，需人工确认源站列名 | Float64 | 3.36% | -255048.1254, -69.5596, -59.8494　range [-2.55e+05, 1.244e+05] | `data/financials/metrics/part.parquet` |
| `current_ratio` | blocked | 源层字段但无别名记录，需人工确认源站列名 | Float64 | 4.83% | 0.0, 0.0006, 0.0011　range [0, 4011] | `data/financials/metrics/part.parquet` |
| `debt_to_asset_ratio` | blocked | 源层字段但无别名记录，需人工确认源站列名 | Float64 | 3.05% | -68.3827, -43.752, -22.719　range [-68.38, 1.346e+07] | `data/financials/metrics/part.parquet` |
| `gross_margin` | blocked | 源层字段但无别名记录，需人工确认源站列名 | Float64 | 2.87% | -19483.7203, -9977.2895, -9898.1831　range [-1.948e+04, 174.3] | `data/financials/metrics/part.parquet` |
| `net_income_yoy` | blocked | 源层字段但无别名记录，需人工确认源站列名 | Float64 | 5.38% | -3773746.9625, -1063666.4682, -295967.9049　range [-3.774e+06, 1.044e+06] | `data/financials/metrics/part.parquet` |
| `net_margin` | blocked | 源层字段但无别名记录，需人工确认源站列名 | Float64 | 0.66% | -17093205.0188, -7156098.2104, -5135637.8095　range [-1.709e+07, 2.181e+06] | `data/financials/metrics/part.parquet` |
| `operating_cash_to_revenue` | blocked | 源层字段但无别名记录，需人工确认源站列名 | Null | 100.00% | （全空） | `data/financials/metrics/part.parquet` |
| `period_end` | blocked | 源层字段但无别名记录，需人工确认源站列名 | String | 0.00% | 1999-06-30, 1994-06-30, 2003-06-30 | `data/financials/metrics/part.parquet` |
| `quick_ratio` | blocked | 源层字段但无别名记录，需人工确认源站列名 | Float64 | 4.92% | 0.0, 0.0004, 0.0011　range [0, 3875] | `data/financials/metrics/part.parquet` |
| `report_date` | pending | 源层字段但无别名记录，需人工确认源站列名 | String | 0.00% | 2021-10-28, 2025-07-31, 2022-06-22 | `data/financials/metrics/part.parquet` |
| `revenue_yoy` | blocked | 源层字段但无别名记录，需人工确认源站列名 | Float64 | 5.52% | -225.5412, -158.7735, -155.2348　range [-225.5, 6.998e+06] | `data/financials/metrics/part.parquet` |
| `roa` | blocked | 源层字段但无别名记录，需人工确认源站列名 | Float64 | 2.62% | -1157739.5669, -82844.0865, -49801.7911　range [-1.158e+06, 6.38e+04] | `data/financials/metrics/part.parquet` |
| `roe` | blocked | 源层字段但无别名记录，需人工确认源站列名 | Float64 | 1.65% | -130521.4455, -19210.0253, -19098.3197　range [-1.305e+05, 8.062e+04] | `data/financials/metrics/part.parquet` |

## `instruments`（12 条）

| 字段 | 状态 | 判定理由 | dtype | 空值率 | 样本值 / 范围 | 实证来源 |
|---|---|---|---|---:|---|---|
| `as_of` | blocked | 源层字段但无别名记录，需人工确认源站列名 | Date | 0.00% | 2026-12-25 | `data/instruments/instruments.parquet` |
| `code` | blocked | 源层字段但无别名记录，需人工确认源站列名 | String | 0.00% | 603587, 001373, 002337 | `data/instruments/instruments.parquet` |
| `exchange` | blocked | 源层字段但无别名记录，需人工确认源站列名 | String | 0.00% | SH, SZ, BJ | `data/instruments/instruments.parquet` |
| `float_shares` | blocked | 源层字段但无别名记录，需人工确认源站列名 | Float64 | 0.00% | 0.0, 41939.0, 7617762.0　range [0, 3.192e+11] | `data/instruments/instruments.parquet` |
| `limit_down` | blocked | 源层字段但无别名记录，需人工确认源站列名 | Null | 100.00% | （全空） | `data/instruments/instruments.parquet` |
| `limit_up` | blocked | 源层字段但无别名记录，需人工确认源站列名 | Null | 100.00% | （全空） | `data/instruments/instruments.parquet` |
| `listing_date` | blocked | 源层字段但无别名记录，需人工确认源站列名 | String | 0.05% | 2020-09-15, 2016-10-10, 2002-07-22 | `data/instruments/instruments.parquet` |
| `name` | blocked | 源层字段但无别名记录，需人工确认源站列名 | String | 0.00% | 元祖股份, 永东股份, 南大光电 | `data/instruments/instruments.parquet` |
| `region` | blocked | 源层字段但无别名记录，需人工确认源站列名 | String | 0.00% | CN | `data/instruments/instruments.parquet` |
| `tick_size` | blocked | 源层字段但无别名记录，需人工确认源站列名 | Float64 | 0.00% | 0.0, 0.0001, 0.01　range [0, 0.01] | `data/instruments/instruments.parquet` |
| `total_shares` | blocked | 源层字段但无别名记录，需人工确认源站列名 | Float64 | 0.00% | 0.0, 42000.0, 13600000.0　range [0, 3.564e+11] | `data/instruments/instruments.parquet` |
| `type` | blocked | 源层字段但无别名记录，需人工确认源站列名 | String | 0.00% | stock | `data/instruments/instruments.parquet` |

## `financials_balance_sheet`（10 条）

| 字段 | 状态 | 判定理由 | dtype | 空值率 | 样本值 / 范围 | 实证来源 |
|---|---|---|---|---:|---|---|
| `accounts_receivable` | blocked | 源层字段但无别名记录，需人工确认源站列名 | Float64 | 3.31% | -1878640045.72, -2486590.28, -509645.43　range [-1.879e+09, 4.942e+11] | `data/financials/balance_sheet/part.parquet` |
| `announce_date` | pending | 源层字段但无别名记录，需人工确认源站列名 | String | 0.00% | 2011-01-22, 2019-11-04, 2017-09-09 | `data/financials/balance_sheet/part.parquet` |
| `cash_and_equivalents` | blocked | 源层字段但无别名记录，需人工确认源站列名 | Float64 | 1.46% | 0.0, 19.06, 678.1　range [0, 1.444e+13] | `data/financials/balance_sheet/part.parquet` |
| `period_end` | blocked | 源层字段但无别名记录，需人工确认源站列名 | String | 0.00% | 2018-09-30, 2013-06-30, 2018-03-31 | `data/financials/balance_sheet/part.parquet` |
| `report_date` | pending | 源层字段但无别名记录，需人工确认源站列名 | String | 0.00% | 2014-05-22, 2010-03-31, 1992-07-27 | `data/financials/balance_sheet/part.parquet` |
| `total_assets` | blocked | 源层字段但无别名记录，需人工确认源站列名 | Float64 | 0.01% | 0.0, 1007.17, 1652.08　range [0, 7.065e+13] | `data/financials/balance_sheet/part.parquet` |
| `total_current_assets` | blocked | 源层字段但无别名记录，需人工确认源站列名 | Float64 | 2.42% | 0.0, 1007.17, 1652.08　range [0, 2.739e+12] | `data/financials/balance_sheet/part.parquet` |
| `total_equity` | blocked | 源层字段但无别名记录，需人工确认源站列名 | Float64 | 0.05% | -67542262242.16, -65533189028.34, -63440033954.3　range [-6.754e+10, 2.021e+13] | `data/financials/balance_sheet/part.parquet` |
| `total_liabilities` | blocked | 源层字段但无别名记录，需人工确认源站列名 | Float64 | 0.15% | -63065739.72, -56212949.14, -45885374.98　range [-6.307e+07, 5.342e+13] | `data/financials/balance_sheet/part.parquet` |
| `total_non_current_assets` | blocked | 源层字段但无别名记录，需人工确认源站列名 | Float64 | 2.46% | -2267029.96, 0.0, 903.71　range [-2.267e+06, 2.297e+12] | `data/financials/balance_sheet/part.parquet` |

## `financials_cash_flow`（8 条）

| 字段 | 状态 | 判定理由 | dtype | 空值率 | 样本值 / 范围 | 实证来源 |
|---|---|---|---|---:|---|---|
| `announce_date` | pending | 源层字段但无别名记录，需人工确认源站列名 | String | 0.00% | 2012-06-22, 2019-08-15, 2025-01-06 | `data/financials/cash_flow/part.parquet` |
| `capex` | blocked | 源层字段但无别名记录，需人工确认源站列名 | Float64 | 1.09% | -1297845523.0, -455000000.0, -211345175.67　range [-1.298e+09, 3.309e+11] | `data/financials/cash_flow/part.parquet` |
| `net_cash_change` | blocked | 源层字段但无别名记录，需人工确认源站列名 | Float64 | 0.09% | -1959696832600.0, -934400000000.0, -929340000000.0　range [-1.96e+12, 1.591e+12] | `data/financials/cash_flow/part.parquet` |
| `net_financing_cash_flow` | blocked | 源层字段但无别名记录，需人工确认源站列名 | Float64 | 3.10% | -504923000000.0, -428026000000.0, -397583000000.0　range [-5.049e+11, 6.37e+11] | `data/financials/cash_flow/part.parquet` |
| `net_investing_cash_flow` | blocked | 源层字段但无别名记录，需人工确认源站列名 | Float64 | 0.52% | -2456359782500.0, -2417582000000.0, -2243537000000.0　range [-2.456e+12, 6.023e+11] | `data/financials/cash_flow/part.parquet` |
| `net_operating_cash_flow` | blocked | 源层字段但无别名记录，需人工确认源站列名 | Float64 | 0.02% | -768830000000.0, -588009000000.0, -560727000000.0　range [-7.688e+11, 2.113e+12] | `data/financials/cash_flow/part.parquet` |
| `period_end` | blocked | 源层字段但无别名记录，需人工确认源站列名 | String | 0.00% | 2018-06-30, 2025-12-31, 2005-12-31 | `data/financials/cash_flow/part.parquet` |
| `report_date` | pending | 源层字段但无别名记录，需人工确认源站列名 | String | 0.00% | 2012-10-18, 2024-12-26, 2020-12-29 | `data/financials/cash_flow/part.parquet` |

## `adj_factor`（6 条）

| 字段 | 状态 | 判定理由 | dtype | 空值率 | 样本值 / 范围 | 实证来源 |
|---|---|---|---|---:|---|---|
| `adj_factor` | blocked | 源层字段但无别名记录，需人工确认源站列名 | Float64 | 0.00% | 0.9695, 0.971, 0.9801　range [0.9695, 1.006e+04] | `data/adj_factor/all.parquet` |
| `allot` | blocked | 源层字段但无别名记录，需人工确认源站列名 | Float64 | 100.00% | 0.0　range [0, 0] | `data/adj_factor/all.parquet` |
| `allot_price` | blocked | 源层字段但无别名记录，需人工确认源站列名 | Float64 | 100.00% | 0.0　range [0, 0] | `data/adj_factor/all.parquet` |
| `bonus` | blocked | 源层字段但无别名记录，需人工确认源站列名 | Float64 | 100.00% | 0.0　range [0, 0] | `data/adj_factor/all.parquet` |
| `dividend` | blocked | 源层字段但无别名记录，需人工确认源站列名 | Float64 | 100.00% | 0.015, 0.02, 0.022　range [0.015, 25.6] | `data/adj_factor/all.parquet` |
| `prev_close` | pending | 源层字段但无别名记录，需人工确认源站列名 | Float64 | 100.00% | 3.21, 3.67, 4.05　range [3.21, 1512] | `data/adj_factor/all.parquet` |

## `kline_daily_enriched`（6 条）

| 字段 | 状态 | 判定理由 | dtype | 空值率 | 样本值 / 范围 | 实证来源 |
|---|---|---|---|---:|---|---|
| `consecutive_limit_downs` | pending | 源层字段但无别名记录，需人工确认源站列名 | UInt32 | 0.00% | 0, 1, 2　range [0, 11] | `data/kline_daily_enriched/date=2026-12-24/part.parquet` |
| `consecutive_limit_ups` | pending | 源层字段但无别名记录，需人工确认源站列名 | UInt32 | 0.00% | 0, 1, 2　range [0, 5] | `data/kline_daily_enriched/date=2026-12-24/part.parquet` |
| `quote_ts` | pending | 源层字段但无别名记录，需人工确认源站列名 | Int64 | 100.00% | （全空） | `data/kline_daily_enriched/date=2026-12-24/part.parquet` |
| `raw_close` | pending | 源层字段但无别名记录，需人工确认源站列名 | Float64 | 0.00% | 0.26, 0.35, 0.45　range [0.26, 1527] | `data/kline_daily_enriched/date=2026-12-24/part.parquet` |
| `raw_high` | pending | 源层字段但无别名记录，需人工确认源站列名 | Float64 | 0.00% | 0.26, 0.35, 0.45　range [0.26, 1538] | `data/kline_daily_enriched/date=2026-12-24/part.parquet` |
| `raw_low` | pending | 源层字段但无别名记录，需人工确认源站列名 | Float64 | 0.00% | 0.26, 0.35, 0.45　range [0.26, 1518] | `data/kline_daily_enriched/date=2026-12-24/part.parquet` |

## `yearly`（6 条）

| 字段 | 状态 | 判定理由 | dtype | 空值率 | 样本值 / 范围 | 实证来源 |
|---|---|---|---|---:|---|---|
| `consecutive_limit_downs` | blocked | 非源层且无 inputs / 无公式，语义不明 | UInt32 | 0.00% | 0, 1, 2　range [0, 3] | `data/yearly/2025.parquet` |
| `consecutive_limit_ups` | blocked | 非源层且无 inputs / 无公式，语义不明 | UInt32 | 0.00% | 0, 1, 2　range [0, 9] | `data/yearly/2025.parquet` |
| `quote_ts` | blocked | 非源层且无 inputs / 无公式，语义不明 | Int64 | 100.00% | （全空） | `data/yearly/2025.parquet` |
| `raw_close` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.00% | 1.31, 1.32, 1.33　range [1.31, 1638] | `data/yearly/2025.parquet` |
| `raw_high` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.00% | 1.34, 1.35, 1.36　range [1.34, 1658] | `data/yearly/2025.parquet` |
| `raw_low` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.00% | 1.25, 1.3, 1.31　range [1.25, 1627] | `data/yearly/2025.parquet` |

## `ext_data/ext_gn_ths`（4 条）

| 字段 | 状态 | 判定理由 | dtype | 空值率 | 样本值 / 范围 | 实证来源 |
|---|---|---|---|---:|---|---|
| `code` | blocked | 非源层且无 inputs / 无公式，语义不明 | String | 0.00% | 920298, 301097, 603815 | `data/ext_data/ext_gn_ths/part.parquet` |
| `所属概念` | blocked | 非源层且无 inputs / 无公式，语义不明 | String | 0.00% | 智能医疗;家用电器;机器人概念;融资融券;医疗器械概念;体育产业;人民币贬值受益, 稀土永磁;融资融券;光刻胶;专精特新;PCB概念;国企改革, 新能源汽车;5G;融资融券;一带一路;华为概念;汽车电子;深股通;华为汽车;Mi | `data/ext_data/ext_gn_ths/part.parquet` |
| `股票代码` | blocked | 非源层且无 inputs / 无公式，语义不明 | String | 0.00% | 000528.SZ, 688116.SH, 002362.SZ | `data/ext_data/ext_gn_ths/part.parquet` |
| `股票简称` | blocked | 非源层且无 inputs / 无公式，语义不明 | String | 0.00% | 太极实业, 汇中股份, 博威合金 | `data/ext_data/ext_gn_ths/part.parquet` |

## `ext_data/ext_hy_ths`（4 条）

| 字段 | 状态 | 判定理由 | dtype | 空值率 | 样本值 / 范围 | 实证来源 |
|---|---|---|---|---:|---|---|
| `code` | blocked | 非源层且无 inputs / 无公式，语义不明 | String | 0.00% | 603156, 688028, 301256 | `data/ext_data/ext_hy_ths/part.parquet` |
| `所属同花顺行业` | blocked | 非源层且无 inputs / 无公式，语义不明 | String | 0.00% | 房地产-住宅开发, 化学制药-原料药, 油气开采及服务-油气开采 | `data/ext_data/ext_hy_ths/part.parquet` |
| `股票代码` | blocked | 非源层且无 inputs / 无公式，语义不明 | String | 0.00% | 001212.SZ, 000513.SZ, 002760.SZ | `data/ext_data/ext_hy_ths/part.parquet` |
| `股票简称` | blocked | 非源层且无 inputs / 无公式，语义不明 | String | 0.00% | 江天化学, 幸福蓝海, 安凯客车 | `data/ext_data/ext_hy_ths/part.parquet` |

## `financials_shares`（3 条）

| 字段 | 状态 | 判定理由 | dtype | 空值率 | 样本值 / 范围 | 实证来源 |
|---|---|---|---|---:|---|---|
| `announce_date` | pending | 源层字段但无别名记录，需人工确认源站列名 | String | 0.00% | 2017-05-23, 2011-01-17, 2006-09-20 | `data/financials/shares/part.parquet` |
| `float_shares` | pending | 源层字段但无别名记录，需人工确认源站列名 | Float64 | 0.00% | 30.15, 45.011, 45.1　range [30.15, 3.192e+07] | `data/financials/shares/part.parquet` |
| `period_end` | blocked | 源层字段但无别名记录，需人工确认源站列名 | String | 0.00% | 2015-07-06, 2006-09-22, 2026-12-09 | `data/financials/shares/part.parquet` |

## `ext_data/dyn_ic_score`（2 条）

| 字段 | 状态 | 判定理由 | dtype | 空值率 | 样本值 / 范围 | 实证来源 |
|---|---|---|---|---:|---|---|
| `code` | blocked | 非源层且无 inputs / 无公式，语义不明 | String | 0.00% | 601615, 601658, 002371 | `data/ext_data/dyn_ic_score/timeseries/date=2026-11-13/part.parquet` |
| `score` | blocked | 非源层且无 inputs / 无公式，语义不明 | Float64 | 0.00% | 0.07201316420296527, 0.07751449224594528, 0.08265999803594083　range [0.07201, 0.8233] | `data/ext_data/dyn_ic_score/timeseries/date=2026-11-13/part.parquet` |

## `kline_daily`（1 条）

| 字段 | 状态 | 判定理由 | dtype | 空值率 | 样本值 / 范围 | 实证来源 |
|---|---|---|---|---:|---|---|
| `quote_ts` | pending | 源层字段但无别名记录，需人工确认源站列名 | 未读到 | - | 未取到：该表无此列（表内列数 8） | - |

## `kline_daily_raw`（1 条）

| 字段 | 状态 | 判定理由 | dtype | 空值率 | 样本值 / 范围 | 实证来源 |
|---|---|---|---|---:|---|---|
| `change` | blocked | 源层字段但无别名记录，需人工确认源站列名 | Float64 | 0.00% | -34.01, -27.78, -27.02　range [-34.01, 17.14] | `data/kline_daily_raw/date=2026-12-14/part.parquet` |

## 按理由归类

| 理由 | 条数 |
|---|---:|
| 非源层且无 inputs / 无公式，语义不明 | 137 |
| 源层字段但无别名记录，需人工确认源站列名 | 77 |

## 如何消除本清单里的条目

1. **源站列名待确认**（如 `adj_factor.dividend`）：到 provider 的原始响应里核对列名，在 `scripts/r31_recon_list.py` 的 `SOURCE_TO_TSP` 补别名，并用该列的真实样本值验证单位；重跑 `r31_recon_list.py` 后状态自动变 verified。
2. **声明了但未落地**（`not_probed`）：属于数据层缺口，不是映射缺口。要么补同步，要么在字典里标 `in_panel=false` 并在评估产物里记 `status=not_in_panel`。
3. **中间量列**（`factor_values_mid` 的 99 条 `mid_*`）：它们是派生中间量，源站无对应字段，正确状态是 derived 而非 blocked —— 若仍留在本清单，说明 `inputs` 缺失，需要补公式。

