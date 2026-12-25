"""验证 Hive 分区 ext-data 的构建确定性 (CSV 序列化哈希, 避免 object 数组指针)"""
import hashlib
import subprocess
import sys
from pathlib import Path
import polars as pl

BASE = Path("/media/felix/f/quant/tsp/tick-stock-panel")
TS = BASE / "data/ext_data/dyn_ic_score/timeseries"


def hash_hive():
    h = hashlib.sha256()
    dirs = sorted(TS.glob("date=*"))
    for d in dirs:
        p = d / "part.parquet"
        if not p.exists():
            continue
        df = pl.read_parquet(p).sort("symbol")
        h.update(d.name.encode())
        h.update(df.write_csv().encode())
    return h.hexdigest(), len(dirs)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "build":
        subprocess.run([str(BASE / "backend/.venv/bin/python"),
                        str(BASE / "examples/dims4_q30_repro.py")],
                       cwd=str(BASE), check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    digest, n = hash_hive()
    print(f"{n} 分区 SHA256={digest}")
