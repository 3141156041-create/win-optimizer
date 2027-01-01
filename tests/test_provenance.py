# Copyright (c) 2026 离雨 / Muse (GitHub: 3141156041-create)
# SPDX-License-Identifier: MIT
import hashlib, os, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from win_optimizer import provenance

class TestProvenance(unittest.TestCase):
    def test_watermark_and_about(self):
        self.assertTrue(provenance.WATERMARK.startswith("MUSE-WM-"))
        self.assertIn("Copyright", provenance.about_text())
        self.assertIn("3141156041-create/win-optimizer", provenance.ORIGIN)
    def test_verify_manifest_detects_tamper(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "a.txt"); open(p, "w").write("hi")
            digest = hashlib.sha256(b"hi").hexdigest()
            open(os.path.join(d, "MANIFEST.sha256"), "w").write(f"{digest}  a.txt\n")
            ok, _ = provenance.verify_manifest(d); self.assertTrue(ok)
            open(p, "w").write("tampered")
            ok, problems = provenance.verify_manifest(d)
            self.assertFalse(ok); self.assertTrue(problems)

if __name__ == "__main__":
    unittest.main()
