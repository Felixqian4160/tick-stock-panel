#!/usr/bin/env python
"""R32：把 factor_eval_v1 的评估结果合并进因子字典（registry/factor_definitions.json）。

目标第 5 条：《因子字典》必须含 IC / Rank IC / 样本外表现。
做法：新增 `eval_v1` 字段（**不改**既有 `oos` 字段 —— 那是旧口径的证据，不得覆盖）。

窗口（来自 OUTPUT_SCHEMA_V1.json rev 1.1）：
  train_2020_2024 / oos_2025_2026 / holdout_2026

写入前备份 registry/factor_definitions.json → .bak_r32_eval_v1
幂等：重复跑结果一致（只做纯函数式覆盖 eval_v1 字段）。
"""
from __future__ import annotations

import json
import shutil
from datetime import UTC, datetime
from pathlib import Path

import polars as pl

HERE = Path(__file__).resolve().parents[1]        # hermes_bridge/
REG = HERE / "registry" / "factor_definitions.json"
EVAL = HERE / "out" / "factor_eval_v1.parquet"

FIELDS = ("n_dates", "cover_rate", "ic_mean", "ic_std", "ic_ir", "ic_pos",
          "rank_ic_mean", "rank_ic_std", "rank_ic_ir", "ls_mean", "ls_t",
          "g1_ann", "g3_ann", "g5_ann", "group_monotonic",
          "turnover_proxy", "top_corr_factor", "top_corr_value", "status")


def _num(v):
    """NaN/inf 一律存 None（JSON 不支持 NaN）。"""
    if v is None:
        return None
    if isinstance(v, float) and (v != v or v in (float("inf"), float("-inf"))):
        return None
    return v


def main() -> int:
    if not EVAL.exists():
        print("FAIL: 缺 out/factor_eval_v1.parquet，先跑 scripts/r31_eval_dataset.py")
        return 2

    ev = pl.read_parquet(EVAL)
    by_factor: dict[str, dict[str, dict]] = {}
    for r in ev.iter_rows(named=True):
        by_factor.setdefault(r["factor"], {})[r["window"]] = {
            k: _num(r[k]) for k in FIELDS
            if k in r
        }

    doc = json.loads(REG.read_text(encoding="utf-8"))
    n_filled = 0
    n_ok = 0
    for f in doc["factors"]:
        fid = f["id"]
        per = by_factor.get(fid)
        if per is None:
            f["eval_v1"] = None
            continue
        f["eval_v1"] = {
            "schema": "tsp.factor_eval.v1",
            "schema_revision": "1.1",
            "window": per,
        }
        n_filled += 1
        if any(w.get("status") == "ok" for w in per.values()):
            n_ok += 1

    doc["eval_v1_meta"] = {
        "generated_at": datetime.now(UTC).astimezone().isoformat(timespec="seconds"),
        "source": "hermes_bridge/out/factor_eval_v1.parquet",
        "schema": "tsp.factor_eval.v1",
        "schema_revision": "1.1",
        "windows": sorted(ev["window"].unique().to_list()),
        "n_factors_filled": n_filled,
        "n_factors_ok": n_ok,
        "note": "只新增 eval_v1 字段；既有 oos 字段（旧口径）保持不动，不得覆盖。",
    }

    bak = REG.with_suffix(".json.bak_r32_eval_v1")
    if not bak.exists():
        shutil.copy2(REG, bak)

    # 幂等：如果除时间戳外没有任何变化，就不要重写文件。
    # 否则每次跑都刷新 generated_at，registry 出现无意义 diff（污染 git，
    # 也让「重跑两次是否一致」这种可复现性检查失去意义）。
    old = json.loads(REG.read_text(encoding="utf-8")) if REG.exists() else None
    if old is not None:
        old_cmp = json.loads(json.dumps(old))
        new_cmp = json.loads(json.dumps(doc))
        old_cmp.get("eval_v1_meta", {}).pop("generated_at", None)
        new_cmp.get("eval_v1_meta", {}).pop("generated_at", None)
        if old_cmp == new_cmp:
            print(f"无变化，跳过写入（eval_v1 {n_filled}/{len(doc['factors'])} 条已是最新）")
            return 0

    REG.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"写入 eval_v1: {n_filled}/{len(doc['factors'])} 条（其中 {n_ok} 条有 ok 窗口）")
    print(f"备份: {bak.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
