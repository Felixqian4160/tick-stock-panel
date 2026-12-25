"""让 `import dynic` 在 pytest 下可用（把 scripts/ 放进 sys.path）。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
