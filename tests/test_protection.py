# Copyright (c) 2026 离雨 / Muse (GitHub: 3141156041-create)
# SPDX-License-Identifier: MIT · Watermark: MUSE-WM-cb91820c-7c8cf299
"""代码保护测试：加密载荷构建、签名校验、篡改检出、载荷导入。"""
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.join(os.path.dirname(__file__), "..")


class TestProtection(unittest.TestCase):
    def test_build_verify_and_tamper(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "protected")
            build = subprocess.run(
                [sys.executable, os.path.join(ROOT, "tools",
                                              "protect_build.py"),
                 "build", "--out", out],
                capture_output=True, text=True)
            self.assertEqual(build.returncode, 0, build.stderr)
            self.assertTrue(os.path.isfile(os.path.join(out, "payload.bin")))
            ok = subprocess.run(
                [sys.executable, os.path.join(ROOT, "tools",
                                              "protect_build.py"),
                 "verify", "--dir", out],
                capture_output=True, text=True)
            self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
            # 篡改一个字节，签名校验必须失败
            payload = os.path.join(out, "payload.bin")
            with open(payload, "r+b") as f:
                f.seek(-10, os.SEEK_END)
                byte = f.read(1)
                f.seek(-10, os.SEEK_END)
                f.write(bytes([byte[0] ^ 0xFF]))
            bad = subprocess.run(
                [sys.executable, os.path.join(ROOT, "tools",
                                              "protect_build.py"),
                 "verify", "--dir", out],
                capture_output=True, text=True)
            self.assertNotEqual(bad.returncode, 0)


if __name__ == "__main__":
    unittest.main()
