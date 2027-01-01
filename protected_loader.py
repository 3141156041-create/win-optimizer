# Copyright (c) 2026 离雨 / Muse (GitHub: 3141156041-create)
# SPDX-License-Identifier: MIT · Watermark: MUSE-WM-cb91820c-7c8cf299
"""代码保护运行时加载器 · Protected payload loader.

发布包（exe）不含源码：业务代码以加密字节码载荷（payload.bin）随包分发，
启动时先校验 HMAC 签名与每模块哈希，校验通过才在内存中解密加载；
载荷被篡改则拒绝启动。源码运行（无载荷）时不介入，走 src/ 正常导入。
"""
import hashlib
import hmac
import importlib.abc
import importlib.machinery
import json
import marshal
import os
import sys

PROJECT = "win-optimizer"
PACKAGE = "win_optimizer"
WATERMARK = "MUSE-WM-cb91820c-7c8cf299"
MAGIC = b"MUSEP1\n"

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


class IntegrityError(RuntimeError):
    """载荷签名/哈希校验失败（疑似篡改）。"""


def _payload_dir():
    env = os.environ.get("MUSE_PROTECTED_DIR")
    if env and os.path.isfile(os.path.join(env, "payload.bin")):
        return env
    candidates = []
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidates.append(os.path.join(meipass, "protected"))
    if getattr(sys, "frozen", False):
        candidates.append(os.path.join(
            os.path.dirname(os.path.abspath(sys.executable)), "protected"))
    for cand in candidates:
        if os.path.isfile(os.path.join(cand, "payload.bin")):
            return cand
    return None


def _load_verified(directory):
    with open(os.path.join(directory, "payload.bin"), "rb") as f:
        payload = f.read()
    with open(os.path.join(directory, "manifest.json"),
              encoding="utf-8") as f:
        manifest = json.load(f)
    _, mac_key = _keys()
    signature = manifest.pop("signature", "")
    canonical = json.dumps(manifest, sort_keys=True,
                           separators=(",", ":")).encode()
    expect = hmac.new(mac_key, canonical, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(signature, expect):
        raise IntegrityError("manifest signature mismatch")
    if hashlib.sha256(payload).hexdigest() != manifest["payload_sha256"]:
        raise IntegrityError("payload hash mismatch")
    if manifest.get("project") != PROJECT:
        raise IntegrityError("payload project mismatch")
    if not payload.startswith(MAGIC):
        raise IntegrityError("payload magic mismatch")
    hlen = int.from_bytes(payload[len(MAGIC):len(MAGIC) + 4], "big")
    header = json.loads(payload[len(MAGIC) + 4:len(MAGIC) + 4 + hlen])
    if header.get("python") != "%d.%d" % sys.version_info[:2]:
        raise IntegrityError("payload python version mismatch")
    blob = payload[len(MAGIC) + 4 + hlen:
                   len(MAGIC) + 4 + hlen + header["blob_len"]]
    return header, blob


class _Loader(importlib.abc.Loader):
    def __init__(self, header, blob):
        self._header = header
        self._blob = blob

    def create_module(self, spec):
        return None

    def exec_module(self, module):
        info = self._header["modules"][module.__name__]
        ct = self._blob[info["offset"]:info["offset"] + info["length"]]
        if hashlib.sha256(ct).hexdigest() != info["sha256"]:
            raise IntegrityError("module hash mismatch: " + module.__name__)
        enc_key, mac_key = _keys()
        nonce = bytes.fromhex(info["nonce"])
        mac = hmac.new(mac_key, module.__name__.encode() + nonce + ct,
                       hashlib.sha256).hexdigest()
        if not hmac.compare_digest(mac, info["mac"]):
            raise IntegrityError("module mac mismatch: " + module.__name__)
        code = marshal.loads(_xor(ct, _keystream(enc_key, nonce, len(ct))))
        module.__file__ = "<protected>/" + module.__name__
        if info.get("package"):
            module.__path__ = []
        exec(code, module.__dict__)


class _Finder(importlib.abc.MetaPathFinder):
    def __init__(self, header, blob):
        self._header = header
        self._loader = _Loader(header, blob)

    def find_spec(self, fullname, path=None, target=None):
        info = self._header["modules"].get(fullname)
        if info is None:
            return None
        spec = importlib.machinery.ModuleSpec(
            fullname, self._loader, is_package=bool(info.get("package")))
        if info.get("package"):
            spec.submodule_search_locations = []
        return spec


def install():
    """有加密载荷则校验并接管本包导入；无载荷返回 False（源码模式）。"""
    directory = _payload_dir()
    if directory is None:
        return False
    header, blob = _load_verified(directory)
    sys.meta_path.insert(0, _Finder(header, blob))
    return True
