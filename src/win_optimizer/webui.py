# Copyright (c) 2026 离雨 / Muse (GitHub: 3141156041-create)
# SPDX-License-Identifier: MIT · Watermark: MUSE-WM-cb91820c-7c8cf299
"""Clean minimal desktop window. Zero dependencies, 127.0.0.1 only."""
import gzip
import json
import platform
import shutil
import subprocess
import threading
import time
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import __version__, engine, updates
from .app_html import HTML
from .i18n import UI

TITLE = "Windows深度优化"
_ICON_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1024">'
    '<rect width="1024" height="1024" rx="232" fill="#0071e3"/>'
    '<path d="M512 210 L760 300 V520 C760 680 650 780 512 830 '
    'C374 780 264 680 264 520 V300 Z" fill="none" stroke="#fff" '
    'stroke-width="46" stroke-linejoin="round"/>'
    '<path d="M390 520 L480 610 L650 420" fill="none" stroke="#fff" '
    'stroke-width="54" stroke-linecap="round" stroke-linejoin="round"/>'
    '</svg>')
_last_ping = time.time()


_HTML_CACHE = None


def render_html():
    global _HTML_CACHE
    if _HTML_CACHE is None:
        _HTML_CACHE = (HTML.replace(
            "__UI_JSON__", json.dumps(UI, ensure_ascii=False))
            .replace("__ICON_URI__",
                     urllib.parse.quote(_ICON_SVG, safe="")))
    return _HTML_CACHE


_HTML_GZIP = None


def render_html_gzip():
    global _HTML_GZIP
    if _HTML_GZIP is None:
        _HTML_GZIP = gzip.compress(render_html().encode("utf-8"), 6)
    return _HTML_GZIP


def handle_api(path, body):
    """Pure request handler (unit-testable). Returns (status, dict)."""
    body = body or {}
    try:
        if path == "/api/state":
            return 200, {"version": __version__,
                         "platform": "%s %s" % (platform.system(),
                                                platform.machine()),
                         "system": engine.system_info()}
        if path == "/api/health":
            return 200, engine.health_scan(refresh=bool(body.get("refresh")))
        if path == "/api/apps":
            return 200, engine.scan_installed_apps(refresh=bool(body.get("refresh")))
        if path == "/api/uninstall":
            return 200, engine.uninstall_app(
                body.get("app") or {}, confirm=bool(body.get("confirm")),
                create_restore=bool(body.get("create_restore")))
        if path == "/api/force-plan":
            return 200, engine.force_delete_plan(body.get("path", ""))
        if path == "/api/force-delete":
            return 200, engine.force_delete(
                body.get("path", ""),
                confirm_word=body.get("confirm_word", ""),
                close_locking=bool(body.get("close_locking")),
                schedule_reboot=bool(body.get("schedule_reboot", True)))
        if path == "/api/cleanup" and not body.get("keys"):
            return 200, engine.scan_cleanup(refresh=bool(body.get("refresh")))
        if path == "/api/cleanup":
            return 200, engine.run_cleanup(
                body.get("keys"), confirm=bool(body.get("confirm")))
        if path == "/api/startup":
            return 200, engine.scan_startup(refresh=bool(body.get("refresh")))
        if path == "/api/startup/disable":
            return 200, engine.disable_startup(
                body.get("name", ""), confirm=bool(body.get("confirm")))
        if path == "/api/optimizations":
            return 200, {"items": [list(o) for o in engine.OPTIMIZATIONS]}
        if path == "/api/optimize":
            return 200, engine.apply_optimization(
                body.get("key", ""), confirm=bool(body.get("confirm")))
        if path == "/api/restore-point":
            if not body.get("confirm"):
                return 200, engine.restore_point_status()
            return 200, engine.create_restore_point()
        if path == "/api/restore-backups":
            return 200, engine.restore_backups()
        if path == "/api/update":
            return 200, updates.check_software_update()
        return 404, {"error": "not found"}
    except Exception as exc:
        return 400, {"error": str(exc)}


def make_handler():
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _send(self, status, body, content_type="application/json"):
            raw = body if isinstance(body, bytes) else json.dumps(
                body, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", content_type + "; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self):
            global _last_ping
            path = self.path.split("?", 1)[0]
            if path in ("/", "/index.html"):
                raw = render_html_gzip()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Encoding", "gzip")
                self.send_header("Cache-Control", "max-age=3600")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
            elif path == "/api/ping":
                _last_ping = time.time()
                self._send(200, {"ok": True})
            elif path.startswith("/api/"):
                status, payload = handle_api(path, {})
                self._send(status, payload)
            else:
                self._send(404, {"error": "not found"})

        def do_POST(self):
            global _last_ping
            _last_ping = time.time()
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length) if length else b"{}"
            try:
                body = json.loads(raw.decode("utf-8"))
            except Exception:
                body = {}
            status, payload = handle_api(self.path.split("?", 1)[0], body)
            self._send(status, payload)

    return Handler


def _open_window(url):
    try:
        import webview
        webview.create_window(TITLE, url, width=1120, height=800)
        webview.start()
        return True
    except Exception:
        pass
    for name in ("msedge", "chrome", "google-chrome", "chromium",
                 "chromium-browser"):
        exe = shutil.which(name)
        if exe:
            try:
                subprocess.Popen([exe, "--app=" + url,
                                  "--window-size=1120,800"],
                                 stdin=subprocess.DEVNULL,
                                 stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL)
                return False
            except Exception:
                continue
    webbrowser.open(url)
    return False


def main(argv=None):
    server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler())
    url = "http://127.0.0.1:%d/" % server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    # 后台预热扫描缓存，窗口打开即有数据（不阻塞启动）
    threading.Thread(target=lambda: engine.health_scan(),
                     daemon=True).start()
    global _last_ping
    _last_ping = time.time()
    if _open_window(url):
        server.shutdown()
        return 0
    deadline = time.time() + 180
    while time.time() < deadline or time.time() - _last_ping < 20:
        if time.time() - _last_ping > 20 and time.time() > deadline - 160:
            break
        time.sleep(1)
    server.shutdown()
    return 0


def self_test():
    html_text = render_html()
    assert "__UI_JSON__" not in html_text and "Windows深度优化" in html_text
    for path in ("/api/health", "/api/apps", "/api/cleanup",
                 "/api/startup", "/api/optimizations"):
        status, _payload = handle_api(path, {})
        assert status == 200, path
    status, payload = handle_api("/api/force-plan", {"path": "/"})
    assert status == 200 and payload["allowed"] is False
    print("self-test OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
