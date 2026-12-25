"""R16B 3.1 统一因子接口（factor_api）测试：三种 kind 分派 + 未登记拒绝。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("polars")
import polars as pl

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "scripts"))


def _dict_counts() -> dict[str, int]:
    """从单一真相源（registry/factor_definitions.json）取各 kind 的条目数。

    测试原先硬编码 754/433/103 等数字，每次合法扩充因子池都会误报回归。
    改为与真相源交叉校验：仍能抓「注册表漏注册 / 多注册」，但不再因扩池而红。
    """
    d = json.loads((HERE / "registry" / "factor_definitions.json").read_text(encoding="utf-8"))
    out: dict[str, int] = {"total": len(d["factors"])}
    for e in d["factors"]:
        out[e["kind"]] = out.get(e["kind"], 0) + 1
    return out


def test_registry_ids_and_reject_unregistered():
    import factor_api as fa
    exp = _dict_counts()
    assert len(fa.list_factors()) == exp["total"], (len(fa.list_factors()), exp)
    assert len(fa.list_factors("uf")) == exp["uf"]
    assert len(fa.list_factors("base")) == exp["base"]
    with pytest.raises(KeyError):
        fa.get_factor("no_such_factor_xyz")


def test_param_space_normalized():
    import factor_api as fa
    ps = fa.get_factor("tv_sma").get_param_space()
    assert {"min", "max", "step", "default"} <= set(ps["length"])
    ps2 = fa.get_factor("uf_acad_l_ami").get_param_space()
    assert ps2["window"]["default"] == 21


@pytest.fixture(scope="module")
def slice_df():
    cols = pl.read_parquet_schema(HERE.parent / "data" / "factor_values" / "2025.parquet")
    base = [c for c in cols if not c.startswith("uf_")]
    return (pl.scan_parquet(HERE.parent / "data" / "factor_values" / "2025.parquet")
            .filter(pl.col("symbol").is_in(["000001.SZ", "600000.SH"]))
            .select(base).collect())


def test_base_dispatch(slice_df):
    import factor_api as fa
    v = fa.get_factor("std_close").compute(slice_df)
    assert np.allclose(v, slice_df["close"].to_numpy())


def test_uf_dispatch_matches_panel():
    import factor_api as fa
    fid = "uf_acad_l_ami"
    df = (pl.scan_parquet(HERE.parent / "data" / "factor_values" / "2025.parquet")
          .filter(pl.col("symbol").is_in(["000001.SZ", "600000.SH", "000002.SZ"]))
          .collect())
    ref = df[fid].to_numpy()
    got = fa.get_factor(fid).compute(df.drop(fid))
    m = np.isfinite(got) & np.isfinite(ref)
    assert m.sum() > 100
    assert np.nanmax(np.abs(got[m] - ref[m])) < 1e-12


def test_tv_dispatch_matches_asset(slice_df):
    import factor_api as fa
    import tv_assets as ta
    h = fa.get_factor("tv_sma")
    a = ta.TVAsset(next(x for x in ta.ASSETS if x["id"] == h.entry["tv_origin"]))
    got = h.compute(slice_df)
    ref = a.extract_features(fa._df_to_tv_arrays(slice_df), None)
    assert np.allclose(got, ref, equal_nan=True)
