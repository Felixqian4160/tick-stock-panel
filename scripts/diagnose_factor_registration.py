#!/usr/bin/env python3
"""诊断因子注册不确定性: 为什么同一份数据有时注册 619 个, 有时 596 个。"""
import sys
from collections import Counter
from pathlib import Path

PROJ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJ / "backend"))

from app.factors.registry import all_factors, register_factor  # noqa: E402
from app.factors.store import load_all, to_spec  # noqa: E402

defs = load_all(PROJ / "data")
print(f"定义文件: {len(defs)}")

stuck: list[tuple[str, str]] = []
for r in range(15):
    reg = {f.id for f in all_factors()}
    pending = [d for d in defs if d["id"] not in reg]
    if not pending:
        print("全部注册完成")
        break
    added = 0
    errs: list[tuple[str, str]] = []
    for d in pending:
        try:
            register_factor(to_spec(d))
            added += 1
        except Exception as exc:  # noqa: BLE001
            errs.append((d["id"], f"{type(exc).__name__}: {str(exc)[:70]}"))
    print(f"轮 {r+1}: 新增 {added} / 剩余 {len(pending)}")
    if added == 0:
        stuck = errs
        break

final = {f.id for f in all_factors()}
print(f"\n最终注册: {len(final)}")
print(f"未注册: {len(defs) - len({d['id'] for d in defs} & final)}")
if stuck:
    print("\n卡住的因子及错误:")
    kinds = Counter(e.split(":")[0] for _, e in stuck)
    for k, v in kinds.most_common():
        print(f"  {k}: {v} 个")
    for fid, e in stuck[:15]:
        print(f"  - {fid}: {e}")
