#!/usr/bin/env python3
"""R123 —— 可委派入口：打包 harness 缓存 + C00 口径合同（R117 P1-b 的承诺）。

harness（r29_candidates.load）依赖 out/ 下**未入库**（.gitignore）的缓存，子代理拿不到 →
本脚本把它们复制到一个自包含目录，附 CONTRACT.md（口径 + 基线数字 + 验收命令）与 manifest（sha256）。

用法：
  ../backend/.venv/bin/python scripts/r123_delegate_pack.py           # 打包到 out/delegate_pack/
  ../backend/.venv/bin/python scripts/r123_delegate_pack.py --check   # 只校验现有包的 sha256
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
OUT = HERE / "out"
DEST = OUT / "delegate_pack"

FILES = [
    "_cache_ret.npy",      # 日收益矩阵 1927×1337（PIT 宇宙）
    "_cache_dates.npy",    # 交易日轴
    "_cache_symbols.npy",  # 标的轴
    "_r5_breadth.npy",     # 闸门 1：breadth（因果阶梯）
    "_r5_mom60.npy",       # 闸门 2：mom60（因果阶梯）
    "_score_icw_w20.npy",  # C00 基线复合分（ICW）
    "_cache_st_mask.npy",  # ST 排除掩码
]

CONTRACT = """# C00 harness 口径合同（委派用）

## 参数（不得改）
- m_pos = 50｜hold = 20 日｜5 offset（20 日相位 0..4）｜成本 0.0014 往返
- 权重 = invvol（1/vol60）｜闸门 = min(breadth 阶梯 0.65/0.20, mom60 阶梯 0.00/−0.10)
- IS 2020-01-01~2024-12-31｜OOS 2025-01-01~2026-12-11

## 基线（C00，5 offset 均值）
- IS  CAGR 2.57% / Calmar 0.20
- OOS CAGR 7.93% / Calmar 1.33 / MDD −6.02%
- 10× 目标：Calmar 13.297（CAGR 80.06% / Sharpe 9.71），MDD 不劣于 −6.02%

## 验收命令
```bash
cd hermes_bridge
../backend/.venv/bin/python scripts/r29_candidates.py          # 基线复算
../backend/.venv/bin/python scripts/r1xx_<your_task>.py       # 你的任务
```

## 纪律
- 不得改 harness 口径；只改你的假设变量（单变量）
- 未过门槛 = 路径级失败，不写面板
- 因子层 IC 正 ≠ 策略层有效
"""


def _sha(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()

    manifest_p = DEST / "manifest.json"
    if a.check:
        if not manifest_p.is_file():
            print("no manifest → run without --check first")
            return 1
        man = json.loads(manifest_p.read_text(encoding="utf-8"))
        bad = [k for k, v in man["files"].items()
               if not (DEST / k).is_file() or _sha(DEST / k) != v["sha256"]]
        print(json.dumps({"ok": not bad, "bad": bad, "n": len(man["files"])}))
        return 0 if not bad else 2

    DEST.mkdir(parents=True, exist_ok=True)
    files: dict[str, dict] = {}
    for name in FILES:
        src = OUT / name
        if not src.is_file():
            print(f"MISSING {src}")
            return 1
        dst = DEST / name
        shutil.copy2(src, dst)
        files[name] = {"sha256": _sha(dst), "bytes": dst.stat().st_size}
    (DEST / "CONTRACT.md").write_text(CONTRACT, encoding="utf-8")
    manifest_p.write_text(json.dumps(
        {"round": "R123", "harness": "C00 (r29_candidates)", "files": files},
        ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"pack": str(DEST), "n_files": len(files),
                      "total_mb": round(sum(v["bytes"] for v in files.values()) / 1e6, 1)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
