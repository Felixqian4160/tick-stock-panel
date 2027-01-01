#!/usr/bin/env python3
"""R76 — 安装 hb_progress 页面包到 TSP（upload → manifest → enabled → 校验）。

只走 TSP 既有 Page Pack v1 Open API（/api/ext-pages/*），不改 TSP 核心。
幂等：同 id 重传即更新（upload 是覆盖式）。

用法：../backend/.venv/bin/python scripts/r76_install_panel.py
"""
from __future__ import annotations

import hashlib
import json
import sys
import urllib.request
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
BUNDLE = HERE / "ext_pages" / "hb_progress.js"
BASE = "http://127.0.0.1:3018"
PACK_ID = "hb_progress"          # 存储 id（字母数字下划线）
LABEL = "进度面板"
PATH = "/hb-progress"


def _req(method: str, path: str, body: bytes | None = None, ctype: str | None = None):
    req = urllib.request.Request(f"{BASE}{path}", data=body, method=method)
    if ctype:
        req.add_header("Content-Type", ctype)
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode() or "null")


def upload() -> dict:
    boundary = "----hb" + uuid.uuid4().hex
    payload = BUNDLE.read_bytes()
    head = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="id"\r\n\r\n{PACK_ID}\r\n'
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="{BUNDLE.name}"\r\n'
        "Content-Type: application/javascript\r\n\r\n"
    ).encode()
    tail = f"\r\n--{boundary}--\r\n".encode()
    return _req("POST", "/api/ext-pages/upload", head + payload + tail,
                f"multipart/form-data; boundary={boundary}")


def put_json(path: str, body: dict):
    return _req("PUT", path, json.dumps(body).encode(), "application/json")


def main() -> int:
    if not BUNDLE.is_file():
        raise SystemExit(f"缺 {BUNDLE}")
    up = upload()
    print("upload ->", json.dumps(up, ensure_ascii=False)[:200])
    put_json(f"/api/ext-pages/{PACK_ID}/manifest", {"label": LABEL, "path": PATH, "error": ""})
    put_json(f"/api/ext-pages/{PACK_ID}/enabled", {"enabled": True})

    with urllib.request.urlopen(f"{BASE}/api/ext-pages", timeout=20) as r:
        packs = json.loads(r.read().decode() or "[]")
    hit = next((x for x in packs if x.get("id") == PACK_ID), None)
    if not hit:
        raise SystemExit("已上传但列表中找不到 hb_progress")
    with urllib.request.urlopen(f"{BASE}/api/ext-pages/{PACK_ID}/bundle.js", timeout=20) as r:
        served = r.read()
    sha_ok = hashlib.sha256(served).hexdigest() == hashlib.sha256(BUNDLE.read_bytes()).hexdigest()
    print(json.dumps({"id": hit.get("id"), "enabled": hit.get("enabled"), "label": hit.get("label"),
                      "path": hit.get("path"), "sha_ok": sha_ok, "error": hit.get("error")},
                     ensure_ascii=False))
    if not (hit.get("enabled") and hit.get("label") and hit.get("path") and sha_ok
            and not hit.get("error")):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
