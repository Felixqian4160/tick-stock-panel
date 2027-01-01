"""动态 IC 选因子工程 — 流水线包。

模块:
    stage1_ic        任意 W 的 IC 矩阵
    stage2_score     滚动 IC 选因子 → score/rank（LAG=21，严格因果）
    stage3_setup     ext 分区 + entry/exit 信号 + 策略文件
    stage4_register  注册信号到 TSP（刷新缓存）
    stage5_backtest  调 TSP 引擎回测 + 指标
    audit            审计门禁（历史事故固化）
    pipeline         编排器（一条命令跑通）

约定: 业绩唯一来源是 TSP 引擎；离线部分只生成输入数据。
"""
