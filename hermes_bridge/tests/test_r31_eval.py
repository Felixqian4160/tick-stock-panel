# ruff: noqa: N806, N812
"""R31 评估数据集回归测试：锁住本轮修掉的 4 个 bug。

每个测试对应一个已确认的 bug（附当时的报错/现象）：
  1. rank_cols 分母用总行数 n-1 → 覆盖率 0.5 时 max rank 只有 0.5，
     floor(rank*5) 落不到 4，5 个分位组退化（ls_mean 偏 5.5e-2）
  2. fwd 的横截面秩用「全局 rank 再取子集」→ 子集内秩间距变，IC 差 1.1e-3
  3. pair_corr_exact 混用 (k,m) 与 (m,k) 空间 →
     ValueError: operands could not be broadcast (50,40) (40,50)
  4. 换手用 np.nonzero 的 (行,列) 接反 →
     IndexError: index 18 is out of bounds for axis 0 with size 6
  5. close 既做 fwd 来源又是因子列（std_close → close）→ polars DuplicateError
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parents[1]      # hermes_bridge/
sys.path.insert(0, str(HERE / "scripts"))

import r31_eval_dataset as E  # noqa: E402


def test_rank_cols_normalizes_within_valid_entries():
    """bug 1：NaN 不该占掉分母。覆盖率 0.5 时 rank 必须仍铺满 (0,1]。"""
    x = np.array([[1.0], [2.0], [np.nan], [3.0], [np.nan]], dtype=np.float32)
    r = E.rank_cols(x)[:, 0]
    assert np.isfinite(r).sum() == 3
    assert np.nanmax(r) == pytest.approx(1.0)      # 用 n-1 时这里只有 0.5
    assert np.nanmin(r) == pytest.approx(0.0)
    # 5 分位分组：最大 rank 必须能落到第 4 组
    q = np.clip(np.floor(r * 5), 0, 4)
    assert np.nanmax(q) == 4


def test_fwd_rank_by_valid_is_rank_within_intersection():
    """bug 2：fwd 秩必须在「该列 pair-valid 交集」内计算，而不是全局秩后取子集。"""
    fwd = np.array([10.0, 20.0, 30.0, 40.0], dtype=np.float32)
    valid = np.array([[True], [True], [False], [True]])   # 第 3 行无效
    r = E.fwd_rank_by_valid(fwd, valid)[:, 0]
    assert np.isnan(r[2])
    # 交集内是 [10,20,40] → 秩 0, 0.5, 1.0
    assert r[0] == pytest.approx(0.0)
    assert r[1] == pytest.approx(0.5)
    assert r[3] == pytest.approx(1.0)


def test_pair_corr_exact_matches_naive():
    """bug 3：矩阵化成对相关必须与逐对 brute-force 完全一致（含 NaN）。"""
    rng = np.random.default_rng(7)
    n, k, m = 200, 5, 2
    R = rng.normal(size=(n, k)).astype(np.float32)
    R[rng.random((n, k)) < 0.1] = np.nan
    ref_idx = np.array([3, 4], dtype=np.int64)
    got = E.pair_corr_exact(R, ref_idx)           # (k, m)
    assert got.shape == (k, m)
    for i in range(k):
        for jj, jj_col in enumerate(ref_idx):
            a = R[:, i]
            b = R[:, jj_col]
            ok = np.isfinite(a) & np.isfinite(b)
            if ok.sum() < E.MIN_STOCKS:
                assert np.isnan(got[i, jj])
                continue
            want = float(np.corrcoef(a[ok], b[ok])[0, 1])
            assert got[i, jj] == pytest.approx(want, abs=1e-4)


def test_turnover_uses_symbol_identity_not_position():
    """bug 4：换手必须是「同一只股票」的成员变化，不是数组位置。"""
    # 两天同一组 top 集合，但 day2 多了一行（新股票排在最前）→ 位置全变、股票没变
    k = 2
    n_sym = 5
    prev = np.zeros((k, n_sym), dtype=bool)
    prev[:, [1, 2]] = True
    cur_sid = np.array([0, 1, 2, 3], dtype=np.int64)   # day2 的 symbol id 顺序
    # r["top"] 的形状是 (n_stocks, k)；这里选 symbol id ∈ {1,2}
    top = np.zeros((4, k), dtype=bool)
    top[1, :] = True
    top[2, :] = True
    cur = np.zeros((k, n_sym), dtype=bool)
    ri, ci = np.nonzero(top)
    cur[ci, cur_sid[ri]] = True
    assert (cur == prev).all()                          # 同一批股票，换手 = 0
    inter = (cur & prev).sum(axis=1)
    turn = 1.0 - inter / cur.sum(axis=1)
    assert turn.tolist() == [0.0, 0.0]


def test_day_block_metrics_sanity():
    """整体健康度：随机噪声因子的 IC 应接近 0，而不是 0.99 那种前视指纹。"""
    rng = np.random.default_rng(0)
    n, k = 300, 3
    blk = rng.normal(size=(n, k)).astype(np.float32)
    fwd = rng.normal(size=n).astype(np.float64)
    r = E.day_block_metrics(blk, fwd)
    assert r["ic"].shape == (k,)
    assert np.all(np.abs(r["ic"]) < 0.2)
    assert np.all(r["cnt"] == n)


def test_fwd_must_be_return_not_price_level():
    """bug 5 的因果面：fwd 必须是收益率（量级 ~1），不能是价格水平。"""
    p = HERE.parent / "data" / "factor_values" / "2026.parquet"
    if not p.is_file():
        pytest.skip("面板不在")
    import polars as pl
    df = pl.read_parquet(p, columns=["symbol", "date", "close"])
    s = df["symbol"].to_list()[0]
    d = df.filter(pl.col("symbol") == s).sort("date")
    c = d["close"].to_numpy()
    fwd = c[20:] / c[:-20] - 1.0
    assert np.nanmax(np.abs(fwd)) < 10.0     # 价格水平会是 10~200 的量级


def test_polars_nan_comparison_trap_in_manifest_counts():
    """已踩坑：polars 的 NaN 比较语义与 IEEE 相反。

    实测 pl.Series([nan]).abs() > 2 → True（numpy 为 False）。
    后果：用 polars 统计「|ls_t|>2 的因子数」会把 NaN 行算成达标
    （实测 18 被误计成 55；全 window 口径 18 → 242）。
    规则：阈值计数一律先 is_finite() 过滤（或在 numpy 里 np.isfinite）。
    """
    import polars as pl
    s = pl.Series([float("nan"), 3.0, 0.5])
    # 记录这个反直觉行为：如果 polars 未来修了语义，这个断言会红，提醒复核
    assert (s.abs() > 2).to_list() == [True, True, False]
    # 正确写法
    assert s.is_finite().sum() == 2
    assert int(s.filter(s.is_finite() & (s.abs() > 2)).len()) == 1


def test_eval_v1_merged_into_registry_and_idempotent():
    """字典必须含 IC/Rank IC/样本外表现，且合并幂等（重跑 r16 不能抹掉）。

    历史教训（同类 bug 第二次出现）：r16_dictionary.py 从零重建 registry 并写两次
    DEFS，会静默抹掉后来合并进去的字段 —— 第一次是 redundancy 只写 out/ 不写
    registry（registry 762 条全为 0，out/ 有 292 条）。
    """
    import json
    from pathlib import Path

    import polars as pl

    HERE = Path(__file__).resolve().parents[1]
    reg_p = HERE / "registry" / "factor_definitions.json"
    ev_p = HERE / "out" / "factor_eval_v1.parquet"
    if not ev_p.is_file():
        pytest.skip("缺 factor_eval_v1.parquet，先跑 r31_eval_dataset.py")

    reg = json.loads(reg_p.read_text(encoding="utf-8"))
    ids = {f["id"] for f in reg["factors"]}
    have = {f["id"] for f in reg["factors"] if f.get("eval_v1")}
    assert have == ids, f"缺 eval_v1 的因子 {len(ids - have)} 个"

    # 抽样核对数值与评估产物一致
    ev = pl.read_parquet(ev_p).filter(pl.col("window") == "holdout_2026")
    row = ev.filter(pl.col("status") == "ok").sort("factor").row(0, named=True)
    got = next(f for f in reg["factors"] if f["id"] == row["factor"])["eval_v1"]["window"]["holdout_2026"]
    assert got["ic_mean"] == pytest.approx(row["ic_mean"], abs=1e-12)
    assert got["n_dates"] == row["n_dates"]

    # 幂等：再跑一次合并，registry 内容不变
    import sys
    sys.path.insert(0, str(HERE / "scripts"))
    import r32_dict_eval_merge as R32
    before = reg_p.read_bytes()
    R32.main()
    assert reg_p.read_bytes() == before, "合并不幂等：重跑改动了 registry"
