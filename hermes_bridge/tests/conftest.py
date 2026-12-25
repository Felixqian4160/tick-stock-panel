"""pytest 配置：把 hermes_bridge 加入 sys.path，使 `import bridge` 可用。"""
from __future__ import annotations

import sys
from pathlib import Path

BRIDGE_DIR = Path(__file__).resolve().parents[1]
if str(BRIDGE_DIR) not in sys.path:
    sys.path.insert(0, str(BRIDGE_DIR))
