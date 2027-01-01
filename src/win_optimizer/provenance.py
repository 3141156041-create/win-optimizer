# Copyright (c) 2026 离雨 / Muse (GitHub: 3141156041-create)
# SPDX-License-Identifier: MIT
"""版权水印与防篡改校验 · Copyright watermark & integrity check."""
import hashlib
import os

COPYRIGHT = "Copyright (c) 2026 离雨 / Muse (GitHub: 3141156041-create)"
LICENSE = "MIT"
PROJECT = "win-optimizer"
ORIGIN = "https://github.com/3141156041-create/win-optimizer"
WATERMARK = "MUSE-WM-cb91820c-7c8cf299"


def about_text():
    return (f"{PROJECT}\n{COPYRIGHT}\nLicense: {LICENSE} (see LICENSE/NOTICE.md)\n"
            f"Origin: {ORIGIN}\nWatermark: {WATERMARK}")


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_manifest(root):
    """校验 root/MANIFEST.sha256；返回 (ok, problems 列表)。"""
    manifest = os.path.join(root, "MANIFEST.sha256")
    if not os.path.isfile(manifest):
        return False, ["MANIFEST.sha256 missing"]
    problems = []
    with open(manifest, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            digest, _, rel = line.partition("  ")
            path = os.path.join(root, rel)
            if not os.path.isfile(path):
                problems.append(f"missing: {rel}")
            elif _sha256(path) != digest:
                problems.append(f"modified: {rel}")
    return not problems, problems


if __name__ == "__main__":
    import sys
    root = os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))))
    ok, problems = verify_manifest(root)
    print(about_text())
    print("Integrity:", "OK" if ok else "FAILED")
    for p in problems:
        print(" -", p)
    raise SystemExit(0 if ok else 1)
