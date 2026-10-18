# -*- coding: utf-8 -*-
"""samples — 固定样例清单与文件完整性（check 的第①道检查）。

- 样例集合与 EXPECTED_CARDS 一一对应（删样例/多样例即 FAIL）；
- 每张 .json 必有同名 .lua，SHA-256 == source.sha256（.lua 经 .gitattributes
  `-text` 按字节保留，checkout 后哈希不变）；
- zip 不可达时**跳过** zip_sha256 复核（不产出误报），可达时核对。
"""
import hashlib
from pathlib import Path

EXPECTED_CARDS = [2139640, 41546, 3280747, 11398951, 74701381, 49721684]
ZIP = Path(r"D:/software/MDPro3/Data/script.zip")
_ZIP_SHA = None


def _zip_sha():
    """zip SHA-256；不可达返回 None（调用方据此跳过核验）。"""
    global _ZIP_SHA
    if _ZIP_SHA is None:
        _ZIP_SHA = (hashlib.sha256(ZIP.read_bytes()).hexdigest()
                    if ZIP.exists() else None)
    return _ZIP_SHA


def check_files(samples_dir, raw_by_card, errs):
    """清单与文件完整性；raw_by_card={card_id: (path, raw)} 由 check.py 装配。"""
    found = sorted(p.stem for p in samples_dir.glob("*.json"))
    want = sorted(f"c{c}" for c in EXPECTED_CARDS)
    if found != want:
        errs.append(f"样例清单不符：期望 {want}，实际 {found}")
    zip_sha = _zip_sha()
    for cid, (path, raw) in sorted(raw_by_card.items()):
        if raw.get("card_id") != cid or path.stem != f"c{cid}":
            errs.append(f"{path.name}: card_id 与文件名不符")
        lua = path.with_suffix(".lua")
        if not lua.exists():
            errs.append(f"{path.name}: 缺 {lua.name}")
            continue
        sha = hashlib.sha256(lua.read_bytes()).hexdigest()
        if sha != raw["source"]["sha256"]:
            errs.append(f"{path.name}: .lua SHA 与 source.sha256 不符")
        if zip_sha is not None and raw["source"]["zip_sha256"] != zip_sha:
            errs.append(f"{path.name}: zip_sha256 与本机 script.zip 不符")
