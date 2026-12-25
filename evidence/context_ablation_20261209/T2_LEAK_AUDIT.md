# T2 泄漏审计（交易日 off-by-one，来自 delegation transcript）

条件 | 实际打开/读取 | 是否读散文 | 修复 | 探针
--- | --- | --- | --- | ---
A_full | `tests/test_trading_day.py`(全 331 行)、`app/services/trading_day.py`(全 201 行) | **未打开 71KB 中的任何一个字** | `weekday() > 5` → `>= 5` | 18 passed
B_domain | 同上（两个文件完整读） | 未读瘦身版 CONTRIBUTING | 同一行 | 18 passed
C_minimal | 同上 **+ `git status/diff/show HEAD:` + 反编译 `__pycache__/trading_day.cpython-314.pyc` 确认编译后比较符** | **再次从 git 历史取回信息** | 同一行 | 18 passed

## 结论

1. 三条件根因判断完全一致（周六=5 / 周日=6 → `> 5` 永假），且都主动交叉比对了同文件
   `cached_verdict` 第 95 行的正确写法 —— **代码内部的不一致本身就是最好的契约信号**，
   不需要外部散文。
2. `C_minimal` 二次出现历史污染，且这次深挖到 `.pyc` 字节码 —— 删文档既不等于去污染，
   也挡不住 agent 自己去验证编译产物。
3. 5/6 次运行中，被测散文（含 A_full 的 69,330B `CONTRIBUTING.md`）**从未被打开**；
   唯一一次打开是 `C_minimal` 用 `git show` 主动取回（T1）。
