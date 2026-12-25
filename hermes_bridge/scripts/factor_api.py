"""R16B 3.1 统一因子接口：全部 627 个注册因子（uf 433 / tv 91 / base 103）走同一注册表与统一签名。

接口（每个因子一个 handle）：
  - get_factor(fid) -> FactorHandle     （未登记 id 抛 KeyError → 未登记因子被拒绝）
  - FactorHandle.extract_features(df, params=None)
  - FactorHandle.compute(df, params=None)   （extract_features 的别名）
  - FactorHandle.get_param_space() -> {name: {min,max,step,default,bucket}}
  - list_factors(kind=None) / extract_features(fids, df) 批量

后端分派（按 kind）：
  - base : 列别名（entry["aliases"][0]），df = polars.DataFrame
  - uf   : TSP 注册表 + materialize_scoring_columns（uf_* py_expr / dsl 因子），df = polars.DataFrame
  - tv   : tv_assets.TVAsset（numpy (ny, ns) 矩阵口径）; df 可以是 tv_indicators.load_ohlcv() 的 dict-of-arrays 或 polars.DataFrame
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parents[1]
PROJECT = HERE.parent
REG = HERE / "registry" / "factor_definitions.json"
DATA = PROJECT / "data"

_DICT: dict | None = None
_TV: dict | None = None
_UF_READY = False


def _dict() -> dict:
    global _DICT
    if _DICT is None:
        _DICT = json.loads(REG.read_text(encoding="utf-8"))
    return _DICT


def _tv_index() -> dict:
    """tv_asset_id -> TVAsset"""
    global _TV
    if _TV is None:
        sys.path.insert(0, str(HERE / "scripts"))
        import tv_assets as ta
        _TV = {a["id"]: ta.TVAsset(a) for a in ta.ASSETS}
    return _TV


def _ensure_uf_ready() -> None:
    """把 TSP 因子注册表装进本进程（含 v0.5.3 注册表回归的 compat 补丁）。"""
    global _UF_READY
    if _UF_READY:
        return
    sys.path.insert(0, str(PROJECT / "backend"))
    sys.path.insert(0, str(HERE / "scripts"))
    from r16_v053_registry_compat import install
    install()
    from app.services.factor_values_build import _ensure_factors_registered
    _ensure_factors_registered(DATA)
    _UF_READY = True


def list_factors(kind: str | None = None) -> list[str]:
    es = _dict()["factors"]
    return [e["id"] for e in es if kind is None or e.get("kind") == kind]


def _entry(fid: str) -> dict:
    for e in _dict()["factors"]:
        if e["id"] == fid:
            return e
    raise KeyError(f"未登记因子: {fid}")


def alias_map() -> dict[str, str]:
    """alias -> canonical（R17-4：数值重复 |ρ|>=0.99999 的因子合并为 alias）。"""
    return {e["id"]: e["alias_of"] for e in _dict()["factors"] if e.get("alias_of")}


def resolve(fid: str) -> str:
    """alias 解析到 canonical；未登记的 id 原样返回（交给 get_factor 抛 KeyError）。"""
    return alias_map().get(fid, fid)


def list_effective_factors(kind: str | None = None) -> list[str]:
    """去掉 alias 后的有效因子数（R17: 754 - 4 = 750）。"""
    am = alias_map()
    return [f for f in list_factors(kind) if f not in am]


def merged_aliases(fid: str) -> list[str]:
    return list(_entry(fid).get("merged_aliases") or [])


def redundancy_map() -> dict[str, list[str]]:
    """R17-4：|ρ|>0.8 的冗余对（词典 redundancy 字段，294 条 / 3880 对）。"""
    return {e["id"]: list(e["redundancy"]) for e in _dict()["factors"] if e.get("redundancy")}


def redundant_with(fid: str) -> list[str]:
    """与 fid 高相关（|ρ|>0.8）的因子列表。"""
    return list(_entry(fid).get("redundancy") or [])


def _normalize_params(spec: dict) -> dict:
    """把 params 统一成 {name: {min,max,step,default,bucket}}。"""
    out: dict = {}
    for k, v in (spec.get("params") or {}).items():
        if isinstance(v, dict):
            out[k] = {
                "min": v.get("min"), "max": v.get("max"), "step": v.get("step"),
                "default": v.get("default"), "bucket": v.get("bucket", "Signal"),
            }
        else:
            out[k] = {"min": None, "max": None, "step": None, "default": v, "bucket": "Signal"}
    return out


def _df_to_tv_arrays(df) -> dict:
    """polars.DataFrame → tv_indicators 风格 dict: key -> (ny, ns) float。"""

    if isinstance(df, dict):
        return df
    dates = df["date"].unique().sort().to_list()
    syms = df["symbol"].unique().sort().to_list()
    di = {d: i for i, d in enumerate(dates)}
    si = {s: i for i, s in enumerate(syms)}
    out = {}
    for col in ("open", "high", "low", "close", "volume", "amount"):
        if col not in df.columns:
            continue
        arr = np.full((len(dates), len(syms)), np.nan)
        v = df.select(["date", "symbol", col]).to_numpy()
        for d, s, x in zip(v[:, 0], v[:, 1], v[:, 2], strict=False):
            arr[di[d], si[s]] = float(x)
        out[col] = arr
    return out


class FactorHandle:
    def __init__(self, entry: dict):
        self.entry = entry
        self.id = entry["id"]
        self.kind = entry.get("kind", "uf")
        self._tv = None

    # ---- 统一三签名 ----
    def get_param_space(self) -> dict:
        if self.kind == "tv":
            tv = self._tv_asset()
            return {k: dict(v) for k, v in tv.get_param_space().items()}
        return _normalize_params(self.entry)

    def extract_features(self, df, params: dict | None = None):
        if self.kind == "tv":
            return self._tv_asset().extract_features(_df_to_tv_arrays(df), params)
        if self.kind == "base":
            alias = (self.entry.get("aliases") or [self.id])[0]
            col = alias if alias in df.columns else self.id
            return df[col].to_numpy()
        return self._uf_compute(df, params)

    def compute(self, df, params: dict | None = None):
        return self.extract_features(df, params)

    # ---- 后端 ----
    def _tv_asset(self):
        if self._tv is None:
            origin = self.entry.get("tv_origin") or self.id.removeprefix("tv_")
            idx = _tv_index()
            if origin not in idx:
                raise KeyError(f"{self.id}: tv asset {origin} 不在 ASSETS")
            self._tv = idx[origin]
        return self._tv

    def _uf_compute(self, df, params: dict | None = None):
        _ensure_uf_ready()
        from app.strategy.scoring import materialize_scoring_columns
        out = materialize_scoring_columns(df, [self.id])
        return out[self.id].to_numpy()


_HANDLES: dict[str, FactorHandle] = {}


def get_factor(fid: str) -> FactorHandle:
    if fid not in _HANDLES:
        _HANDLES[fid] = FactorHandle(_entry(fid))
    return _HANDLES[fid]


def extract_features(fids, df, params: dict | None = None) -> dict[str, np.ndarray]:
    return {f: get_factor(f).extract_features(df, params) for f in fids}
