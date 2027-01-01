# Copyright (c) 2026 离雨 / Muse (GitHub: 3141156041-create)
# SPDX-License-Identifier: MIT · Watermark: MUSE-WM-cb91820c-7c8cf299
"""在线更新：查 GitHub Releases 最新版，有新版一键下载对应系统包。

打开窗口时自动检查（离线/失败不影响使用）；下载到「下载」文件夹并
打开所在位置，由用户运行新版替换旧版（不静默替换正在运行的程序）。
"""
import json
import os
import platform
import re
import subprocess
import urllib.request
from pathlib import Path

from . import __version__

REPO = "3141156041-create/win-optimizer"
RELEASES_API = f"https://api.github.com/repos/{REPO}/releases/latest"
RELEASES_PAGE = f"https://github.com/{REPO}/releases/latest"
_UA = {"User-Agent": "win-optimizer", "Accept": "application/vnd.github+json"}


def _fetch_json(url, timeout=12):
    req = urllib.request.Request(url, headers=_UA)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def parse_version(text):
    nums = re.findall(r"\d+", str(text or ""))
    return tuple(int(n) for n in nums[:3]) or (0,)


def is_newer(latest, current=__version__):
    a, b = parse_version(latest), parse_version(current)
    return a + (0,) * (3 - len(a)) > b + (0,) * (3 - len(b))


def pick_asset(assets, system=None):
    """Choose the download for this OS from release assets."""
    system = system or platform.system()
    names = [(a.get("name", ""), a.get("browser_download_url", ""))
             for a in assets or []]
    if system == "Windows":
        prefs = [lambda n: n.lower().endswith(".exe")]
    elif system == "Darwin":
        prefs = [lambda n: "macos" in n.lower() or n.lower().endswith(".zip")]
    else:
        prefs = [lambda n: "linux" in n.lower()]
    for pred in prefs:
        for name, url in names:
            if url and pred(name):
                return {"name": name, "url": url}
    return None


def check_software_update(timeout=12):
    """Latest release info vs this version. Never raises."""
    result = {"current": __version__, "latest": "", "update": False,
              "url": RELEASES_PAGE, "asset": None, "error": ""}
    try:
        data = _fetch_json(RELEASES_API, timeout=timeout)
    except Exception as exc:
        result["error"] = str(exc)
        return result
    result["latest"] = str(data.get("tag_name", "")).lstrip("v")
    result["url"] = data.get("html_url") or RELEASES_PAGE
    result["asset"] = pick_asset(data.get("assets"))
    result["update"] = bool(result["latest"]) and is_newer(result["latest"])
    return result


def downloads_dir():
    path = Path.home() / "Downloads"
    try:
        path.mkdir(parents=True, exist_ok=True)
    except OSError:
        return Path.home()
    return path


def download_update(asset, progress=None, dest_dir=None):
    """Download the new version into Downloads; returns the file path."""
    name = os.path.basename(asset["name"])
    dest = Path(dest_dir or downloads_dir()) / name
    req = urllib.request.Request(asset["url"], headers=_UA)
    with urllib.request.urlopen(req, timeout=60) as resp, \
            open(dest, "wb") as f:
        total = int(resp.headers.get("Content-Length") or 0)
        done = 0
        while True:
            chunk = resp.read(1024 * 256)
            if not chunk:
                break
            f.write(chunk)
            done += len(chunk)
            if progress and total:
                progress(min(99, int(done * 100 / total)))
    if progress:
        progress(100)
    return str(dest)


def open_path(path):
    """Open a downloaded file / folder with the OS default handler."""
    try:
        if os.name == "nt":
            os.startfile(path)  # noqa: S606 - user-confirmed download
        elif platform.system() == "Darwin":
            subprocess.Popen(["open", path], stdin=subprocess.DEVNULL)
        else:
            subprocess.Popen(["xdg-open", path], stdin=subprocess.DEVNULL)
        return True
    except Exception:
        return False
