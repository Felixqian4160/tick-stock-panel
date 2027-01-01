"""Tushare Pro 数据源 provider (官方 tushare SDK)。

实现 daily 与 adj_factor 两个数据集, 映射为 TSP 内部归一化 schema。

单位对齐 TickFlow 口径(供下游共用):
    daily:  Tushare vol(手) x 100 -> volume(股); amount(千元) x 1000 -> amount(元)
    adj:    Tushare adj_factor 为累积因子, 这里按相邻交易日差分还原为单事件比值。

凭据: 见 creds.py (CRED_FIELD 读本地密钥库, CRED_ENV 回退环境变量)。
"""

from __future__ import annotations

import logging
import time
from datetime import datetime, date, timedelta
from pathlib import Path
from typing import Any

import polars as pl

import pandas as pd  # tushare SDK 依赖, 用于日期解析

from app.data_providers.base import ProviderRequestError
from app.data_providers.normalizer import normalize_adj_factors, normalize_daily
from app.market_time import cn_now
from app.plugins.tushare.creds import CRED_ENV, CRED_FIELD

logger = logging.getLogger(__name__)

# 财务接口限频: 免费档 200 次/分钟, 按 150 次/分钟排程 → 0.4s/次
_FINANCIAL_CALL_SLEEP = 0.4

_DATASETS = ('daily', 'adj_factor', 'financial', 'realtime')

# 单只单次请求最小间隔(秒)
_MIN_INTERVAL = 0.32
# 除权因子差分基准回看天数 (增量窗口需前推取 cum[t-1])
_ADJ_LOOKBACK_DAYS = 15


class _TushareConfig:
    """轻量 config shim, 让 custom loader 的 provider_has_dataset / list_sources 能识别本 provider。"""

    def __init__(self) -> None:
        self.name = "tushare"
        self.display_name = "Tushare"
        self.datasets = {name: {} for name in _DATASETS}
        self.path = None
        self.builtin = True


def get_api_key() -> str:
    from app import secrets_store

    return secrets_store.get_env_backed_secret(CRED_FIELD, CRED_ENV)


_RAW_SINK = None


def set_raw_sink(fn) -> None:
    """注册源站原样层的落盘钩子 (signature: fn(raw_frame) -> int)。

    两层契约: 拉取到的源站帧在派生 TSP 契约列之前先交给该钩子原样落盘，
    保证 data/kline_daily_raw/ 始终是"数据源给什么就存什么"。
    """
    global _RAW_SINK
    _RAW_SINK = fn


def availability() -> tuple[bool, str]:
    """loader 启动自检: 凭据已配置(secrets.json 或 .env)才注册为可切换数据源。不抛异常。"""
    if get_api_key():
        return True, 'ok'
    return False, f'缺少凭据(可在下方输入框直接填写,或配置环境变量 {CRED_ENV})'


def probe_api_key(candidate: str) -> tuple[bool, str]:
    """用候选凭据实探一次日线接口(先探后存)。不落盘。"""
    try:
        import tushare as ts
    except ImportError as e:
        return False, f'tushare SDK 未安装: {e}'
    try:
        pro = ts.pro_api(candidate)
        df = pro.daily(ts_code='000001.SZ', start_date='20260101', end_date='20260110')
        rows = 0 if df is None else len(df)
    except Exception as e:  # noqa: BLE001
        msg = str(e)
        low = msg.lower()
        if 'token' in low or '权限' in msg or '积分' in msg or '对不起' in msg:
            return False, f'凭据无效或权限不足: {msg[:200]}'
        return False, f'探测失败(网络或服务端): {msg[:200]}'
    if rows == 0:
        return False, '凭据可用但未取到样本数据'
    return True, 'ok'


class _Throttle:
    """串行限速器: 保证相邻请求间隔 >= min_interval。"""

    def __init__(self, min_interval: float = _MIN_INTERVAL) -> None:
        self._min = min_interval
        self._last = 0.0

    def wait(self) -> None:
        now = time.monotonic()
        gap = self._last + self._min - now
        if gap > 0:
            time.sleep(gap)
        self._last = time.monotonic()


def _yyyymmdd(dt: datetime | None) -> str | None:
    return dt.strftime('%Y%m%d') if dt else None


def _symbol_ok(sym: str) -> str:
    """TSP 内部 symbol 即 ts_code 形态 (000001.SZ), 透传; 大小写与空格清理。"""
    return sym.strip().upper()


def _to_float(v) -> float | None:
    """Tushare 数值列 → float | None (处理 NaN/空串)。"""
    if v is None:
        return None
    try:
        import math
        f = float(v)
        return None if math.isnan(f) else f
    except (TypeError, ValueError):
        return None


def _fmt_period(v) -> str | None:
    """YYYYMMDD 数字/字符串 → YYYY-MM-DD (供 financial_sync 排序)。"""
    if v is None or v == "":
        return None
    s = str(v).split(".")[0]
    if len(s) == 8 and s.isdigit():
        return f"{s[:4]}-{s[4:6]}-{s[6:8]}"
    return s


def _to_qt_code(ts_code: str) -> str | None:
    """000001.SZ → sz000001 / 600519.SH → sh600519 (腾讯源代码格式)。"""
    try:
        code, mkt = ts_code.split(".")
        code = code.strip()
        mkt = mkt.strip().upper()
        if mkt in ("SH", "SS"):
            return f"sh{code}"
        if mkt == "SZ":
            return f"sz{code}"
        if mkt == "BJ":
            return f"bj{code}"
    except ValueError:
        pass
    return None


def _parse_qt_line(line: str, fetched_ms: int) -> dict | None:
    """解析腾讯实时单行 → realtime record。无法识别代码返回 None。"""
    try:
        prefix, body = line.split('="', 1)
        symbol = prefix.split("_", 1)[1].strip().rstrip(";")
        f = body.rstrip('";').split("~")
        if len(f) < 38:
            return None
        last = _to_float(f[3])
        prev = _to_float(f[4])
        if last is None or prev is None:
            return None
        open_p = _to_float(f[5])
        high = _to_float(f[33])
        low = _to_float(f[34])
        vol_hand = _to_float(f[36])       # 手
        amount_wan = _to_float(f[37])     # 万元
        # 还原 ts_code (sh600519 → 600519.SH)
        # 源站原始字符串 (sh600519 / sz000001) 保留为 symbol_raw, 不要丢弃 ——
        # 它是和源站对账的唯一凭据; symbol 是翻译后符合 TSP 契约的写法。
        mkt = symbol[:2].lower()
        code = symbol[2:]
        ts_code = f"{code}.{'SH' if mkt == 'sh' else 'SZ' if mkt == 'sz' else 'BJ'}"
        return {
            "symbol": ts_code,
            "symbol_raw": symbol,     # 源站原始字符串, 不动
            "quote_ts": fetched_ms,
            "last_price": last,
            "prev_close": prev,
            "open": open_p,
            "high": high,
            "low": low,
            "volume": (vol_hand * 100.0) if vol_hand is not None else None,  # 手 → 股 (契约)
            "vol_hand": vol_hand,                                            # 源站原始手, 留档
            "amount": (amount_wan * 10_000.0) if amount_wan is not None else None,  # 万 → 元 (契约)
            "amount_wan": amount_wan,                                        # 源站原始万元, 留档
        }
    except Exception:  # noqa: BLE001
        return None


class TushareProvider:
    """Tushare Pro 数据源 (SDK)。datasets: daily / adj_factor。"""

    name = "tushare"
    display_name = "Tushare"

    def __init__(self, config: Any | None = None) -> None:
        self.config = config if config is not None else _TushareConfig()
        self._pro = None
        self._throttle = _Throttle()

    def close(self) -> None:
        self._pro = None

    def _client(self):
        if self._pro is None:
            cred = get_api_key()
            if not cred:
                raise ProviderRequestError(
                    "Tushare 凭据未配置: 请在设置页填写, 或配置环境变量"
                )
            import tushare as ts

            self._pro = ts.pro_api(cred)
        return self._pro

    @property
    def datasets(self) -> dict:
        return {name: {} for name in _DATASETS}

    # ---- 财务字段映射 (Tushare 列名 -> TSP canonical) ----
    _INCOME_MAP = {
        "total_revenue": "revenue",
        "oper_cost": "operating_cost",
        "sell_exp": "selling_expense",
        "admin_exp": "admin_expense",
        "rd_exp": "rd_expense",
        "operate_profit": "operating_profit",
        "fin_exp": "financial_expense",
        "total_profit": "total_profit",
        "income_tax": "income_tax",
        "n_income": "net_income",
        "n_income_attr_p": "net_income_attributable",
        "basic_eps": "basic_eps",
    }
    _BALANCE_MAP = {
        "total_assets": "total_assets",
        "total_cur_assets": "total_current_assets",
        "total_nca": "total_non_current_assets",
        "money_cap": "cash_and_equivalents",
        "accounts_receiv": "accounts_receivable",
        "total_liab": "total_liabilities",
        "total_hldr_eqy_exc_min_int": "total_equity",
    }
    _CASHFLOW_MAP = {
        "n_cashflow_act": "net_operating_cash_flow",
        "n_cashflow_inv_act": "net_investing_cash_flow",
        "n_cash_flows_fnc_act": "net_financing_cash_flow",
        "c_pay_acq_const_fiolta": "capex",
        "n_incr_cash_cash_equ": "net_cash_change",
    }
    # 财务指标 (fina_indicator) canonical 映射
    _METRICS_MAP = {
        "roe": "roe",
        "roa": "roa",
        "grossprofit_margin": "gross_margin",   # 百分比口径 (gross_margin 是金额, 误用)
        "netprofit_margin": "net_margin",
        "debt_to_assets": "debt_to_asset_ratio",
        "tr_yoy": "revenue_yoy",
        "netprofit_yoy": "net_income_yoy",
        "ocf_to_sales": "operating_cash_to_revenue",
        "current_ratio": "current_ratio",
        "quick_ratio": "quick_ratio",
        "eps": "basic_eps",
        "bps": "bps",
    }
    _STMT_API = {
        "income": "income",
        "balance_sheet": "balancesheet",
        "cash_flow": "cashflow",
    }
    _STMT_MAP = {
        "income": _INCOME_MAP,
        "balance_sheet": _BALANCE_MAP,
        "cash_flow": _CASHFLOW_MAP,
    }

    def get_daily(
        self,
        symbols: list[str],
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        asset_type: str = "stock",  # noqa: ARG002
        on_chunk_done=None,
    ) -> pl.DataFrame:
        """按交易日批量拉取日线 (一次一天全市场, 比逐只快 ~600 倍)。

        Tushare daily/adj_factor 均支持 trade_date 参数, 单次返回全市场 ~5600 行。
        先用 trade_cal 取区间内交易日, 再逐日拉取并按 symbols 过滤。
        """
        pro = self._client()
        s, e = _yyyymmdd(start_time), _yyyymmdd(end_time)
        if not s or not e:
            s = e = None

        days = self._trading_days(pro, s, e)
        if not days:
            logger.warning("tushare daily: 区间 %s~%s 无交易日", s, e)
            return pl.DataFrame()

        wanted = {_symbol_ok(x) for x in symbols} if symbols else None
        frames: list[pl.DataFrame] = []
        failed: list[str] = []
        total = len(days)

        for i, d in enumerate(days, 1):
            self._throttle.wait()
            try:
                df = pro.daily(trade_date=d)
            except Exception as exc:  # noqa: BLE001
                failed.append(f"{d}: {exc}")
                logger.warning("tushare daily %s 失败: %s", d, exc)
                if on_chunk_done:
                    on_chunk_done(i, total)
                continue
            if df is None or df.empty:
                if on_chunk_done:
                    on_chunk_done(i, total)
                continue

            work = df.copy()
            # 源站原样层先落盘 (ts_code/trade_date/vol手/amount千元/pre_close/...),
            # 之后才在下面派生 TSP 契约列 —— 顺序不能反, 反了就丢了源站口径。
            if _RAW_SINK is not None:
                try:
                    _RAW_SINK(work.copy())
                except Exception as exc:  # noqa: BLE001
                    logger.warning("源站层落盘失败 (不影响契约层): %s", exc)
            if wanted is not None:
                work = work[work["ts_code"].str.upper().isin(wanted)]
                if work.empty:
                    if on_chunk_done:
                        on_chunk_done(i, total)
                    continue

            # YYYYMMDD 字符串 -> date 对象 (normalize_daily 内部 cast(pl.Date) 需要真实日期)
            work["trade_date"] = pd.to_datetime(
                work["trade_date"].astype(str), format="%Y%m%d"
            ).dt.date
            # 原始字段保持原样, 另加翻译字段匹配 TSP 契约。
            # 此前是就地覆盖 (vol 手 *100 直接改写回同名列), 原始口径丢失,
            # 事后无法核对到底是源错了还是换算错了。
            #   vol_hand   手      —— 源站原始值, 不动
            #   amount_kcny 千元    —— 源站原始值, 不动
            #   volume     股      —— 翻译字段, 对齐 TSP 契约
            #   amount     元      —— 翻译字段, 对齐 TSP 契约
            work = work.rename(
                columns={
                    "ts_code": "symbol",
                    "vol": "vol_hand",
                    "amount": "amount_kcny",
                }
            )
            if "vol_hand" in work.columns:
                work["volume"] = work["vol_hand"].astype(float) * 100.0  # 手 -> 股
            if "amount_kcny" in work.columns:
                work["amount"] = work["amount_kcny"].astype(float) * 1000.0  # 千元 -> 元

            frames.append(normalize_daily(work, source=self.name))
            if on_chunk_done:
                on_chunk_done(i, total)

        if failed:
            logger.warning(
                "tushare daily %d/%d 交易日失败: %s", len(failed), total, failed[:5]
            )
        if not frames:
            if failed and len(failed) == total:
                raise ProviderRequestError(
                    f"Tushare daily 全部失败 ({total} 日): {failed[0]}"
                )
            return pl.DataFrame()
        return pl.concat(frames, how="diagonal_relaxed")

    def _trading_days(self, pro, start: str | None, end: str | None) -> list[str]:
        """取区间内交易日 (降序, Tushare 默认返回降序)。缺失区间时回退近 30 天。"""
        if not start or not end:
            end = end or datetime.now().strftime("%Y%m%d")
            start = start or (datetime.now() - timedelta(days=30)).strftime("%Y%m%d")
        self._throttle.wait()
        try:
            cal = pro.trade_cal(exchange="SSE", start_date=start, end_date=end)
        except Exception as e:  # noqa: BLE001
            logger.warning("tushare trade_cal 失败: %s", e)
            return []
        if cal is None or cal.empty:
            return []
        open_days = cal[cal["is_open"] == 1]["cal_date"].astype(str).tolist()
        return sorted(open_days)

    def iter_daily(self, *args, **kwargs):
        """分批接口, 逐标的产出 (供历史同步逐批落盘)。"""
        symbols = args[0] if args else kwargs.get("symbols", [])
        df = self.get_daily(
            symbols,
            start_time=kwargs.get("start_time"),
            end_time=kwargs.get("end_time"),
            asset_type=kwargs.get("asset_type", "stock"),
            on_chunk_done=kwargs.get("on_chunk_done"),
        )
        if not df.is_empty():
            yield df

    def get_adj_factors(
        self,
        symbols: list[str],
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        asset_type: str = "stock",  # noqa: ARG002
        on_chunk_done=None,
    ) -> pl.DataFrame:
        """拉除权因子 (按交易日批量, 累积因子 -> 单事件比值)。

        Tushare adj_factor 是累积复权因子, TickFlow ex_factor 是单事件比值,
        因此 ex[t] = cum[t]/cum[t-1] —— 必须按 stock 分组做 shift, 不能跨股票。
        按 trade_date 批量拉 (一天全市场 ~5586 行), 比逐只快数百倍。
        """
        pro = self._client()
        s, e = _yyyymmdd(start_time), _yyyymmdd(end_time)
        if not s or not e:
            s = e = None

        # 增量窗口只有 1 天时无法算差分, 必须往前扩展取基准日
        # (cum[t]/cum[t-1]): 区间起点前推 _ADJ_LOOKBACK_DAYS 天, 算完再裁掉。
        # 否则每天独立调用都只剩第一天, ex_factor 恒为 1.0, 全部除权事件丢失。
        calc_s = s
        if s and e:
            calc_s = (datetime.strptime(s, "%Y%m%d") - timedelta(days=_ADJ_LOOKBACK_DAYS)).strftime("%Y%m%d")

        days = self._trading_days(pro, calc_s, e)
        if not days:
            logger.warning("tushare adj_factor: 区间 %s~%s 无交易日", s, e)
            return pl.DataFrame()

        wanted = {_symbol_ok(x) for x in symbols} if symbols else None
        chunks: list = []
        failed: list[str] = []
        total = len(days)

        for i, d in enumerate(days, 1):
            self._throttle.wait()
            try:
                df = pro.adj_factor(trade_date=d)
            except Exception as exc:  # noqa: BLE001
                failed.append(f"{d}: {exc}")
                logger.warning("tushare adj_factor %s 失败: %s", d, exc)
                if on_chunk_done:
                    on_chunk_done(i, total)
                continue
            if df is None or df.empty:
                if on_chunk_done:
                    on_chunk_done(i, total)
                continue
            if wanted is not None:
                df = df[df["ts_code"].str.upper().isin(wanted)]
            if not df.empty:
                chunks.append(df)
            if on_chunk_done:
                on_chunk_done(i, total)

        if failed:
            logger.warning(
                "tushare adj_factor %d/%d 交易日失败: %s", len(failed), total, failed[:5]
            )
        if not chunks:
            return pl.DataFrame()

        # 合并全区间, 按 (股票, 日期) 排序后分组算差分
        merged = pd.concat(chunks, ignore_index=True)
        merged["trade_date"] = pd.to_datetime(
            merged["trade_date"].astype(str), format="%Y%m%d"
        )
        merged = merged.sort_values(["ts_code", "trade_date"]).reset_index(drop=True)
        merged["ex_factor"] = (
            merged.groupby("ts_code")["adj_factor"]
            .transform(lambda s: s / s.shift(1).fillna(s.iloc[0] if len(s) else 1.0))
        )
        merged["trade_date"] = merged["trade_date"].dt.date
        merged = merged.rename(columns={"ts_code": "symbol"})
        # 源站累积 adj_factor 原样保留 (拉下来的字段不动), ex_factor 是派生的事件比值。
        # 早前这里 drop 了 adj_factor, 导致事后无法用源站值复核复权。

        # 裁掉为算差分而前推的基准区间, 只返回请求窗口内的事件
        if s:
            req_start = datetime.strptime(s, "%Y%m%d").date()
            merged = merged[merged["trade_date"] >= req_start]

        return normalize_adj_factors(merged, source=self.name)

    # ---- 未实现的能力 (自动回退 TickFlow) ----
    def get_realtime(self) -> list[dict]:
        """全市场实时快照 (腾讯源 qt.gtimg.cn, 免费/无积分/无凭据)。

        Tushare 官方 rt_k 需更高积分档; 腾讯源是等效替代(1-3s 延迟)。
        无参调用: 从标的池(instruments)取全市场代码, 分批拉腾讯实时。
        失败软返回空列表(不阻断 quote_service 轮询)。
        """
        symbols = self._realtime_universe()
        return self._fetch_realtime_qt(symbols)

    def _realtime_universe(self) -> list[str]:
        """取全市场标的池 (读 instruments.parquet, 与 pipeline 同步的 ~5896 只)。"""
        try:
            from app.config import settings

            path = Path(settings.data_dir) / "instruments" / "instruments.parquet"
            if not path.exists():
                logger.warning("tushare realtime: instruments.parquet 不存在 %s", path)
                return []
            df = pl.read_parquet(path, columns=["symbol"])
            return df["symbol"].unique().to_list()
        except Exception as e:  # noqa: BLE001
            logger.warning("tushare realtime 标的池读取失败: %s", e)
            return []

    def _fetch_realtime_qt(self, symbols: list[str] | None = None, batch: int = 80) -> list[dict]:
        """腾讯实时快照。symbols 为空时返回空(调用方通常传全市场标的池)。"""
        import urllib.request

        if not symbols:
            return []
        codes = [_to_qt_code(_symbol_ok(s)) for s in symbols]
        codes = [c for c in codes if c]
        records: list[dict] = []
        fetched_ms = int(time.time() * 1000)
        dropped = 0

        for i in range(0, len(codes), batch):
            chunk = codes[i:i + batch]
            url = "http://qt.gtimg.cn/q=" + ",".join(chunk)
            try:
                req = urllib.request.Request(url, headers={"Referer": "http://gu.qq.com"})
                raw = urllib.request.urlopen(req, timeout=10).read().decode("gbk")
            except Exception as exc:  # noqa: BLE001
                logger.warning("tushare realtime 腾讯源批次失败: %s", exc)
                continue
            for line in raw.strip().splitlines():
                rec = _parse_qt_line(line, fetched_ms)
                if rec is None:
                    dropped += 1
                else:
                    records.append(rec)

        logger.info("tushare 实时行情(腾讯源)完成: %d 条(丢弃 %d 行)", len(records), dropped)
        return records

    def get_minute(self, *args, **kwargs) -> pl.DataFrame:  # noqa: D401
        return pl.DataFrame()

    def iter_minute(self, *args, **kwargs):  # noqa: D401
        return iter([])

    def get_depth_batch(self, symbols: list[str]) -> dict[str, dict]:  # noqa: D401
        return {}

    def get_financials(self, table: str, symbols: list[str], latest_only: bool = True, **kwargs) -> pl.DataFrame:
        """财务数据: table ∈ {income, balance_sheet, cash_flow, metrics, shares}.

        Returns a DataFrame with `symbol`, `period_end`, `report_date` columns
        plus table-specific financial line items (canonical TSP names).

        性能/限频: Tushare 免费档财务接口**不支持 period 批量**(报 "必填参数, ts_code"),
        `income_vip` 无权限, 只能逐只 ts_code 调用, 上限 200 次/分钟。
        因此必须严格限速 + 限频退避重试, 否则 5800 只会有 90% 请求失败且不报错。
        """
        if table not in self._STMT_API and table != "metrics" and table != "shares":
            return pl.DataFrame()

        total = len(symbols)
        if total == 0:
            return pl.DataFrame()
        # 全量拉取的预估耗时: 5800 只 / (200 次/分钟) ≈ 29 分钟
        self._fin_rate_limit(total)

        frames: list[pl.DataFrame] = []
        for idx, sym in enumerate(symbols, 1):
            if idx % 50 == 0:
                logger.info("tushare financials %s %d/%d", table, idx, total)
            frames.append(self._fetch_financial_one(pro=self._client(), table=table,
                                                    sym=sym, latest=latest_only))
            time.sleep(_FINANCIAL_CALL_SLEEP)
        non_empty = [f for f in frames if not f.is_empty()]
        if not non_empty:
            return pl.DataFrame()
        return pl.concat(non_empty, how="vertical_relaxed")

    def _fin_rate_limit(self, total: int) -> None:
        """财务接口限频预算: 200 次/分钟, 保守按 150 次/分钟排程。"""
        if total <= 0:
            return
        est_min = total / 150.0
        if est_min >= 1.0:
            logger.warning("tushare financials 逐只拉取 %d 只, 预计 %.0f 分钟 (免费档限频)", total, est_min)

    def _fetch_financial_by_period(self, table: str, period: str) -> pl.DataFrame:
        """按报告期拉全市场一期财务数据 (需 VIP 权限, 免费档不可用)。"""
        pro = self._client()
        try:
            if table in self._STMT_API:
                api = self._STMT_API[table]
                field_map = self._STMT_MAP[table]
                raw = getattr(pro, api)(period=period)
                if raw is None or raw.empty:
                    return pl.DataFrame()
                return self._normalize_financial_frame(raw, field_map)
            if table == "metrics":
                raw = pro.fina_indicator(period=period)
                if raw is None or raw.empty:
                    return pl.DataFrame()
                return self._normalize_metrics_frame(raw)
            return pl.DataFrame()
        except Exception as e:
            logger.warning("tushare financials %s period=%s: %s", table, period, e)
            return pl.DataFrame()

    def _normalize_financial_frame(self, raw, field_map: dict) -> pl.DataFrame:
        rows: list[dict] = []
        for _, r in raw.iterrows():
            sym = str(r.get("ts_code") or "").upper()
            if not sym:
                continue
            row: dict = {
                "symbol": sym,
                "period_end": _fmt_period(r.get("end_date")),
                "report_date": _fmt_period(r.get("ann_date")),
            }
            for src, dst in field_map.items():
                row[dst] = _to_float(r.get(src))
            rows.append(row)
        return pl.DataFrame(rows) if rows else pl.DataFrame()

    def _normalize_metrics_frame(self, raw) -> pl.DataFrame:
        rows: list[dict] = []
        for _, r in raw.iterrows():
            sym = str(r.get("ts_code") or "").upper()
            if not sym:
                continue
            row: dict = {
                "symbol": sym,
                "period_end": _fmt_period(r.get("end_date")),
                "report_date": _fmt_period(r.get("ann_date")),
            }
            for src, dst in self._METRICS_MAP.items():
                row[dst] = _to_float(r.get(src))
            rows.append(row)
        return pl.DataFrame(rows) if rows else pl.DataFrame()

    @staticmethod
    def _recent_periods(count: int) -> list[str]:
        """最近 count 个已结束报告期, 新→旧 (YYYYMMDD)。"""
        today = date.today()
        out: list[str] = []
        y, m = today.year, today.month
        # 报告期月份: 3/31, 6/30, 9/30, 12/31
        for _ in range(count + 4):
            for mm, dd in ((12, 31), (9, 30), (6, 30), (3, 31)):
                if (mm, dd) < (m, today.day):
                    p = f"{y}{mm:02d}{dd:02d}"
                    if p not in out:
                        out.append(p)
                    if len(out) >= count:
                        return out
            y -= 1
            m = 12
        return out[:count]

    def _fetch_financial_one(self, pro, table: str, sym: str, latest: bool) -> pl.DataFrame:
        try:
            if table in self._STMT_API:
                api = self._STMT_API[table]
                field_map = self._STMT_MAP[table]
                raw = getattr(pro, api)(ts_code=sym)
                if raw is None or raw.empty:
                    return pl.DataFrame()
                if latest:
                    raw = raw.head(1)
                return self._normalize_financial(sym, raw, field_map)
            if table == "metrics":
                raw = pro.fina_indicator(ts_code=sym)
                if raw is None or raw.empty:
                    return pl.DataFrame()
                if latest:
                    raw = raw.head(1)
                return self._normalize_metrics(sym, raw)
            if table == "shares":
                return self._fetch_shares_one(pro, sym, latest)
            return pl.DataFrame()
        except Exception as e:
            logger.warning("tushare financials %s %s: %s", table, sym, e)
            return pl.DataFrame()

    def _normalize_financial(self, sym: str, raw, field_map: dict) -> pl.DataFrame:
        rows: list[dict] = []
        for _, r in raw.iterrows():
            row: dict = {
                "symbol": sym,
                "period_end": _fmt_period(r.get("end_date")),
                "report_date": _fmt_period(r.get("ann_date")),
            }
            for src, dst in field_map.items():
                row[dst] = _to_float(r.get(src))
            rows.append(row)
        return pl.DataFrame(rows)

    def _normalize_metrics(self, sym: str, raw) -> pl.DataFrame:
        rows: list[dict] = []
        for _, r in raw.iterrows():
            row: dict = {
                "symbol": sym,
                "period_end": _fmt_period(r.get("end_date")),
                "report_date": _fmt_period(r.get("ann_date")),
            }
            for src, dst in self._METRICS_MAP.items():
                row[dst] = _to_float(r.get(src))
            rows.append(row)
        return pl.DataFrame(rows)

    def _fetch_shares_one(self, pro, sym: str, latest: bool) -> pl.DataFrame:
        """流通股本历史。

        pro.stk_capchange 已在当前 Tushare API 下线(报"请指定正确的接口名"),
        改用 pro.daily_basic 的 float_share(每日流通股本快照)。

        下游 share_capital.apply_historical_float_shares 严格要求 announce_date
        (CONTRIBUTING §3.4: 缺失则放弃历史回退, 防年报公告前提前生效的未来函数)。
        daily_basic 无公告日, 故以股本生效交易日近似 announce_date —— 股本变动
        公告通常早于生效日, 用生效日会使新股本偏晚(而非偏早)参与回退, 是保守方向,
        不引入未来函数。

        按季度末交易日采样以控制表体积(逐日全量会使 5894 股膨胀到千万行)。
        列名对齐下游: float_shares (非 total_shares)。
        """
        raw = pro.daily_basic(ts_code=sym, fields="ts_code,trade_date,float_share")
        if raw is None or raw.empty:
            return pl.DataFrame()
        raw = raw.sort_values("trade_date").reset_index(drop=True)
        # 每季度(Q1..Q4)最后一个交易日 = 该期流通股本代表点
        quarter = raw["trade_date"].str[:4] + "Q" + (
            (raw["trade_date"].str[4:6].astype(int) - 1) // 3 + 1
        ).astype(str)
        sampled = raw.assign(_q=quarter).groupby("_q", sort=True).tail(1)
        if latest:
            sampled = sampled.tail(1)
        rows: list[dict] = []
        for _, r in sampled.iterrows():
            rows.append({
                "symbol": sym,
                "period_end": _fmt_period(r.get("trade_date")),
                "float_shares": _to_float(r.get("float_share")),
                # 生效交易日近似公告日(保守偏晚, 见 docstring)
                "announce_date": _fmt_period(r.get("trade_date")),
            })
        return pl.DataFrame(rows)

    # ---- 设置页试拉 ----
    def test_dataset(self, dataset: str, symbols: list[str] | None = None) -> dict:
        syms = [s for s in (symbols or [])][:3] or ["000001.SZ"]
        try:
            if dataset == "daily":
                df = self.get_daily(syms, cn_now() - timedelta(days=30), cn_now())
            elif dataset == "adj_factor":
                df = self.get_adj_factors(
                    syms, cn_now() - timedelta(days=120), cn_now()
                )
            elif dataset == "financial":
                df = self.get_financials("income", syms, latest_only=True)
            elif dataset == "realtime":
                recs = self._fetch_realtime_qt([s for s in (symbols or [])][:5] or ["600519.SH"])
                return {
                    "provider": self.name,
                    "dataset": "realtime",
                    "rows": len(recs),
                    "columns": list(recs[0].keys()) if recs else [],
                    "preview": recs[:5],
                }
            else:
                return {
                    "provider": self.name, "dataset": dataset, "rows": 0,
                    "error": f"Tushare 插件未接入 {dataset} 数据集(自动回退 TickFlow)",
                }
        except Exception as e:  # noqa: BLE001
            return {"provider": self.name, "dataset": dataset, "rows": 0, "error": str(e)}

        head = df.head(5).to_dicts()
        for row in head:
            for k, v in list(row.items()):
                if isinstance(v, (date, datetime)):
                    row[k] = v.isoformat()
        return {
            "provider": self.name,
            "dataset": dataset,
            "rows": df.height,
            "columns": df.columns,
            "preview": head,
        }
