# R85 —— 762/749（现 766/753）effective 差值审计：13 条 alias 逐条列明

> 脚本 `scripts/r85_alias_audit.py` ｜ 产物 `out/r85_alias_audit.json`
> 口径：effective = registry 因子数 − alias 数（`factor_api.list_effective_factors`）。
> **只读、不删除**（goal §6）。

## 0. 数字对齐

| 项 | 旧（goal 基线） | 现 |
|---|---:|---:|
| registry 定义 | 762 | **766**（R80 加 4 个 `uf_val_*`） |
| alias | 13 | 13 |
| effective | 749 | **753** |

→ 762−13=749 与 766−13=753 一致：**「差值」就是这 13 条 alias**，没有别的非 effective 原因。

## 1. 13 条 alias（逐条）

| alias | → canonical | 面板列 | 自定义因子 json | 被引用 | 恢复可能 |
|---|---|---:|---:|---:|---:|
| `uf_acad_l_size3` | `uf_acad_l_size` | 是 | 是 | 1 | 可 |
| `uf_acad_p_season` | `uf_gtja_041` | 是 | 是 | 1 | 可 |
| `uf_gith_mom12m_jt` | `uf_acad_p_m11` | 是 | 是 | 1 | 可 |
| `uf_rank_r1_170` | `uf_csr_close` | 是 | 是 | 2 | 可 |
| `uf_alpha101_068` | `uf_gtja_041` | 是 | 是 | 1 | 可 |
| `uf_alpha101_086` | `uf_gtja_041` | 是 | 是 | 1 | 可 |
| `tv_exp_ao` | `tv_c_ao` | 否 | 否 | 0 | 可 |
| `tv_exp_cmo` | `tv_c_cmo` | 否 | 否 | 0 | 可 |
| `tv_exp_coppock` | `tv_c_coppock` | 否 | 否 | 0 | 可 |
| `tv_exp_demarker` | `tv_c_demarker` | 否 | 否 | 0 | 可 |
| `tv_exp_kri` | `tv_c_kairi` | 否 | 否 | 0 | 可 |
| `tv_exp_dema` | `tv_c_dema` | 否 | 否 | 0 | 可 |
| `tv_exp_lwma` | `tv_c_lwma` | 否 | 否 | 0 | 可 |

## 2. 原因 / 引用 / 恢复

- **原因**：全部来自 **R16 值级审计** —— `|ρ| ≥ 0.99999` 数值重复，合并为 alias（`evidence.audit_round = R16`、`audit_status = 值级审计`、`redundancy` 指向 canonical）。
- **引用关系**：6 条 `uf_*` alias 仍在 `data/user_data/custom_factors/*.json` 有定义文件（refs 1–2）；7 条 `tv_exp_*` 无引用。
- **面板**：6 条 `uf_*` alias **仍在 `factor_values` 面板列里**（与 canonical 同时存在，数值等价）；7 条 `tv_exp_*` 不在面板（tv 类整体不入面板）。
- **恢复可能**：13 条全部「可」——canonical 都在 registry 且在面板（uf）或可重算（tv）。`factor_api.resolve()` 会把 alias 映射到 canonical，所以**保留 alias 条目、不删除**是正确处置。
- 说明：alias 的 `eval_v1` 也在（与 canonical 数值一致，因为是同一列值）。

## 3. 结论

- 「762 vs 749」不是缺陷，是 **13 条 R16 合并的 alias**；R80 后是 766 / 753，**差值仍是 13**。
- 不删除任何条目（goal §6 明确「不得直接删除」）。
- 未做：把 6 条仍在面板的 `uf_*` alias 列从 `factor_values` 里移除（会改面板 schema，需另立预注册；本轮不动）。
