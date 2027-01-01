# Copyright (c) 2026 离雨 / Muse (GitHub: 3141156041-create)
# SPDX-License-Identifier: MIT · Watermark: MUSE-WM-cb91820c-7c8cf299
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from win_optimizer import engine, webui  # noqa: E402
from win_optimizer.app_html import HTML  # noqa: E402
from win_optimizer.i18n import UI  # noqa: E402


class TestEngine(unittest.TestCase):
    def test_bundled_scoring(self):
        score, level, reasons = engine._score_app(
            "高速下载器", "", r"C:\Users\x\AppData\Local\Temp\dl")
        self.assertGreaterEqual(score, 50)
        self.assertEqual(level, "high")
        self.assertTrue(reasons)
        score, level, _ = engine._score_app(
            "Visual Studio Code", "Microsoft Corporation",
            r"C:\Program Files\Microsoft VS Code")
        self.assertEqual(level, "ok")

    def test_scan_demo_or_real(self):
        result = engine.scan_installed_apps()
        self.assertTrue(result["apps"])
        if result["demo"]:
            self.assertTrue(all(a["demo"] for a in result["apps"]))

    def test_delete_guard_protects_system(self):
        for path in ("/", "/etc/passwd", str(Path.home())):
            allowed, _reason = engine.delete_guard(path)
            self.assertFalse(allowed, path)
        if engine.IS_WINDOWS:
            for path in (r"C:\Windows", r"C:\Windows\System32\kernel32.dll",
                         "C:\\"):
                allowed, _ = engine.delete_guard(path)
                self.assertFalse(allowed, path)

    def test_force_delete_needs_confirm_word(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "stubborn.txt"
            target.write_text("x", encoding="utf-8")
            result = engine.force_delete(str(target))
            self.assertFalse(result["ok"])
            self.assertTrue(target.exists())
            result = engine.force_delete(str(target),
                                         confirm_word="DELETE")
            self.assertTrue(result["ok"], result)
            self.assertFalse(target.exists())

    def test_force_delete_readonly_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "locked"
            folder.mkdir()
            f = folder / "a.txt"
            f.write_text("data", encoding="utf-8")
            os.chmod(f, 0o444)
            result = engine.force_delete(str(folder),
                                         confirm_word="DELETE")
            self.assertTrue(result["ok"], result)
            self.assertFalse(folder.exists())

    def test_uninstall_needs_confirm(self):
        result = engine.uninstall_app({"name": "x", "uninstall": "u.exe"})
        self.assertFalse(result["ok"])

    def test_cleanup_scan_and_confirm_gate(self):
        scan = engine.scan_cleanup()
        self.assertIn("total_mb", scan)
        result = engine.run_cleanup(["temp"], confirm=False)
        self.assertFalse(result["ok"])

    def test_health_and_startup(self):
        health = engine.health_scan()
        self.assertTrue(0 < health["score"] <= 100)
        self.assertIn("items", engine.scan_startup())

    def test_optimizations_listed(self):
        keys = [o[0] for o in engine.OPTIMIZATIONS]
        self.assertIn("flush_dns", keys)
        self.assertFalse(engine.apply_optimization("flush_dns")["ok"])


class TestWindow(unittest.TestCase):
    def test_api(self):
        for path in ("/api/health", "/api/apps", "/api/cleanup",
                     "/api/startup", "/api/optimizations", "/api/state"):
            status, _ = webui.handle_api(path, {})
            self.assertEqual(status, 200, path)
        status, payload = webui.handle_api("/api/force-plan",
                                           {"path": "/"})
        self.assertEqual(status, 200)
        self.assertFalse(payload["allowed"])

    def test_i18n_10_languages(self):
        self.assertEqual(len(UI), 10)
        key_sets = [set(v) for v in UI.values()]
        self.assertTrue(all(k == key_sets[0] for k in key_sets))

    def test_clean_minimal_style(self):
        self.assertIn("#f5f5f7", HTML)
        self.assertIn("border-radius:999px", HTML)
        for fancy in ("linear-gradient", "backdrop-filter", "box-shadow"):
            self.assertNotIn(fancy, HTML)


class TestSpeed(unittest.TestCase):
    def test_health_no_powershell_and_cached(self):
        h1 = engine.health_scan(refresh=True)
        self.assertTrue(h1["restore"].get("lazy"))
        import time
        t = time.perf_counter()
        engine.health_scan()
        self.assertLess(time.perf_counter() - t, 0.05)  # 缓存命中

    def test_parallel_delete_big_tree(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "big"
            for d in range(10):
                sub = base / ("d%d" % d); sub.mkdir(parents=True)
                for f in range(50):
                    (sub / ("f%d.txt" % f)).write_bytes(b"x" * 512)
            plan = engine.force_delete_plan(str(base))
            self.assertAlmostEqual(plan["size_mb"], 0.24, places=1)
            result = engine.force_delete(str(base), confirm_word="DELETE")
            self.assertTrue(result["ok"], result)
            self.assertFalse(base.exists())

    def test_html_cached_gzip(self):
        self.assertIs(webui.render_html(), webui.render_html())
        self.assertLess(len(webui.render_html_gzip()),
                        len(webui.render_html().encode()))



class TestAppNames(unittest.TestCase):
    EXPECTED = ('Windows深度优化', 'Windows Deep Optimizer', 'Windows深度最適化', 'Windows 심층 최적화', 'Optimizador profundo de Windows', 'Optimiseur approfondi Windows', 'Windows-Tiefenoptimierung', 'Otimizador profundo do Windows', 'Глубокая оптимизация Windows', 'مُحسِّن Windows العميق')

    def test_app_names_10_langs(self):
        from win_optimizer.i18n import APP_NAMES, LANGS, app_name
        self.assertEqual(len(APP_NAMES), 10)
        self.assertEqual(tuple(APP_NAMES), self.EXPECTED)
        self.assertEqual(len(LANGS), 10)
        for lang, name in zip(LANGS, self.EXPECTED):
            self.assertEqual(app_name(lang), name, lang)
        self.assertEqual(app_name("zh-CN"), self.EXPECTED[0])
        self.assertEqual(app_name("en-US"), self.EXPECTED[1])
        self.assertEqual(app_name("xx-unknown"), self.EXPECTED[0])
        self.assertEqual(app_name(None), self.EXPECTED[0])
        self.assertEqual(app_name(""), self.EXPECTED[0])

    def test_ui_title_follows_language(self):
        from win_optimizer.i18n import LANGS, UI
        for lang, name in zip(LANGS, self.EXPECTED):
            self.assertEqual(UI[lang]["title"], name, lang)
        self.assertNotEqual(UI["zh-CN"]["title"], UI["en"]["title"])

    def test_html_and_window_title_chinese(self):
        from win_optimizer.webui import TITLE
        self.assertIn("<title>Windows深度优化</title>", HTML)
        self.assertIn('document.title=t("title")', HTML)
        self.assertEqual(TITLE, "Windows深度优化")

if __name__ == "__main__":
    unittest.main()
