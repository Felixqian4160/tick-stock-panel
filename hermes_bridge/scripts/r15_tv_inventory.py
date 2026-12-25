#!/usr/bin/env python3
"""R15-100 编目：恰好 100 个 TradingView 资产 → out/r15_tv_inventory.json。

配额：23 内置策略 + 50 核心 ta.* 指标 + 27 社区开源脚本 = 100。
每条：id / name / type / kind / pine_version / source_availability / core_logic（一句话）/
      ashare_fit（A股适用性初判）/ ported / port_fn / param_space（Signal+Risk，无 Display）/
      default_params / source_path(community)。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "scripts"))
import tv_assets as ta  # noqa: E402

REPO = "pinecoders/tradingview-pinescript-indicators"
OUT = HERE / "out"


def main() -> int:
    entries = []
    for a in ta.ASSETS:
        ps = {}
        defaults = {}
        for k, v in a["params"].items():
            ps[k] = {kk: vv for kk, vv in v.items() if kk != "default"}
            defaults[k] = v["default"]
        e = {
            "id": a["id"], "name": a["name"], "type": a["type"], "kind": a["kind"],
            "pine_version": a["pine_version"],
            "source_availability": a["source_availability"],
            "core_logic": a["core_logic"], "ashare_fit": a["ashare_fit"],
            "ported": True, "port_fn": a["port_fn"],
            "param_space": ps, "default_params": defaults,
        }
        if a["kind"] == "strategy":
            e["verified_on_official_page"] = a["verified"]
        if a["kind"] == "community":
            e["source_path"] = a["source_path"]
            e["source_url"] = f"https://github.com/{REPO}/blob/master/{a['source_path']}"
            e["license"] = "GPL-3.0"
            e["rank_basis"] = "TradingView boosts 不可得 → 公开仓库 stars=62 代理 + 类别均衡取样（27 条）"
        entries.append(e)

    counts = {
        "strategies": sum(1 for a in ta.ASSETS if a["kind"] == "strategy"),
        "indicators": sum(1 for a in ta.ASSETS if a["kind"] == "indicator"),
        "community": sum(1 for a in ta.ASSETS if a["kind"] == "community"),
    }
    assert sum(counts.values()) == 100, counts

    res = {
        "generated_at": "2026-12-20",
        "round": "R15-100",
        "counts": counts,
        "total": 100,
        "sources": [
            "TradingView 官方帮助中心（内置策略/指标文档；直连被拦 → web_search 摘要 + 官方文档公式）",
            f"GitHub {REPO}（GPL-3.0，stars=62，210 个 .pine）→ vendor/tradingview/",
        ],
        "buckets": {"Signal": "信号窗口/阈值", "Risk": "风控阈值（超买超卖/止损）",
                    "Display": "丢弃，不导出"},
        "assets": entries,
        "notes": [
            "恰好 100 条：23 strategies + 50 indicators + 27 community",
            "tradingview.com 直连/web_extract 被拦 → 内置策略为官方文档描述重建（source_availability=official_docs_rebuild）",
            "社区 27 条来自公开仓库（GPL-3.0, stars=62），boost 排名不可得 → stars 代理 + 类别均衡（rank_basis 已披露）",
            "50 核心指标 = 题面 45 个去重 + 补充 5（aroon / kc / linreg / stdev / donchian）",
            "每资产的 param_space 只含 Signal/Risk 桶（min/max/step/default）；Display 桶已丢弃",
        ],
    }
    (OUT / "r15_tv_inventory.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    print("inventory total", res["total"], counts)
    print("WROTE out/r15_tv_inventory.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
