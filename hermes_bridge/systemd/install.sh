#!/usr/bin/env bash
# 安装 TSP 因子面板日更定时器（由钱先生手动执行）
#
# 为什么需要这个：TSP 盘后主管道（15:35）只做行情层，因子面板
# (data/factor_values/) 不在其中，且源码里没有 hook 机制可以挂进去
# （实测 rebuild_latest_year 无 API 端点、无调度器注册）。所以只能用
# 外部 systemd timer 补上这一层。
#
# 用法：
#   bash install.sh              # 安装并启用
#   bash install.sh --uninstall  # 卸载
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEST="$HOME/.config/systemd/user"
SVC="tsp-factor-refresh"

if [[ "${1:-}" == "--uninstall" ]]; then
  systemctl --user disable --now "$SVC.timer" 2>/dev/null || true
  rm -f "$DEST/$SVC.service" "$DEST/$SVC.timer"
  systemctl --user daemon-reload
  echo "已卸载 $SVC"
  exit 0
fi

mkdir -p "$DEST"
cp "$HERE/$SVC.service" "$HERE/$SVC.timer" "$DEST/"
systemctl --user daemon-reload
systemctl --user enable --now "$SVC.timer"

echo "已安装并启用："
systemctl --user list-timers "$SVC.timer" --no-pager
echo
echo "日志：tail -f /media/felix/f/quant/tsp/tick-stock-panel/hermes_bridge/out/r21_refresh.log"
echo "手动跑一次：systemctl --user start $SVC.service"
