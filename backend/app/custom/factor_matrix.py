"""因子值矩阵后端扩展 — WebUI「因子值矩阵」tab 的只读 API。

数据源: data/research/factor_matrix_lb/{year}/lb{3,6,9,12}.parquet
        (由 scripts/build_factor_values_one.py + build_lookback_value_libs.py 构建)
meta:   data/research/factor_matrix_lb/meta.json (预聚合, 秒开)

接口:
  GET /api/custom/factor-matrix/meta            全部库概览
  GET /api/custom/factor-matrix/factors?year=&lb= 某库因子摘要(来自 meta)
  GET /api/custom/factor-matrix/values?year=&lb=&factors=&symbol=&limit=
       局部因子值(热力图/表格用, 上限 5000 行)
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from app.extensions import (
    BACKEND_EXTENSION_API_VERSION,
    BackendExtensionRegistrar,
)

EXTENSION_ID = "factor_matrix"
EXTENSION_API_VERSION = BACKEND_EXTENSION_API_VERSION


def _lb_base() -> Path:
    # backend/app/custom/factor_matrix.py -> 项目根 -> data/research/factor_matrix_lb
    root = Path(__file__).resolve().parents[3]
    return root / "data" / "research" / "factor_matrix_lb"


def _load_meta() -> dict[str, Any]:
    mf = _lb_base() / "meta.json"
    if not mf.exists():
        raise HTTPException(status_code=404, detail="meta.json 未生成")
    return json.loads(mf.read_text(encoding="utf-8"))


class FactorValuesResp(BaseModel):
    year: str
    lb: int
    columns: list[str]
    rows: int
    data: list[dict[str, Any]]


def _build_router() -> APIRouter:
    router = APIRouter(prefix="/api/custom/factor-matrix", tags=["factor-matrix"])

    @router.get("/meta")
    def meta() -> dict[str, Any]:
        return _load_meta()

    @router.get("/factors")
    def factors(
        year: str = Query(...),
        lb: int = Query(..., ge=1, le=24),
    ) -> dict[str, Any]:
        meta = _load_meta()
        key = f"{year}/lb{lb}"
        lib = meta.get("libs", {}).get(key)
        if not lib or not lib.get("exists"):
            raise HTTPException(status_code=404, detail=f"库不存在 {key}")
        return lib

    @router.get("/values")
    def values(
        year: str = Query(...),
        lb: int = Query(..., ge=1, le=24),
        factors: str = Query(..., description="逗号分隔因子 id, 最多 30"),
        symbol: str | None = Query(None),
        limit: int = Query(5000, ge=1, le=20000),
    ) -> FactorValuesResp:
        p = _lb_base() / year / f"lb{lb}.parquet"
        if not p.exists():
            raise HTTPException(status_code=404, detail=f"库不存在 {year}/lb{lb}")
        names = [f.strip() for f in factors.split(",") if f.strip()][:30]
        if not names:
            raise HTTPException(status_code=400, detail="factors 为空")
        import polars as pl

        cols = ["symbol", "date"] + names
        try:
            df = pl.read_parquet(p, columns=cols)
        except Exception as exc:  # pragma: no cover
            raise HTTPException(status_code=400, detail=f"列不存在: {exc}") from exc
        if symbol:
            df = df.filter(pl.col("symbol") == symbol)
        if limit and df.height > limit:
            df = df.tail(limit)
        out = df.to_dicts()
        return FactorValuesResp(year=year, lb=lb, columns=names,
                                rows=len(out), data=out)

    return router


def setup(registrar: BackendExtensionRegistrar) -> None:
    registrar.include_router(_build_router())