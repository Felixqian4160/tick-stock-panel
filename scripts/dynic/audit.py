#!/usr/bin/env python3
"""审计门禁 — 把历史事故固化成可自动判定的检查。

任何一项 FAIL 都说明结果不可用，必须修复后重跑。

检查项与对应事故:
  A1 ext 唯一键            — 重复 (date,symbol) 会污染排名
  A2 score 空 ⟺ 不可交易   — 否则会买入不可交易的票
  A3 rank 在可交易池内 1..n — 入场/退出必须同口径（曾致当天买次日卖）
  A4 rank 非空（可交易后） — null 会让 `rank > M` 恒为 False（曾致持仓 470 天）
  B1 账本对账 Σpnl==NAV增量 — 差额非 0 说明费用或净值算错
  B2 无同日成交            — exit_fill=close_t 会造成同日成交前视
  B3 最长持仓 ≤ MAX_HOLD+10 — 超过说明退出信号失效
  B4 首笔成交 ≥ ext 起点    — 否则引擎在无 score 时按代码顺序回退选股
  B5 排名加权生效          — 权重 > 4% 应有相当数量，否则被 1/M 钳制
"""
from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

import numpy as np
import polars as pl

from .stage2_score import GATE_SHIFT

PROJ = Path(__file__).resolve().parents[2]
_SIM = PROJ / "packages/tivelo-backtest/src/tivelo_backtest/legacy/simulator.py"


def engine_fingerprint() -> dict:
    """当前引擎指纹：commit + simulator.py 内容哈希。"""
    commit = "?"
    try:
        commit = subprocess.run(
            ["git", "-C", str(PROJ), "rev-parse", "--short", "HEAD"],
            capture_output=True, text=True, timeout=30).stdout.strip() or "?"
    except Exception:  # noqa: BLE001 — git 不可用时降级为 ?
        pass
    sha = "?"
    try:
        sha = hashlib.sha1(_SIM.read_bytes()).hexdigest()[:16]
    except Exception:  # noqa: BLE001
        pass
    return {"commit": commit, "simulator_sha1": sha}


def stale_note(seg_file: Path) -> tuple[bool, str]:
    """B0：结果必须由当前引擎产生。

    v0.4.4 引入了单票上限 equity/max_positions，使排名加权退化成等权
    （同一配置 s2324 收益 +65.92% → +55.82%、max 单票 0.0639 → 0.0333）。
    旧产物与新引擎不可比，必须显式判 FAIL 而不是静默沿用。
    """
    side = seg_file.with_suffix(".engine")
    cur = engine_fingerprint()
    if not side.exists():
        return False, f"未记录引擎指纹（旧产物），当前 {cur['commit']}"
    try:
        saved = json.loads(side.read_text())
    except Exception:  # noqa: BLE001
        return False, "引擎指纹文件损坏"
    if saved.get("simulator_sha1") != cur["simulator_sha1"]:
        return False, (f"引擎已变更 {saved.get('commit')}→{cur['commit']}，"
                       f"结果不可与当前结论比较")
    return True, f"引擎一致 {cur['commit']}"


def check_ext(ext_dir: Path) -> list[tuple[str, bool, str]]:
    """A1-A4：ext 数据语义。"""
    out: list[tuple[str, bool, str]] = []
    parts = sorted(ext_dir.glob("date=*"))
    if not parts:
        return [("A0 ext 分区", False, "没有任何分区")]

    frames = [pl.read_parquet(p / "part.parquet").with_columns(pl.lit(p.name[5:]).alias("date"))
              for p in parts]
    f = pl.concat(frames)

    dup = f.height - f.select(["date", "symbol"]).unique().height
    out.append(("A1 ext 唯一键", dup == 0, f"重复 {dup} 行"))

    tr = f.filter(pl.col("score").is_not_null())
    nt = f.filter(pl.col("score").is_null())
    # 有 score 的股票必须有 rank：否则它进不了入场排序，也永远触发不了退出信号。
    # （旧写法 `nt.filter(score.is_not_null())` 是恒真的空检查，已废弃。）
    bad_tr = tr.filter(pl.col("rank").is_null()).height
    out.append(("A2 score非空⟹rank非空", bad_tr == 0,
                f"可交易 {tr.height:,} / 不可交易 {nt.height:,} / 缺rank {bad_tr}"))

    # 闸门日：整日 rank 被平移出池（min(rank) > GATE_SHIFT），不参与排名连续性检查
    gated = set(
        f.group_by("date").agg(pl.col("rank").min().alias("_mn"))
         .filter(pl.col("_mn") > GATE_SHIFT)["date"].to_list())
    bad_seq = bad_ord = checked = 0
    for p in parts[::max(1, len(parts) // 40)]:
        d = p.name[5:]
        if d in gated:
            continue
        sub = f.filter((pl.col("date") == d) & pl.col("score").is_not_null()).sort(
            "score", descending=True)
        if sub.height == 0:
            continue
        checked += 1
        r = sub["rank"].to_numpy()
        if not (np.isclose(r.min(), 1) and np.isclose(r.max(), sub.height)):
            bad_seq += 1
        if not np.all(np.diff(r) > 0):
            bad_ord += 1
    out.append(("A3 rank 池内连续/反序", bad_seq == 0 and bad_ord == 0,
                f"抽查 {checked} 天, 非连续 {bad_seq}, 非反序 {bad_ord}"))

    # A4：一旦可交易过，之后 rank 不应为 null
    g = f.sort(["symbol", "date"]).with_columns(
        pl.col("score").is_not_null().cum_sum().over("symbol").alias("_seen"))
    after = g.filter((pl.col("_seen") > 0) & pl.col("rank").is_null()).height
    out.append(("A4 rank 可交易后不空", after == 0, f"违规 {after} 行"))

    # A5：gate 列必须整日一致（同一天全 0 或全 1）。
    # 半开半闭会让入场信号只在部分股票上放行 → 当天买次日卖。
    if "gate" in f.columns:
        ga = f.group_by("date").agg(pl.col("gate").min().alias("_mn"),
                                    pl.col("gate").max().alias("_mx"))
        mixed = ga.filter(pl.col("_mn") != pl.col("_mx")).height
        off_days = ga.filter(pl.col("_mx") == 0).height
        out.append(("A5 gate 整日一致", mixed == 0,
                    f"关闭日 {off_days} 天 / 共 {ga.height} 天, 混合 {mixed} 天"))
    else:
        out.append(("A5 gate 整日一致", True, "无 gate 列（未启用闸门）"))
    return out


def check_bt(res: dict, max_hold: int, ext_start: str,
             engine: tuple[bool, str] | None = None) -> list[tuple[str, bool, str]]:
    """B0-B5：回测结果门禁。"""
    if not res.get("ok"):
        return [("B0 回测", False, str(res.get("reason")))]
    out = []
    if engine is not None:
        out.append(("B0 引擎指纹", engine[0], engine[1]))
    out += [
        ("B1 账本对账", abs(res["reconcile"]) < 1.0, f"差额 {res['reconcile']:+.4f}"),
        ("B2 无同日成交", res["same_day_entry"] == 0 and res["same_day_exit"] == 0,
         f"入 {res['same_day_entry']} 出 {res['same_day_exit']}"),
        ("B3 最长持仓", res["max_hold"] <= max_hold + 10, f"{res['max_hold']} 天 (上限 {max_hold})"),
        ("B4 首笔≥ext起点", (res.get("first_entry") or "9999") >= ext_start,
         f"首笔 {res.get('first_entry')} vs ext {ext_start}"),
        ("B5 排名加权生效", res["w_gt_4pct"] > 0,
         f">4% 笔数 {res['w_gt_4pct']}/{res['trades']}  max {res['w_max']:.4f}"),
    ]
    return out


def fmt(rows: list[tuple[str, bool, str]]) -> tuple[bool, str]:
    ok = all(r[1] for r in rows)
    lines = [f"  {'PASS' if p else 'FAIL'}  {n:<22} {d}" for n, p, d in rows]
    return ok, "\n".join(lines)
