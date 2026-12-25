"""TSP 只读客户端。

只调用面板的**查询**接口，不写任何 TSP 数据：
- GET /api/custom-signals      信号库（定义）
- GET /api/kline/daily         日K + 299 个 enrich 指标
- GET /api/screener/trading-dates  交易日历

本机回环访问不携带 Authorization 头：面板对本机「无凭据」请求放行，
而携带无效 token 反而会 401，因此这里刻意不加认证头（也不需要密钥）。
"""
from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

DEFAULT_BASE = "http://127.0.0.1:3018"


class TspError(RuntimeError):
    """TSP 调用失败（连接/状态码/解析）。"""


class TspClient:
    def __init__(self, base_url: str = DEFAULT_BASE, timeout: float = 30.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    # ── 底层 ────────────────────────────────────────────
    def _get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        url = f"{self.base_url}{path}"
        if params:
            clean = {k: v for k, v in params.items() if v not in (None, "")}
            if clean:
                url = f"{url}?{urllib.parse.urlencode(clean)}"
        req = urllib.request.Request(url, method="GET")  # 刻意不带 Authorization
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                raw = r.read()
        except urllib.error.HTTPError as e:
            detail = e.read()[:200].decode("utf-8", "replace")
            raise TspError(f"{path} HTTP {e.code}: {detail}") from e
        except urllib.error.URLError as e:
            raise TspError(f"无法连接 TSP ({self.base_url}): {e.reason}") from e
        except TimeoutError as e:  # socket.timeout 在 3.10+ 即 TimeoutError
            raise TspError(f"{path} 请求超时 ({self.timeout}s)") from e
        except OSError as e:
            raise TspError(f"{path} 连接异常: {e}") from e
        if not raw:
            return None
        try:
            return json.loads(raw)
        except ValueError as e:
            raise TspError(f"{path} 返回非 JSON: {raw[:120]!r}") from e

    # ── 业务 ────────────────────────────────────────────
    def health(self) -> bool:
        try:
            self._get("/health")
        except TspError:
            return False
        return True

    def signals(self) -> list[dict]:
        """信号库全部定义。"""
        data = self._get("/api/custom-signals")
        items = (data or {}).get("signals") if isinstance(data, dict) else data
        if not isinstance(items, list):
            raise TspError("信号库响应缺少 signals 列表")
        return items

    def daily(self, symbol: str, days: int = 60, as_of: str | None = None) -> list[dict]:
        """单标的日K（含 enrich 指标）。as_of 给定时按区间取到该日。"""
        params: dict[str, Any] = {"symbol": symbol, "days": max(days, 10)}
        if as_of:
            params = {"symbol": symbol, "start_date": _shift_days(as_of, -max(days, 10) * 2),
                      "end_date": as_of}
        data = self._get("/api/kline/daily", params)
        rows = data if isinstance(data, list) else (data or {}).get("rows") or []
        return [r for r in rows if isinstance(r, dict)]

def _shift_days(date_str: str, delta: int) -> str:
    from datetime import date, timedelta

    y, m, d = (int(x) for x in date_str.split("-"))
    return (date(y, m, d) + timedelta(days=delta)).isoformat()
