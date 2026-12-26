#!/usr/bin/env python
"""R42 方向 D：拉取申万一级（SW2021 L1，31 个行业）成员 → data/research/r42_sw_l1/part.parquet。

为什么用 SW L1 而不是东财 195 细分行业：
  R40 已定位「195 行业 + 每日 43 候选 → 组内中位 1~2 只 → min_group=3 把覆盖率打到 1.29%」
  → 行业中性化从未被真正检验。31 组 × 564 候选 → 组内中位 28~37 只，才可检验。

**PIT 局限（必须随数据一起交付，不得省略）**：
  接口 `index_member_all` 只给「当前成员 + in_date」，**`out_date` 全为空 = 没有退出历史**。
  含义：某股若曾从 A 行业转到 B，快照只显示 B 且 in_date 为进入 B 的日期 → B 之前无标签（NaN）。
  这是**保守**方向（不产生前视），但会损失早期覆盖。**不得声称「完整 PIT 行业历史」**。

用法：
  /usr/bin/python3.14 hermes_bridge/scripts/r42_fetch_sw.py   # 需系统 python（有 tushare）
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parents[1]
PROJECT = HERE.parent
OUTDIR = PROJECT / "data" / "research" / "r42_sw_l1"
BACKEND = PROJECT / "backend"


def get_pro():
    sys.path.insert(0, str(BACKEND))
    from app import secrets_store
    import tushare as ts
    k = secrets_store.get_env_backed_secret("tushare_api_key", "TUSHARE_API_KEY")
    return ts.pro_api(k)


def main() -> int:
    OUTDIR.mkdir(parents=True, exist_ok=True)
    pro = get_pro()
    cls = pro.index_classify(level="L1", src="SW2021")
    print(f"SW L1 行业数 = {len(cls)}", flush=True)

    frames, fails = [], []
    for _, row in cls.iterrows():
        code, name = row["index_code"], row["industry_name"]
        try:
            m = pro.index_member_all(l1_code=code)
        except Exception as e:  # noqa: BLE001
            fails.append({"l1_code": code, "err": f"{type(e).__name__}: {str(e)[:80]}"})
            time.sleep(1.0)
            continue
        if len(m):
            frames.append(m.assign(l1_code=code, l1_name=name))
        else:
            fails.append({"l1_code": code, "err": "empty"})
        time.sleep(0.3)

    # 有失败则不落盘（避免把「限频空返回」当成完成）
    if fails:
        print(f"[incomplete] fails={len(fails)} → 不落盘：{fails[:5]}", flush=True)
        return 1

    df = pd.concat(frames, ignore_index=True)
    df.to_parquet(OUTDIR / "part.parquet", index=False)

    meta = {
        "source": "Tushare index_classify(level=L1, src=SW2021) + index_member_all(l1_code=)",
        "rows": int(len(df)),
        "industries": int(df["l1_name"].nunique()),
        "symbols": int(df["ts_code"].nunique()),
        "columns": list(df.columns),
        "in_date_min": str(df["in_date"].min()),
        "in_date_max": str(df["in_date"].max()),
        "out_date_nonnull": int(df["out_date"].notna().sum()),
        "pit_limitation": ("out_date 全为空 = 该接口无退出历史；某股转行业时快照只保留新行业与进入日，"
                           "旧行业区间无标签（NaN）。保守方向、不产生前视，但损失早期覆盖。"
                           "不得声称「完整 PIT 行业历史」。"),
        "note": "part.parquet 不入版本控制（data/ 为 gitignore）；本脚本可重现。",
    }
    (OUTDIR / "_manifest.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1),
                                           encoding="utf-8")
    print(json.dumps({k: v for k, v in meta.items() if k != "pit_limitation"},
                     ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
