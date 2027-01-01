# Copyright (c) 2026 离雨 / Muse (GitHub: 3141156041-create)
# SPDX-License-Identifier: MIT · Watermark: MUSE-WM-cb91820c-7c8cf299
"""代码保护打包 · Obfuscate + encrypt + sign the release payload.

用法:
    python tools/protect_build.py build [--out build/protected]
    python tools/protect_build.py verify [--dir build/protected]

混淆: 去注释/文档字符串、字节码优化编译、抹除源码路径与行号、模块乱序、
      随机填充；加密: 每模块随机 nonce 的 HMAC 密钥流加密（encrypt-then-MAC）；
签名: manifest.json 带 HMAC 签名 + payload/每模块 SHA-256，启动时校验，
      篡改即拒绝运行。产物 payload.bin + manifest.json + hidden_imports.txt
      供 PyInstaller 以 --add-data 打进发布包，源码本身不进发布包。
"""
import argparse
import ast
import hashlib
import importlib.util
import hmac
import json
import marshal
import os
import random
import sys
import types

PROJECT = "win-optimizer"
PACKAGE = "win_optimizer"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def _keys():
    base = hashlib.sha256(
        ("win-optimizer|MUSE-WM-cb91820c-7c8cf299|muse-protected-v1").encode()).digest()
    enc = hmac.new(base, b"enc", hashlib.sha256).digest()
    mac = hmac.new(base, b"mac", hashlib.sha256).digest()
    return enc, mac


def _keystream(enc_key, nonce, length):
    out = bytearray()
    counter = 0
    while len(out) < length:
        out += hmac.new(enc_key, nonce + counter.to_bytes(8, "big"),
                        hashlib.sha256).digest()
        counter += 1
    return bytes(out[:length])


def _xor(data, stream):
    return bytes(a ^ b for a, b in zip(data, stream))


def _watermark():
    path = os.path.join(ROOT, "src", PACKAGE, "provenance.py")
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.startswith("WATERMARK"):
                return line.split("=", 1)[1].strip().strip('"')
    raise SystemExit("WATERMARK not found in provenance.py")


def _strip_code(code):
    consts = []
    for const in code.co_consts:
        if isinstance(const, types.CodeType):
            consts.append(_strip_code(const))
        else:
            consts.append(const)
    return code.replace(co_consts=tuple(consts),
                        co_filename="<" + PROJECT + ">",
                        co_firstlineno=1)


def _compile_module(path):
    with open(path, encoding="utf-8") as f:
        tree = ast.parse(f.read(), filename=path)
    # 去掉 __future__ 导入：编译期指令，运行时不应再 import（打包会漏）
    tree.body=[n for n in tree.body if not (isinstance(n, ast.ImportFrom) and n.module=="__future__")]
    # 去文档字符串（混淆一层；optimize=2 同时去 assert）
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef,
                             ast.AsyncFunctionDef, ast.ClassDef)):
            if (node.body and isinstance(node.body[0], ast.Expr)
                    and isinstance(node.body[0].value, ast.Constant)
                    and isinstance(node.body[0].value.value, str)):
                node.body = node.body[1:] or [ast.Pass()]
    ast.fix_missing_locations(tree)
    import __future__ as _fut
    code = compile(tree, "<" + PROJECT + ">", "exec", flags=_fut.annotations.compiler_flag, optimize=2)
    return _strip_code(code)


def _hidden_imports(src_dir):
    mods = set()
    for dirpath, _, files in os.walk(src_dir):
        for name in files:
            if not name.endswith(".py"):
                continue
            with open(os.path.join(dirpath, name), encoding="utf-8") as f:
                tree = ast.parse(f.read())
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        mods.add(alias.name)
                elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id=="__import__" and node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value,str):
                    mods.add(node.args[0].value)
                elif isinstance(node, ast.ImportFrom):
                    if node.level == 0 and node.module:
                        mods.add(node.module)
                        # from tkinter import filedialog/ttk、from xml.etree
                        # import ElementTree 等子模块：只加父包 PyInstaller
                        # 不会带上子模块，打包后回退窗口/功能会 ImportError。
                        for alias in node.names:
                            if alias.name == "*":
                                continue
                            full = node.module + "." + alias.name
                            try:
                                if importlib.util.find_spec(full) is not None:
                                    mods.add(full)
                            except Exception:
                                pass
    # 本包由加密载荷提供；webview 为可选依赖，CI 未装时不能强求
    mods = {m for m in mods
             if m.split(".")[0] not in (PACKAGE, "webview", "__future__")}
    return sorted(mods)


def build(out_dir):
    src_dir = os.path.join(ROOT, "src", PACKAGE)
    modules = {}
    for dirpath, _, files in os.walk(src_dir):
        for name in sorted(files):
            if not name.endswith(".py"):
                continue
            rel = os.path.relpath(os.path.join(dirpath, name), src_dir)
            parts = rel[:-3].split(os.sep)
            is_package = parts[-1] == "__init__"
            if is_package:
                parts = parts[:-1]
            mod_name = ".".join([PACKAGE] + parts)
            code = _compile_module(os.path.join(dirpath, name))
            modules[mod_name] = (marshal.dumps(code), is_package)
    enc_key, mac_key = _keys()
    names = list(modules)
    random.SystemRandom().shuffle(names)  # 模块乱序
    header_modules = {}
    blob = bytearray()
    for mod_name in names:
        plain, is_package = modules[mod_name]
        nonce = os.urandom(16)
        ct = _xor(plain, _keystream(enc_key, nonce, len(plain)))
        header_modules[mod_name] = {
            "offset": len(blob), "length": len(ct),
            "nonce": nonce.hex(),
            "mac": hmac.new(mac_key, mod_name.encode() + nonce + ct,
                            hashlib.sha256).hexdigest(),
            "sha256": hashlib.sha256(ct).hexdigest(),
            "package": is_package,
        }
        blob += ct
    header = {"project": PROJECT, "package": PACKAGE,
               "python": "%d.%d" % sys.version_info[:2],
               "blob_len": len(blob), "modules": header_modules}
    header_bytes = json.dumps(header, sort_keys=True).encode()
    padding = os.urandom(random.SystemRandom().randint(1024, 8192))
    payload = (b"MUSEP1\n" + len(header_bytes).to_bytes(4, "big")
               + header_bytes + bytes(blob) + padding)
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "payload.bin"), "wb") as f:
        f.write(payload)
    manifest = {"project": PROJECT, "package": PACKAGE,
                 "watermark": _watermark(),
                 "payload_sha256": hashlib.sha256(payload).hexdigest(),
                 "modules": {n: header_modules[n]["sha256"]
                              for n in header_modules}}
    canonical = json.dumps(manifest, sort_keys=True,
                           separators=(",", ":")).encode()
    manifest["signature"] = hmac.new(
        mac_key, canonical, hashlib.sha256).hexdigest()
    with open(os.path.join(out_dir, "manifest.json"), "w",
              encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, sort_keys=True)
    with open(os.path.join(out_dir, "hidden_imports.txt"), "w",
              encoding="utf-8", newline="\n") as f:
        f.write("\n".join(_hidden_imports(src_dir)) + "\n")
    print("protected payload:", len(modules), "modules,",
          len(payload), "bytes ->", out_dir)
    return 0


def verify(directory):
    sys.path.insert(0, ROOT)
    import protected_loader
    try:
        header, _ = protected_loader._load_verified(directory)
    except Exception as exc:
        print("Signature check: FAILED -", exc)
        return 1
    print("Signature check: OK -", len(header["modules"]), "modules,",
          PROJECT)
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["build", "verify"])
    parser.add_argument("--out", default=os.path.join(
        ROOT, "build", "protected"))
    parser.add_argument("--dir", default=os.path.join(
        ROOT, "build", "protected"))
    args = parser.parse_args(argv)
    if args.command == "build":
        return build(args.out)
    return verify(args.dir)


if __name__ == "__main__":
    raise SystemExit(main())
