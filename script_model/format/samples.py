# -*- coding: utf-8 -*-
"""samples — 固定样例清单与文件完整性（check 的第①道检查）。

- 样例集合与 EXPECTED_CARDS 一一对应（删样例/多样例即 FAIL）；
- 每张 .json 必有同名 .lua，SHA-256 == source.sha256（.lua 经 .gitattributes
  `-text` 按字节保留，checkout 后哈希不变）；
- zip 不可达时**跳过** zip_sha256 复核（不产出误报），可达时核对。
"""
import hashlib
import os
from pathlib import Path

EXPECTED_CARDS = [2139640, 41546, 3280747, 11398951, 74701381, 49721684]
ZIP = Path(os.environ.get("SCRIPT_MODEL_LUA_ZIP")
           or r"D:/software/MDPro3/Data/script.zip")
_ZIP_SHA = None


def _zip_sha():
    """zip SHA-256；不可达返回 None（调用方据此跳过核验）。"""
    global _ZIP_SHA
    if _ZIP_SHA is None:
        _ZIP_SHA = (hashlib.sha256(ZIP.read_bytes()).hexdigest()
                    if ZIP.exists() else None)
    return _ZIP_SHA


def check_files(samples_dir, raw_by_card, errs):
    """清单与文件完整性；raw_by_card={card_id: (path, raw)} 由 check.py 装配。

    单样例的结构缺损（非对象/缺 source/SHA 缺失）记 FAIL 后继续，不抛异常
    （三审：文件级异常与对象级同等对待）。"""
    found = sorted(p.stem for p in samples_dir.glob("*.json"))
    want = sorted(f"c{c}" for c in EXPECTED_CARDS)
    if found != want:
        errs.append(f"样例清单不符：期望 {want}，实际 {found}")
    zip_sha = _zip_sha()
    for cid, (path, raw) in sorted(raw_by_card.items()):
        if not isinstance(raw, dict) or raw.get("node") != "CardScript":
            errs.append(f"{path.name}: 顶层缺损，跳过文件完整性检查")
            continue
        kind = raw.get("kind")
        if path.stem[1:].isdigit() and kind != "card":
            errs.append(f"{path.name}: c<id> 文件名要求 kind=card，得 {kind!r}")
        if kind == "card" and (
                raw.get("card_id") != cid or path.stem != f"c{cid}"):
            # kind 必填由 schema 兜底；缺失时此分支不触发（schema 已 FAIL）
            errs.append(f"{path.name}: card_id 与文件名不符")
        lua = path.with_suffix(".lua")
        if not lua.exists():
            errs.append(f"{path.name}: 缺 {lua.name}")
            continue
        src = raw.get("source")
        sha = src.get("sha256") if isinstance(src, dict) else None
        if not isinstance(sha, str):
            errs.append(f"{path.name}: source.sha256 缺失或非字符串")
            continue
        if hashlib.sha256(lua.read_bytes()).hexdigest() != sha:
            errs.append(f"{path.name}: .lua SHA 与 source.sha256 不符")
        if zip_sha is not None and src.get("zip_sha256") != zip_sha:
            errs.append(f"{path.name}: zip_sha256 与本机 script.zip 不符")
