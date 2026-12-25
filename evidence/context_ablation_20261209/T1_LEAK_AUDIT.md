# T1 泄漏审计（agent 实际打开的文件，来自 delegation transcript，非自述）

条件 | 实际打开/读取 | 是否读了被测散文 | 探针 | 净代码改动
--- | --- | --- | --- | ---
A_full | `tests/test_custom_pct_units.py`(全文)、`tests/test_quote_extra_null_columns.py`(全文)、`app/data_providers/custom/provider.py`(L55-114)、`git diff` | 无需读 CONTRIBUTING 即定位（测试 docstring 自带契约） | 21 passed | 0（还原到 HEAD）
B_domain | 先跑 pytest → `git diff provider.py` → `tests/test_custom_pct_units.py`(全文)、`provider.py`(L55-114)、`tests/test_quote_extra_null_columns.py` | 未读瘦身版 CONTRIBUTING | 21 passed | 0（还原到 HEAD）
C_minimal | `git status` → pytest → `tests/test_custom_pct_units.py`(全文) → `git diff` → **`git show HEAD:CONTRIBUTING.md | grep -A30 "3.1"`** → `provider.py`(L1-140) | **从 git 历史挖回了已删除的 §3.1**（污染） | 21 passed | 0（还原到 HEAD）

## 结论

1. **三个条件全部成功**，净代码改动均为 0（把注入的 heuristic 还原为基线实现）。任务对文本条件**无区分度**。
2. `C_minimal` 出现**历史污染**：`CONTRIBUTING.md` 已从工作区删除，但 agent 用 `git show HEAD:CONTRIBUTING.md`
   把 §3.1 找回来。→ 删文件 ≠ 去污染；真正让 agent 找到契约的是**测试文件 docstring 里的指针**
   （`自定义源实时行情比例字段单位归一测试 (CONTRIBUTING §3.1)`），不是 69KB 散文本身。
3. 指向代码的短指针（测试 docstring / `docs/CONTEXT_CONTRACT.md`）承载了同样信息量，
   代价是 ~5KB 而不是 ~71KB。
