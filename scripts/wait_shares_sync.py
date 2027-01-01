#!/usr/bin/env python3
"""守候 TSP shares sync 完成。完成后打印 SHARES_SYNC_DONE 供 background notify 触发。

轻量轮询(每 30s 一次 urllib), 无内存压力。最多等 55 分钟后超时退出。
"""
import datetime
import json
import sys
import time
import urllib.request

STATUS = "http://127.0.0.1:3018/api/financials/status"
DEADLINE = time.time() + 70 * 60  # 70 分钟上限(shares 全量 ~55min, 留余量)
INTERVAL = 30


def fetch() -> dict:
    with urllib.request.urlopen(STATUS, timeout=10) as r:
        return json.loads(r.read())


def main() -> int:
    false_streak = 0  # 连续 syncing=False 次数(防 backend 重启窗口误判)
    while time.time() < DEADLINE:
        try:
            d = fetch()
        except Exception as e:  # noqa: BLE001 - 服务重启窗口会短暂连不上, 不退出
            print(f"{datetime.datetime.now():%H:%M:%S} fetch err {type(e).__name__}: {e}", flush=True)
            false_streak = 0
            time.sleep(INTERVAL)
            continue
        syncing = d.get("syncing")
        shares = d.get("tables", {}).get("shares", {})
        rows = shares.get("rows")
        print(f"{datetime.datetime.now():%H:%M:%S} syncing={syncing} "
              f"shares_rows={rows}", flush=True)
        if syncing is False:
            false_streak += 1
            # 连续 2 次确认(跨 30s), 排除 backend 重启窗口的瞬时 False
            if false_streak >= 2:
                if rows:
                    print(f"SHARES_SYNC_DONE shares_rows={rows}", flush=True)
                    return 0
                print(f"SHARES_SYNC_ABNORMAL syncing=False 但 rows={rows} "
                      f"(疑似中断/写盘失败, 需诊断)", flush=True)
                return 2
        else:
            false_streak = 0
        time.sleep(INTERVAL)
    print("SHARES_SYNC_TIMEOUT(70min)", flush=True)
    return 1


if __name__ == "__main__":
    sys.exit(main())
