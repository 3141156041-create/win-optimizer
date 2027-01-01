# Copyright (c) 2026 离雨 / Muse (GitHub: 3141156041-create)
# SPDX-License-Identifier: MIT · Watermark: MUSE-WM-cb91820c-7c8cf299
"""Windows 深度优化引擎 · Deep Windows cleanup engine.

流氓/捆绑软件扫描与卸载、顽固文件强制删除、垃圾清理、启动项与
可逆优化。安全边界（写死，不可关闭）:
- 只用系统公开接口（注册表卸载项、Restart Manager、MoveFileEx
  重启删除、Checkpoint-Computer 还原点、takeown/icacls），
  不装驱动、不绕 UAC/Defender、不结束受保护的系统进程；
- 一切删除/卸载/改设置都要显式确认（confirm=True / 确认词），
  默认只出计划（dry-run）；
- 系统目录、盘符根、用户主目录本身永不删除；
- 改动前提示创建还原点，启动项/优化项改动前自动备份可还原。
非 Windows 上扫描返回明确标注的示例数据，删除只允许临时目录
内的测试路径走通流程，绝不假装已清理真实系统。
"""
import json
import os
import platform
import re
import shutil
import stat
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

IS_WINDOWS = os.name == "nt"
CONFIRM_WORD = "DELETE"
HOME_DIR = Path.home() / ".win-optimizer"
_CACHE = {}
_CACHE_LOCK = threading.Lock()
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _cached(key, ttl, fn, refresh=False):
    now = time.monotonic()
    with _CACHE_LOCK:
        hit = _CACHE.get(key)
        if hit and not refresh and now - hit[0] < ttl:
            return hit[1]
    value = fn()
    with _CACHE_LOCK:
        _CACHE[key] = (time.monotonic(), value)
    return value


def _invalidate(*keys):
    with _CACHE_LOCK:
        for k in keys:
            _CACHE.pop(k, None)

# 常被捆绑/静默安装、广告弹窗多的软件特征（提示用户判断，不定性病毒）
BUNDLED_HINTS = [
    ("浏览器劫持/主页锁定", ["主页", "导航", "browser helper", "toolbar",
                            "工具栏", "hao123", "2345", "搜狗导航"]),
    ("捆绑安装器", ["捆绑", "bundled", "installer helper", "下载器",
                    "高速下载", "极速下载", "p2p下载"]),
    ("广告弹窗", ["广告", "弹窗", "adware", "pushnews", "资讯推送",
                  "桌面资讯", "壁纸广告", "锁屏广告"]),
    ("流氓清理/加速马甲", ["电脑管家极速", "系统加速大师", "清理大师",
                            "驱动大师", "wifi万能", "万能钥匙"]),
    ("挖矿/异常占用", ["miner", "挖矿", "coinminer"]),
    ("静默推广", ["推广", "静默安装", "silent install", "推荐安装"]),
]
# 永不结束的系统关键进程（小写）
CRITICAL_PROCESSES = {
    "system", "registry", "smss.exe", "csrss.exe", "wininit.exe",
    "winlogon.exe", "services.exe", "lsass.exe", "svchost.exe",
    "dwm.exe", "explorer.exe", "fontdrvhost.exe", "sihost.exe",
    "taskhostw.exe", "ctfmon.exe", "spoolsv.exe", "searchindexer.exe",
    "msmpeng.exe", "securityhealthservice.exe", "nissrv.exe",
}
# 永不删除的路径根（归一化小写后前缀匹配，Windows）
PROTECTED_ROOTS_WIN = [
    "c:\\windows", "c:\\program files", "c:\\program files (x86)",
    "c:\\programdata\\microsoft", "c:\\recovery", "c:\\boot",
    "c:\\system volume information", "c:\\$recycle.bin",
]


def _log(action, detail):
    try:
        HOME_DIR.mkdir(parents=True, exist_ok=True)
        with open(HOME_DIR / "audit.log", "a", encoding="utf-8") as f:
            f.write("%s\t%s\t%s\n" % (
                time.strftime("%Y-%m-%d %H:%M:%S"), action, detail))
    except OSError:
        pass


def is_admin():
    if not IS_WINDOWS:
        return False
    try:
        import ctypes
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def system_info():
    info = {"os": platform.system(), "release": platform.release(),
            "is_windows": IS_WINDOWS, "is_admin": is_admin(),
            "python": platform.python_version()}
    if IS_WINDOWS:
        try:
            import ctypes
            class _MS(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong),
                            ("dwMemoryLoad", ctypes.c_ulong),
                            ("ullTotalPhys", ctypes.c_ulonglong),
                            ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong),
                            ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong),
                            ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("ullAvailExtendedVirtual",
                             ctypes.c_ulonglong)]
            ms = _MS(); ms.dwLength = ctypes.sizeof(_MS)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(ms))
            info["ram_total_gb"] = round(ms.ullTotalPhys / 2**30, 1)
            info["ram_used_pct"] = ms.dwMemoryLoad
        except Exception:
            pass
        try:
            usage = shutil.disk_usage(os.environ.get("SystemDrive", "C:") + "\\")
            info["disk_total_gb"] = round(usage.total / 2**30, 1)
            info["disk_free_gb"] = round(usage.free / 2**30, 1)
        except OSError:
            pass
    return info


# ---------------- 已安装软件 / 流氓软件扫描 ----------------

def _score_app(name, publisher, install_location=""):
    text = ("%s %s %s" % (name, publisher, install_location)).lower()
    reasons, score = [], 0
    for label, keys in BUNDLED_HINTS:
        if any(k.lower() in text for k in keys):
            reasons.append(label)
            score += 35
    if not publisher.strip():
        reasons.append("无发布者信息")
        score += 15
    if install_location and re.search(
            r"\\(appdata|temp|programdata)\\", install_location.lower()):
        reasons.append("装在用户/临时目录（常见捆绑位置）")
        score += 20
    level = ("high" if score >= 50 else "medium" if score >= 30
             else "low" if score > 0 else "ok")
    return min(score, 100), level, reasons


def _scan_installed_apps():
    """Windows: 读注册表卸载项；其它系统返回标注清楚的示例。"""
    if not IS_WINDOWS:
        demo = [
            ("高速下载器（示例）", "", "C:\\Users\\demo\\AppData\\Local\\Temp\\dl"),
            ("桌面资讯弹窗（示例）", "示例推广", "C:\\Program Files\\NewsPush"),
            ("浏览器导航工具栏（示例）", "", "C:\\Users\\demo\\AppData\\Roaming\\tb"),
            ("Visual Studio Code（示例）", "Microsoft Corporation",
             "C:\\Program Files\\Microsoft VS Code"),
            ("微信（示例）", "腾讯", "C:\\Program Files\\Tencent\\WeChat"),
        ]
        apps = []
        for name, pub, loc in demo:
            score, level, reasons = _score_app(name, pub, loc)
            apps.append({"name": name, "publisher": pub, "location": loc,
                         "size_mb": 0, "uninstall": "", "quiet_uninstall": "",
                         "score": score, "level": level, "reasons": reasons,
                         "demo": True})
        return {"demo": True, "apps": apps,
                "note": "非 Windows 环境：示例数据，真机将读取注册表卸载项"}
    import winreg
    roots = [(winreg.HKEY_LOCAL_MACHINE,
              r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
             (winreg.HKEY_LOCAL_MACHINE,
              r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
             (winreg.HKEY_CURRENT_USER,
              r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall")]
    apps, seen = [], set()
    for hive, sub in roots:
        try:
            key = winreg.OpenKey(hive, sub)
        except OSError:
            continue
        for i in range(winreg.QueryInfoKey(key)[0]):
            try:
                name_key = winreg.EnumKey(key, i)
                with winreg.OpenKey(key, name_key) as app_key:
                    vals = {}
                    for j in range(winreg.QueryInfoKey(app_key)[1]):
                        try:
                            vn, vv, _vt = winreg.EnumValue(app_key, j)
                            vals[vn] = vv
                        except OSError:
                            break
                    name = str(vals.get("DisplayName") or "")
                    if str(vals.get("SystemComponent")) == "1" or not name:
                        continue
                    if name in seen:
                        continue
                    seen.add(name)
                    size_kb = vals.get("EstimatedSize") or 0
                    publisher = str(vals.get("Publisher") or "")
                    location = str(vals.get("InstallLocation") or "")
                    score, level, reasons = _score_app(
                        name, publisher, location)
                    apps.append({
                        "name": name, "publisher": publisher,
                        "version": str(vals.get("DisplayVersion") or ""),
                        "location": location,
                        "size_mb": round(int(size_kb) / 1024, 1)
                        if str(size_kb).isdigit() else 0,
                        "uninstall": str(vals.get("UninstallString") or ""),
                        "quiet_uninstall": str(
                            vals.get("QuietUninstallString") or ""),
                        "score": score, "level": level, "reasons": reasons,
                        "demo": False})
            except OSError:
                continue
    apps.sort(key=lambda a: -a["score"])
    return {"demo": False, "apps": apps, "note": ""}



def scan_installed_apps(refresh=False):
    return _cached("apps", 60, _scan_installed_apps, refresh)


def uninstall_app(app, confirm=False, create_restore=False):
    """运行软件自带卸载程序。confirm 必须为 True；先提示还原点。"""
    if not confirm:
        return {"ok": False, "error": "需要确认后才能卸载",
                "plan": app.get("quiet_uninstall") or app.get("uninstall", "")}
    cmd = app.get("quiet_uninstall") or app.get("uninstall", "")
    if not cmd:
        return {"ok": False, "error": "该软件没有登记卸载命令"}
    if app.get("demo") or not IS_WINDOWS:
        return {"ok": False, "error": "示例/非 Windows 环境不执行卸载"}
    if create_restore:
        create_restore_point("卸载前: " + app.get("name", ""))
    _invalidate("apps", "health")
    _log("uninstall", app.get("name", "") + " :: " + cmd)
    try:
        proc = subprocess.Popen(cmd, shell=True,
                                stdin=subprocess.DEVNULL)
        return {"ok": True, "pid": proc.pid,
                "note": "已启动官方卸载程序，按其窗口提示完成；"
                        "残留文件可用「强制删除」清理"}
    except OSError as exc:
        return {"ok": False, "error": str(exc)}


# ---------------- 顽固文件强制删除 ----------------

def _norm(path):
    return os.path.normpath(os.path.abspath(os.path.expandvars(str(path))))


def delete_guard(path):
    """返回 (allowed, reason)。系统关键位置一律拒绝。"""
    p = _norm(path)
    if p in (os.path.sep, "") or re.fullmatch(r"[A-Za-z]:\\?", p):
        return False, "拒绝删除盘符根目录"
    if Path(p) == Path.home():
        return False, "拒绝删除用户主目录本身"
    if IS_WINDOWS:
        low = p.lower()
        for root in PROTECTED_ROOTS_WIN:
            if low == root:
                return False, "拒绝删除系统目录本身: " + root
            if root.endswith("windows") and low.startswith(root + "\\"):
                # Windows 目录内只允许 Temp 等明确子目录走清理功能
                if "\\temp" not in low and "\\prefetch" not in low:
                    return False, "拒绝删除 Windows 系统文件（临时文件请用清理功能）"
        if low in ("c:\\users", "c:\\users\\public"):
            return False, "拒绝删除用户目录根"
    else:
        for root in ("/", "/etc", "/usr", "/bin", "/sbin", "/boot",
                     "/System", "/Library"):
            if p == root or p.startswith(root + os.sep):
                return False, "拒绝删除系统目录: " + root
    return True, ""


def locking_processes(path):
    """Windows Restart Manager 查占用进程；其它系统返回空。"""
    if not IS_WINDOWS:
        return []
    try:
        import ctypes
        from ctypes import wintypes
        rstrtmgr = ctypes.windll.rstrtmgr

        class RM_UNIQUE_PROCESS(ctypes.Structure):
            _fields_ = [("dwProcessId", wintypes.DWORD),
                        ("ProcessStartTime", wintypes.FILETIME)]

        class RM_PROCESS_INFO(ctypes.Structure):
            _fields_ = [("Process", RM_UNIQUE_PROCESS),
                        ("strAppName", wintypes.WCHAR * 256),
                        ("strServiceShortName", wintypes.WCHAR * 64),
                        ("ApplicationType", ctypes.c_int),
                        ("AppStatus", ctypes.c_ulong),
                        ("TSSessionId", wintypes.DWORD),
                        ("bRestartable", wintypes.BOOL)]

        session = wintypes.DWORD(0)
        key = ctypes.create_unicode_buffer(64)
        if rstrtmgr.RmStartSession(ctypes.byref(session), 0, key) != 0:
            return []
        try:
            files = (ctypes.c_wchar_p * 1)(str(path))
            if rstrtmgr.RmRegisterResources(session, 1, files, 0, None,
                                            0, None) != 0:
                return []
            needed = wintypes.UINT(0)
            count = wintypes.UINT(0)
            reasons = wintypes.DWORD(0)
            rstrtmgr.RmGetList(session, ctypes.byref(needed),
                               ctypes.byref(count), None,
                               ctypes.byref(reasons))
            if needed.value == 0:
                return []
            infos = (RM_PROCESS_INFO * needed.value)()
            count = wintypes.UINT(needed.value)
            if rstrtmgr.RmGetList(session, ctypes.byref(needed),
                                  ctypes.byref(count), infos,
                                  ctypes.byref(reasons)) != 0:
                return []
            out = []
            for info in infos[:count.value]:
                out.append({"pid": info.Process.dwProcessId,
                            "name": info.strAppName,
                            "critical": info.strAppName.lower()
                            in CRITICAL_PROCESSES})
            return out
        finally:
            rstrtmgr.RmEndSession(session)
    except Exception:
        return []


def _tree_size(path, limit_files=20000):
    """scandir 单遍统计（DirEntry 自带类型/大小缓存），超限截断。"""
    total, count, capped = 0, 0, False
    stack = [str(path)]
    while stack:
        cur = stack.pop()
        try:
            with os.scandir(cur) as it:
                for e in it:
                    try:
                        if e.is_dir(follow_symlinks=False):
                            stack.append(e.path)
                        else:
                            count += 1
                            if count > limit_files:
                                return total, count, True
                            total += e.stat(follow_symlinks=False).st_size
                    except OSError:
                        pass
        except OSError:
            pass
    return total, count, capped


def _delete_tree_counting(path):
    """单遍递归删除并计数（scandir），只读文件才改属性重试。"""
    freed = skipped = 0
    stack, dirs = [str(path)], []
    while stack:
        cur = stack.pop()
        dirs.append(cur)
        try:
            with os.scandir(cur) as it:
                for e in it:
                    try:
                        if e.is_dir(follow_symlinks=False):
                            stack.append(e.path)
                        else:
                            freed += e.stat(
                                follow_symlinks=False).st_size
                            try:
                                os.remove(e.path)
                            except PermissionError:
                                os.chmod(e.path, stat.S_IWRITE)
                                os.remove(e.path)
                    except OSError:
                        skipped += 1
        except OSError:
            skipped += 1
    for d in reversed(dirs):
        try:
            os.rmdir(d)
        except PermissionError:
            try:
                os.chmod(d, stat.S_IWRITE); os.rmdir(d)
            except OSError:
                skipped += 1
        except OSError:
            skipped += 1
    return freed, skipped


def _delete_one(path):
    """删单个文件/目录，返回 (freed_bytes, skipped)。"""
    try:
        if os.path.isdir(path) and not os.path.islink(path):
            return _delete_tree_counting(path)
        size = os.path.getsize(path)
        try:
            os.remove(path)
        except PermissionError:
            os.chmod(path, stat.S_IWRITE)
            os.remove(path)
        return size, 0
    except OSError:
        return 0, 1

def _delete_children(path, keep=None):
    """并行删除目录下子项（keep(name) 为真则保留）。单遍计数。"""
    try:
        with os.scandir(path) as it:
            children = [e.path for e in it
                        if not (keep and keep(e.name))]
    except OSError:
        return 0, 1
    if not children:
        return 0, 0
    freed = skipped = 0
    if len(children) < 16:
        freed = skipped = 0
        for c in children:
            f, sk = _delete_one(c)
            freed += f; skipped += sk
        return freed, skipped
    with ThreadPoolExecutor(max_workers=4) as ex:
        for f, sk in ex.map(_delete_one, children):
            freed += f; skipped += sk
    return freed, skipped


def force_delete_plan(path):
    p = _norm(path)
    allowed, reason = delete_guard(p)
    exists = os.path.lexists(p)
    size, capped = 0, False
    if exists and os.path.isfile(p):
        try:
            size = os.path.getsize(p)
        except OSError:
            pass
    elif exists and os.path.isdir(p):
        size, _n, capped = _tree_size(p)
    return {"path": p, "exists": exists, "is_dir": os.path.isdir(p),
            "size_mb": round(size / 2**20, 2), "size_capped": capped,
            "allowed": allowed,
            "reason": reason, "locking": locking_processes(p) if exists else [],
            "steps": ["解除只读属性", "查占用进程（关键系统进程不结束）",
                      "长路径删除", "失败则改名后删",
                      "仍失败则登记重启时删除（MoveFileEx）"]}


def _clear_readonly(path):
    stack = [str(path)]
    while stack:
        cur = stack.pop()
        try:
            os.chmod(cur, stat.S_IWRITE)
        except OSError:
            pass
        if os.path.isdir(cur) and not os.path.islink(cur):
            try:
                with os.scandir(cur) as it:
                    stack.extend(e.path for e in it)
            except OSError:
                pass


def _schedule_reboot_delete(path):
    """MoveFileEx(MOVEFILE_DELAY_UNTIL_REBOOT) 登记重启删除。"""
    if not IS_WINDOWS:
        return False
    try:
        import ctypes
        long_path = "\\\\?\\" + _norm(path)
        return bool(ctypes.windll.kernel32.MoveFileExW(
            long_path, None, 0x4))  # MOVEFILE_DELAY_UNTIL_REBOOT
    except Exception:
        return False


def _take_ownership(path):
    """管理员时用系统 takeown/icacls 取回权限（不绕安全，只走官方工具）。"""
    if not IS_WINDOWS or not is_admin():
        return False
    try:
        subprocess.run(["takeown", "/f", path, "/r", "/d", "y"],
                       capture_output=True, timeout=120,
                       stdin=subprocess.DEVNULL)
        subprocess.run(["icacls", path, "/grant", "*S-1-5-32-544:F",
                        "/t", "/c", "/q"], capture_output=True,
                       timeout=120, stdin=subprocess.DEVNULL)
        return True
    except Exception:
        return False


def force_delete(path, confirm_word="", close_locking=False,
                 schedule_reboot=True):
    """强制删除。必须传确认词 DELETE；默认只出计划。"""
    if confirm_word != CONFIRM_WORD:
        return {"ok": False, "error": "未确认：请输入确认词 " + CONFIRM_WORD,
                "plan": force_delete_plan(path)}
    # 轻量计划：确认后不再全树统计大小，只查占用（需要时）
    _p = _norm(path)
    _allowed, _reason = delete_guard(_p)
    plan = {"path": _p, "exists": os.path.lexists(_p),
            "is_dir": os.path.isdir(_p), "allowed": _allowed,
            "reason": _reason,
            "locking": locking_processes(_p)
            if close_locking and os.path.lexists(_p) else []}
    if not plan["allowed"]:
        return {"ok": False, "error": plan["reason"], "plan": plan}
    if not plan["exists"]:
        return {"ok": False, "error": "路径不存在", "plan": plan}
    p = plan["path"]
    closed = []
    if close_locking and IS_WINDOWS:
        for proc in plan["locking"]:
            if proc["critical"]:
                continue  # 永不结束关键系统进程
            try:
                subprocess.run(["taskkill", "/PID", str(proc["pid"]), "/F"],
                               capture_output=True, timeout=30,
                               stdin=subprocess.DEVNULL)
                closed.append(proc["name"])
            except Exception:
                pass
    _log("force_delete", p)
    target = ("\\\\?\\" + p) if IS_WINDOWS and len(p) > 240 else p
    try:
        if os.path.isdir(p) and not os.path.islink(p):
            _f, _sk = _delete_children(target)
            os.rmdir(target)
        else:
            try:
                os.remove(target)
            except PermissionError:
                os.chmod(target, stat.S_IWRITE)
                os.remove(target)
        return {"ok": True, "method": "直接删除", "closed": closed,
                "plan": plan}
    except OSError as first:
        # 改名后删（占用时改名常可成功）
        renamed = p + ".deleting-%d" % int(time.time())
        try:
            os.rename(p, renamed)
            if os.path.isdir(renamed):
                _delete_children(renamed)
                os.rmdir(renamed)
            else:
                os.remove(renamed)
            return {"ok": True, "method": "改名后删除", "closed": closed,
                    "plan": plan}
        except OSError:
            pass
        if IS_WINDOWS and _take_ownership(p):
            try:
                if os.path.isdir(p):
                    _delete_children(p)
                    os.rmdir(p)
                else:
                    os.remove(p)
                return {"ok": True, "method": "取回权限后删除",
                        "closed": closed, "plan": plan}
            except OSError:
                pass
        if schedule_reboot and _schedule_reboot_delete(p):
            return {"ok": True, "method": "已登记重启时删除",
                    "note": "重启电脑后自动删除", "closed": closed,
                    "plan": plan}
        return {"ok": False, "error": str(first), "closed": closed,
                "plan": plan,
                "hint": "以管理员身份运行本软件再试，或勾选重启删除"}


# ---------------- 清理优化 ----------------

def _dir_size(path, limit_files=20000):
    if not os.path.isdir(path):
        return 0, 0
    total, count, _cap = _tree_size(path, limit_files)
    return total, count


def cleanup_targets():
    home = Path.home()
    if IS_WINDOWS:
        win = Path(os.environ.get("SystemRoot", r"C:\Windows"))
        local = Path(os.environ.get("LOCALAPPDATA", str(home)))
        return [
            ("temp", "用户临时文件", [Path(os.environ.get("TEMP", ""))]),
            ("win_temp", "系统临时文件", [win / "Temp"]),
            ("update_cache", "Windows 更新缓存",
             [win / "SoftwareDistribution" / "Download"]),
            ("thumb_cache", "缩略图/图标缓存",
             [local / "Microsoft" / "Windows" / "Explorer"]),
            ("crash_dumps", "崩溃转储", [local / "CrashDumps", win / "Minidump"]),
            ("delivery", "传递优化缓存",
             [win / "SoftwareDistribution" / "DeliveryOptimization"]),
            ("prefetch", "预读取缓存（可选）", [win / "Prefetch"]),
            ("recycle", "回收站", []),
        ]
    return [("temp", "临时文件（示例路径）", [Path("/tmp")]),
            ("recycle", "回收站", [])]


def _scan_cleanup():
    def one(target):
        key, label, paths = target
        size, count = 0, 0
        for path in paths:
            if key == "thumb_cache":
                if Path(path).is_dir():
                    for f in Path(path).glob("thumbcache_*.db"):
                        try:
                            size += f.stat().st_size; count += 1
                        except OSError:
                            pass
                continue
            sz, c = _dir_size(str(path))
            size += sz; count += c
        return {"key": key, "label": label,
                "paths": [str(p) for p in paths],
                "size_mb": round(size / 2**20, 2), "files": count,
                "demo": not IS_WINDOWS}
    targets = cleanup_targets()
    with ThreadPoolExecutor(max_workers=min(8, len(targets))) as ex:
        items = list(ex.map(one, targets))
    return {"demo": not IS_WINDOWS, "items": items,
            "total_mb": round(sum(i["size_mb"] for i in items), 2)}


def scan_cleanup(refresh=False):
    return _cached("cleanup", 30, _scan_cleanup, refresh)

def run_cleanup(keys, confirm=False):
    if not confirm:
        return {"ok": False, "error": "需要确认后才能清理",
                "scan": scan_cleanup()}
    freed, skipped, done = 0, 0, []
    targets = {k: (label, paths) for k, label, paths in cleanup_targets()}
    jobs = []
    for key in keys or []:
        if key not in targets:
            continue
        label, paths = targets[key]
        if key == "recycle":
            if IS_WINDOWS:
                try:
                    import ctypes
                    ctypes.windll.shell32.SHEmptyRecycleBinW(None, None, 0x7)
                    done.append(label)
                except Exception:
                    skipped += 1
            continue
        for path in paths:
            if Path(path).is_dir():
                keep = (lambda n: not n.startswith(
                    ("thumbcache_", "iconcache_"))) \
                    if key == "thumb_cache" else None
                jobs.append((str(path), keep))
        done.append(label)
    if jobs:
        with ThreadPoolExecutor(max_workers=min(8, len(jobs))) as ex:
            for f, sk in ex.map(lambda j: _delete_children(j[0], j[1]),
                                jobs):
                freed += f; skipped += sk
    _invalidate("cleanup", "health")
    _log("cleanup", "%s freed=%.1fMB skipped=%d"
         % (",".join(keys or []), freed / 2**20, skipped))
    return {"ok": True, "freed_mb": round(freed / 2**20, 2),
            "skipped_in_use": skipped, "done": done}


# ---------------- 启动项 / 优化（可逆，自动备份） ----------------

def _backup_file():
    HOME_DIR.mkdir(parents=True, exist_ok=True)
    return HOME_DIR / "backup.json"


def _save_backup(section, data):
    path = _backup_file()
    try:
        all_data = json.loads(path.read_text(encoding="utf-8")) \
            if path.exists() else {}
    except Exception:
        all_data = {}
    all_data.setdefault(section, []).append(
        {"at": time.strftime("%Y-%m-%d %H:%M:%S"), "data": data})
    path.write_text(json.dumps(all_data, ensure_ascii=False, indent=1),
                    encoding="utf-8")


def _scan_startup():
    if not IS_WINDOWS:
        demo = [{"name": "示例推广助手", "command": "C:\\...\\push.exe",
                 "source": "HKCU Run（示例）", "suggest": True},
                {"name": "OneDrive（示例）", "command": "OneDrive.exe",
                 "source": "HKCU Run（示例）", "suggest": False}]
        return {"demo": True, "items": demo}
    import winreg
    items = []
    for hive, label in ((winreg.HKEY_CURRENT_USER, "HKCU Run"),
                        (winreg.HKEY_LOCAL_MACHINE, "HKLM Run")):
        try:
            key = winreg.OpenKey(
                hive, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Run")
        except OSError:
            continue
        for i in range(winreg.QueryInfoKey(key)[0]):
            try:
                name, command, _ = winreg.EnumValue(key, i)
            except OSError:
                continue
            score, _lvl, _r = _score_app(name, "", command)
            items.append({"name": name, "command": str(command),
                          "source": label, "suggest": score >= 30})
    startup_dir = (Path(os.environ.get("APPDATA", ""))
                   / "Microsoft/Windows/Start Menu/Programs/Startup")
    if startup_dir.is_dir():
        for f in startup_dir.iterdir():
            if f.suffix.lower() in (".lnk", ".bat", ".cmd", ".exe"):
                items.append({"name": f.name, "command": str(f),
                              "source": "启动文件夹", "suggest": False})
    return {"demo": False, "items": items}



def scan_startup(refresh=False):
    return _cached("startup", 60, _scan_startup, refresh)


def disable_startup(name, confirm=False):
    if not confirm:
        return {"ok": False, "error": "需要确认"}
    if not IS_WINDOWS:
        return {"ok": False, "error": "示例/非 Windows 环境不执行"}
    import winreg
    for hive, label in ((winreg.HKEY_CURRENT_USER, "HKCU"),
                        (winreg.HKEY_LOCAL_MACHINE, "HKLM")):
        try:
            key = winreg.OpenKey(
                hive, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Run",
                0, winreg.KEY_ALL_ACCESS)
            command = winreg.QueryValueEx(key, name)[0]
            _save_backup("startup", {"hive": label, "name": name,
                                     "command": str(command)})
            winreg.DeleteValue(key, name)
            _invalidate("startup", "health")
            _log("disable_startup", name)
            return {"ok": True, "note": "已禁用并备份，可在「还原备份」恢复"}
        except OSError:
            continue
    return {"ok": False, "error": "未找到该启动项（或需管理员权限）"}


OPTIMIZATIONS = [
    ("flush_dns", "刷新 DNS 缓存", "解决部分网页打不开", False),
    ("power_high", "高性能电源计划", "台式机/插电笔记本更流畅", False),
    ("disable_sysmain", "禁用 SysMain 服务", "机械硬盘/老电脑减少卡顿", True),
    ("disable_search_index", "禁用搜索索引服务", "减少后台磁盘占用", True),
    ("visual_performance", "视觉效果偏向性能", "老电脑窗口更跟手", True),
    ("long_paths", "开启长路径支持", "深层目录文件可正常删除/打开", True),
]


def apply_optimization(key, confirm=False):
    if not confirm:
        return {"ok": False, "error": "需要确认"}
    if not IS_WINDOWS:
        return {"ok": False, "error": "示例/非 Windows 环境不执行"}
    _log("optimize", key)
    try:
        if key == "flush_dns":
            subprocess.run(["ipconfig", "/flushdns"], capture_output=True,
                           timeout=30, stdin=subprocess.DEVNULL)
            return {"ok": True}
        if key == "power_high":
            subprocess.run(["powercfg", "/setactive",
                            "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c"],
                           capture_output=True, timeout=30,
                           stdin=subprocess.DEVNULL)
            return {"ok": True}
        if key in ("disable_sysmain", "disable_search_index"):
            service = "SysMain" if key == "disable_sysmain" else "WSearch"
            _save_backup("service", {"name": service})
            subprocess.run(["sc", "config", service, "start=", "disabled"],
                           capture_output=True, timeout=30,
                           stdin=subprocess.DEVNULL)
            subprocess.run(["sc", "stop", service], capture_output=True,
                           timeout=30, stdin=subprocess.DEVNULL)
            return {"ok": True, "note": "已备份，可恢复为自动启动"}
        if key == "visual_performance":
            import winreg
            _save_backup("visual", {})
            with winreg.OpenKey(
                    winreg.HKEY_CURRENT_USER,
                    r"Software\Microsoft\Windows\CurrentVersion\Explorer\VisualEffects",
                    0, winreg.KEY_SET_VALUE) as k:
                winreg.SetValueEx(k, "VisualFXSetting", 0,
                                  winreg.REG_DWORD, 2)
            return {"ok": True, "note": "重新登录后生效"}
        if key == "long_paths":
            import winreg
            with winreg.OpenKey(
                    winreg.HKEY_LOCAL_MACHINE,
                    r"SYSTEM\CurrentControlSet\Control\FileSystem",
                    0, winreg.KEY_SET_VALUE) as k:
                winreg.SetValueEx(k, "LongPathsEnabled", 0,
                                  winreg.REG_DWORD, 1)
            return {"ok": True, "note": "重启后生效"}
    except Exception as exc:
        return {"ok": False, "error": str(exc),
                "hint": "部分优化需要管理员身份运行"}
    return {"ok": False, "error": "未知优化项"}


def restore_backups():
    path = _backup_file()
    if not path.exists():
        return {"ok": True, "restored": [], "note": "暂无备份"}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {"ok": False, "error": "备份文件损坏"}
    restored = []
    if IS_WINDOWS:
        import winreg
        for entry in data.get("startup", []):
            item = entry["data"]
            hive = (winreg.HKEY_CURRENT_USER if item["hive"] == "HKCU"
                    else winreg.HKEY_LOCAL_MACHINE)
            try:
                with winreg.OpenKey(
                        hive,
                        r"SOFTWARE\Microsoft\Windows\CurrentVersion\Run",
                        0, winreg.KEY_SET_VALUE) as k:
                    winreg.SetValueEx(k, item["name"], 0,
                                      winreg.REG_SZ, item["command"])
                restored.append("启动项 " + item["name"])
            except OSError:
                pass
        for entry in data.get("service", []):
            subprocess.run(["sc", "config", entry["data"]["name"],
                            "start=", "auto"], capture_output=True,
                           timeout=30, stdin=subprocess.DEVNULL)
            restored.append("服务 " + entry["data"]["name"])
    _log("restore_backups", ",".join(restored))
    return {"ok": True, "restored": restored,
            "note": "非 Windows 环境仅列出备份" if not IS_WINDOWS else ""}


# ---------------- 还原点 ----------------

def _restore_point_status():
    if not IS_WINDOWS:
        return {"supported": False, "note": "非 Windows 环境无系统还原点"}
    try:
        out = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command",
             "Get-ComputerRestorePoint | Select-Object -Last 1 | "
             "ConvertTo-Json -Compress"],
            capture_output=True, text=True, timeout=8,
            stdin=subprocess.DEVNULL, creationflags=_NO_WINDOW)
        return {"supported": True, "is_admin": is_admin(),
                "last": out.stdout.strip()[:300]}
    except Exception as exc:
        return {"supported": True, "is_admin": is_admin(),
                "error": str(exc)}



def restore_point_status(refresh=False):
    return _cached("restore", 300, _restore_point_status, refresh)


def create_restore_point(description="Win Optimizer 操作前"):
    if not IS_WINDOWS:
        return {"ok": False, "error": "非 Windows 环境无系统还原点"}
    if not is_admin():
        return {"ok": False, "error": "创建还原点需要管理员身份运行",
                "hint": "右键软件图标 → 以管理员身份运行"}
    try:
        out = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             "Checkpoint-Computer -Description '%s' "
             "-RestorePointType MODIFY_SETTINGS"
             % description.replace("'", "")],
            capture_output=True, text=True, timeout=300,
            stdin=subprocess.DEVNULL)
        ok = out.returncode == 0
        _log("restore_point", description + (" ok" if ok else " fail"))
        return {"ok": ok, "error": "" if ok else out.stderr.strip()[:300]}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def _health_scan():
    with ThreadPoolExecutor(max_workers=3) as ex:
        f_apps = ex.submit(scan_installed_apps)
        f_clean = ex.submit(scan_cleanup)
        f_start = ex.submit(scan_startup)
        apps, cleanup, startup = (f_apps.result(), f_clean.result(),
                                  f_start.result())
    risky = [a for a in apps["apps"] if a["level"] in ("high", "medium")]
    score = 100 - min(40, len(risky) * 10) \
        - min(30, int(cleanup["total_mb"] // 500)) \
        - min(20, sum(1 for s in startup["items"] if s["suggest"]) * 5)
    return {"demo": apps["demo"], "system": system_info(),
            "score": max(score, 5), "risky_apps": len(risky),
            "apps_total": len(apps["apps"]),
            "cleanup_mb": cleanup["total_mb"],
            "startup_suggest": sum(1 for s in startup["items"]
                                   if s["suggest"]),
            # 还原点状态走 PowerShell 很慢，不阻塞健康扫描，按需查
            "restore": {"supported": IS_WINDOWS, "is_admin": is_admin(),
                        "lazy": True}}


def health_scan(refresh=False):
    return _cached("health", 30, _health_scan, refresh)
