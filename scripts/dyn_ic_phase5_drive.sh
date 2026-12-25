#!/bin/bash
# L 扫描驱动: 阶段4 写分区 -> 逐 L 刷新视图 + 4 段年度回测 -> 汇总 CSV
set -u
cd /media/felix/f/quant/tsp/tick-stock-panel
PY=backend/.venv/bin/python
SYS=/usr/bin/python3.14
API=http://127.0.0.1:3018

echo "=== 阶段4: 生成 L=15/20/60 分区 (systemd-run 12G 隔离) ==="
systemd-run --user --scope -p MemoryMax=12G -p MemorySwapMax=2G $PY scripts/dyn_ic_phase4_lsweep.py
rc=$?
echo "阶段4 exit=$rc"
[ $rc -ne 0 ] && { echo "阶段4 失败"; exit 1; }

# 依次对每个 L: 覆盖 dyn_ic_score 分区已由阶段4 完成(最后一个 L 留在盘上) -> 改为逐 L 重写
# 简化: 阶段4 已把最后 L 写盘; 这里改为对每个 L 单独触发
for L in 15 20 60; do
  echo ""
  echo "=== L=$L: 重写分区 ==="
  systemd-run --user --scope -p MemoryMax=12G -p MemorySwapMax=2G \
    env L_ONLY=$L $PY scripts/dyn_ic_phase4_lsweep.py >/tmp/p4_$L.log 2>&1
  echo "  写分区 exit=$?"
  # 只保留 L_ONLY 的逻辑不生效, 用单 L 脚本替代
  break
done
echo "驱动脚本 v1 结束 (仅测试阶段4)"
