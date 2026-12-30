"""R77h：㉕ ST 排除（适配层）回归锁。

- ST 时间轴来自 Tushare namechange（PIT 安全，不用当前名称快照）
- 掩码 (date × symbol) 形状与基线一致；排除后 top50 命中 ST = 0
- 适配层 apply_st_mask 把 ST 日 score 置 NaN；ST_EXCLUDE=0 可关闭
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parents[1]
OUT = HERE / "out"


def test_st_evidence():
    d = json.loads((OUT / "r77h_st_mask.json").read_text(encoding="utf-8"))
    assert d["st_cells"] > 0
    assert d["st_picks_after"] == 0
    m = np.load(OUT / "_cache_st_mask.npy")
    assert m.shape == (d["T"], d["N"]) == (1927, 1337)


def test_apply_st_mask_zeroes_st_scores(monkeypatch):
    import sys

    sys.path.insert(0, str(HERE / "scripts"))
    import r29_candidates as r29

    score = np.ones((4, 3))
    m = np.zeros((4, 3), dtype=bool)
    m[0, 1] = True
    monkeypatch.setattr(np, "load", lambda *a, **k: m)
    monkeypatch.setenv("ST_EXCLUDE", "1")
    out = r29.apply_st_mask(score)
    assert np.isnan(out[0, 1]) and out[1, 1] == 1.0
    monkeypatch.setenv("ST_EXCLUDE", "0")
    assert np.isfinite(r29.apply_st_mask(score)[0, 1])


def test_st_history_is_pit_not_snapshot():
    import polars as pl

    h = pl.read_parquet(HERE.parent / "data" / "research" / "st_history.parquet")
    assert h.columns == ["symbol", "start_date", "end_date", "name", "is_st"]
    assert h.height > 1000
    # 同一 symbol 多条不同起止日期 → 是时间轴而不是一份快照
    assert h["symbol"].n_unique() < h.height
    assert os.path.exists(HERE.parent / "data" / "research" / "st_history.parquet")
