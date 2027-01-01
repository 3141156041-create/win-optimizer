# Copyright (c) 2026 离雨 / Muse (GitHub: 3141156041-create)
# SPDX-License-Identifier: MIT · Watermark: MUSE-WM-cb91820c-7c8cf299
"""命令行 · CLI. Destructive actions need explicit confirmation."""
import argparse
import json

from . import __version__, engine, updates
from .i18n import LANGS


def _print(obj):
    print(json.dumps(obj, ensure_ascii=False, indent=1))


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="win-optimizer",
        description="Windows深度优化：流氓软件卸载、顽固文件强制删除、清理优化")
    parser.add_argument("--version", action="version",
                        version="win-optimizer " + __version__)
    parser.add_argument("--lang", default="zh-CN", choices=LANGS)
    sub = parser.add_subparsers(dest="cmd")
    sub.add_parser("scan", help="健康扫描")
    sub.add_parser("apps", help="扫描已安装/疑似流氓软件")
    sub.add_parser("startup", help="启动项")
    clean = sub.add_parser("clean", help="垃圾清理（默认只扫描）")
    clean.add_argument("--keys", default="temp,win_temp,update_cache,"
                       "thumb_cache,crash_dumps,delivery,recycle")
    clean.add_argument("--confirm", action="store_true")
    plan = sub.add_parser("plan", help="强制删除计划（不删除）")
    plan.add_argument("path")
    delete = sub.add_parser("delete", help="强制删除（需确认词 DELETE）")
    delete.add_argument("path")
    delete.add_argument("--confirm-word", default="")
    delete.add_argument("--close-locking", action="store_true")
    delete.add_argument("--no-reboot", action="store_true")
    sub.add_parser("restore-point", help="创建系统还原点（需管理员）")
    sub.add_parser("restore-backups", help="恢复启动项/服务备份")
    sub.add_parser("update", help="检查更新")
    args = parser.parse_args(argv)

    if args.cmd in (None, "scan"):
        _print(engine.health_scan())
    elif args.cmd == "apps":
        _print(engine.scan_installed_apps())
    elif args.cmd == "startup":
        _print(engine.scan_startup())
    elif args.cmd == "clean":
        if args.confirm:
            _print(engine.run_cleanup(args.keys.split(","), confirm=True))
        else:
            _print(engine.scan_cleanup())
            print("加 --confirm 才真正清理")
    elif args.cmd == "plan":
        _print(engine.force_delete_plan(args.path))
    elif args.cmd == "delete":
        _print(engine.force_delete(
            args.path, confirm_word=args.confirm_word,
            close_locking=args.close_locking,
            schedule_reboot=not args.no_reboot))
    elif args.cmd == "restore-point":
        _print(engine.create_restore_point())
    elif args.cmd == "restore-backups":
        _print(engine.restore_backups())
    elif args.cmd == "update":
        _print(updates.check_software_update())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
