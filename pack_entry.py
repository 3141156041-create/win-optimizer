# Copyright (c) 2026 离雨 / Muse (GitHub: 3141156041-create)
# SPDX-License-Identifier: MIT · Watermark: MUSE-WM-cb91820c-7c8cf299
"""打包入口：双击（无参数）打开图形窗口；带参数走原命令行。"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "src"))

# 代码保护：发布包内有加密载荷时先校验签名再解密加载（篡改拒绝启动）；
# 源码运行无载荷则跳过，走 src/ 正常导入。
try:
    import protected_loader as _protected_loader
    _protected_loader.install()
except ModuleNotFoundError:
    pass
except Exception as _protected_exc:
    try:
        with open(os.path.join(os.path.dirname(
                os.path.abspath(sys.argv[0])), "win-optimizer.log"),
                "a", encoding="utf-8") as _f:
            _f.write("protected payload rejected: %s\n" % _protected_exc)
    except Exception:
        pass
    raise SystemExit(1)


def _attach_console():
    """Windows 无黑框 exe 带参数运行时，临时打开控制台显示命令行输出。"""
    if not sys.platform.startswith("win"):
        return
    try:
        sys.stdout.write("")
        return  # 已有可用控制台
    except Exception:
        pass
    try:
        import ctypes
        ctypes.windll.kernel32.AllocConsole()
        sys.stdout = open("CONOUT$", "w", encoding="utf-8", errors="replace")
        sys.stderr = open("CONOUT$", "w", encoding="utf-8", errors="replace")
        sys.stdin = open("CONIN$", "r", encoding="utf-8", errors="replace")
    except Exception:
        pass


def main():
    args = sys.argv[1:]
    if args and args[0] in ("--about", "--verify-integrity"):
        _attach_console()
        from win_optimizer.provenance import about_text, verify_manifest
        print(about_text())
        if args[0] == "--verify-integrity":
            import os as _os
            _root = _os.path.dirname(_os.path.abspath(__file__))
            _ok, _problems = verify_manifest(_root)
            print("Integrity:", "OK" if _ok else "FAILED")
            for _p in _problems:
                print(" -", _p)
            return 0 if _ok else 1
        return 0
    if args == ["--self-test"]:
        # windowed exe 无控制台时 stdout/stderr 可能是 None，print 会崩
        for _name in ("stdout", "stderr", "stdin"):
            if getattr(sys, _name) is None:
                setattr(sys, _name, open(os.devnull,
                                         "w" if _name != "stdin" else "r"))
        from win_optimizer.webui import self_test
        return self_test()
    if args == ["--tk"]:
        from win_optimizer.gui import main as gui_main
        return gui_main()
    if not args or args == ["--gui"]:
        # Clean minimal window (web UI in an app-mode window); no crash:
        # windowed exes may have stdout/stderr = None.
        for name in ("stdout", "stderr", "stdin"):
            if getattr(sys, name) is None:
                setattr(sys, name, open(os.devnull, "w" if name != "stdin" else "r"))
        try:
            from win_optimizer.webui import main as web_main
            return web_main()
        except Exception:
            import traceback
            try:
                log = os.path.join(os.path.dirname(os.path.abspath(sys.argv[0])),
                                   "win-optimizer.log")
                with open(log, "a", encoding="utf-8") as f:
                    f.write(traceback.format_exc())
            except Exception:
                pass
            try:
                from win_optimizer.gui import main as gui_main
                return gui_main()
            except Exception:
                import traceback as _tb
                try:
                    with open(os.path.join(os.path.dirname(
                            os.path.abspath(sys.argv[0])),
                            "win-optimizer.log"), "a", encoding="utf-8") as _f:
                        _f.write(_tb.format_exc())
                except Exception:
                    pass
                return 1
    _attach_console()
    from win_optimizer.cli import main as cli_main
    return cli_main(args)


if __name__ == "__main__":
    raise SystemExit(main())
