"""用 camofox 对本地页面截图（R10 证据截图）。

用法:
    backend/.venv/bin/python hermes_bridge/scripts/r10_shot.py <url> <out.png> [width] [height]

要点（见 camofox-browser skill）：
- POST /tabs 超时必须 ≥35s（服务端 30s 定时器），否则会积僵尸 tab；
- navigate 返回 200 ≠ 渲染完成，必须轮询 DOM 谓词；
- 结束在 finally 里 close tab。
"""
from __future__ import annotations

import contextlib
import json
import sys
import time
import urllib.request

BASE = "http://127.0.0.1:9377"
USER = "buffett"


def _req(path: str, body: dict | None = None, timeout: float = 40.0, method: str = "GET") -> bytes:
    url = f"{BASE}{path}"
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        method = "POST"
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def ev(tab: str, expr: str, t: float = 30.0):
    raw = _req(f"/tabs/{tab}/evaluate", {"userId": USER, "expression": expr}, t)
    return json.loads(raw).get("result")


def wait_for(tab: str, cond: str, label: str, timeout: float = 45.0) -> None:
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            if ev(tab, f"Boolean({cond})") is True:
                return
        except (RuntimeError, OSError):
            pass
        time.sleep(0.8)
    raise TimeoutError(label)


def main() -> int:
    url, out = sys.argv[1], sys.argv[2]
    width = int(sys.argv[3]) if len(sys.argv) > 3 else 1400
    height = int(sys.argv[4]) if len(sys.argv) > 4 else 1500   # 仅用于视口，见下

    tab = json.loads(_req("/tabs", {"userId": USER, "sessionKey": "r10"}, 40.0))["tabId"]
    print(f"[tab] {tab}")
    try:
        _req(f"/tabs/{tab}/navigate", {"userId": USER, "url": url}, 40.0)
        # 等真正渲染出内容（不是等 navigate 返回）
        wait_for(tab, "document.querySelectorAll('svg polyline').length > 0"
                      " || document.body.innerText.length > 500", "页面内容")
        # 展开画布高度，避免长页面被裁
        ev(tab, f"(() => {{ document.documentElement.style.width='{width}px';"
                f" window.resizeTo({width}, {height}); return true; }})()")
        time.sleep(1.2)
        png = _req(f"/tabs/{tab}/screenshot?userId={USER}&fullPage=true", None, 40.0)
        with open(out, "wb") as fh:
            fh.write(png)
        print(f"[png] {out} ({len(png)} bytes)")
    finally:
        with contextlib.suppress(RuntimeError, OSError):
            _req(f"/tabs/{tab}/close", {"userId": USER}, 15.0)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
