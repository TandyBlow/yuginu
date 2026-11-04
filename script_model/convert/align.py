# -*- coding: utf-8 -*-
"""align — 黄金对齐：样例 .lua 自动转换 vs 手写 V2 JSON（spec §9 分层）。
L1 结构层：忽略语义标注（rt_det/unexplained/status/unexplained_ids、
SharedSlot.declared/readers、engine_env.constants_policy/injected_globals/
libs）逐键比对，期望六张零差异；L2 标注层：被忽略字段按两侧清单列出供人工
裁决。用法：python -m script_model.convert.align [--regold] [stem ...]
（缺省全部六张；--regold 重出样例：L1=转换器、L2=手写保留，见 regold.py）
"""
import json
import os
import sys
import zipfile
from pathlib import Path

from script_model.format.base import to_dict

from .regold import regold, strip_annotations
from .script import convert_source, sha256_of

SAMPLES = Path(__file__).resolve().parent.parent / "docs" / "format" / "samples"
ZIP = Path(os.environ.get("SCRIPT_MODEL_LUA_ZIP")
           or r"D:/software/MDPro3/Data/script.zip")
# 与 build 注入的 LibRef 同集同序（build 取 LIB_FILES sorted 后发列——
# constant/procedure/utility 即 sorted 序）：样例与全池的 engine_env.libs
# 必须一致——运行时加载出处清单，非依赖图（convert-spec 裁决）。
_LIBS = ("script/constant.lua", "script/procedure.lua", "script/utility.lua")


def convert_sample(stem, zf, zip_sha):
    path = f"script/{stem}.lua"
    data = zf.read(path)
    from script_model.lua.parse import decode_source
    text, _ = decode_source(data)
    libs = [{"node": "LibRef", "name": p.split("/")[-1].split(".")[0],
             "sha256": sha256_of(zf.read(p))} for p in _LIBS]
    cid = int(stem[1:]) if stem[1:].isdigit() else None
    cs = convert_source(text, path=path, sha256=sha256_of(data),
                        zip_sha256=zip_sha, card_id=cid, kind="card", libs=libs)
    return to_dict(cs)


def align(stem, zf, zip_sha):
    """→ (stem, L1 结构差异列表, (手写 L2 清单, 自动 L2 清单))。"""
    hand = json.loads((SAMPLES / f"{stem}.json").read_text(encoding="utf-8"))
    auto = convert_sample(stem, zf, zip_sha)
    hand_l2 = strip_annotations(hand)
    auto_l2 = strip_annotations(auto)
    diffs = []
    _diff(hand, auto, stem, diffs)
    return stem, diffs, (hand_l2, auto_l2)


def _diff(a, b, path, out):
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a:
                out.append(f"{path}.{k}: 自动多出 {json.dumps(b[k])[:80]}")
            elif k not in b:
                out.append(f"{path}.{k}: 手写独有 {json.dumps(a[k])[:80]}")
            else:
                _diff(a[k], b[k], f"{path}.{k}", out)
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            out.append(f"{path}: 列表长 {len(a)} vs {len(b)}")
        else:
            for i, (x, y) in enumerate(zip(a, b)):
                _diff(x, y, f"{path}[{i}]", out)
    elif a != b:
        out.append(f"{path}: {json.dumps(a)[:60]} != {json.dumps(b)[:60]}")


def _print_l2(hand_l2, auto_l2):
    """L2 标注层清单：手写 vs 自动规则两侧对照，供人工裁决。"""
    hmap = {(p, k): v for p, k, v in hand_l2}
    amap = {(p, k): v for p, k, v in auto_l2}
    print(f"  -- L2 标注：手写 {len(hmap)} / 自动 {len(amap)} 处")
    for pos, k in sorted(set(hmap) | set(amap)):
        hv, av = hmap.get((pos, k)), amap.get((pos, k))
        tag = "两侧" if hv is not None and av is not None else (
            "仅手写" if hv is not None else "仅自动")
        tail = f" = {hv}" if hv == av else f": 手写={hv} 自动={av}"
        print(f"  L2[{tag}] {pos}.{k}{tail}")


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    regold_mode = "--regold" in argv
    argv = [a for a in argv if a != "--regold"]
    stems = argv or sorted(p.stem for p in SAMPLES.glob("*.json"))
    zf = zipfile.ZipFile(ZIP)
    zip_sha = sha256_of(ZIP.read_bytes())
    if regold_mode:
        for stem in stems:
            n0, n1, conflicts = regold(stem, zf, zip_sha)
            print(f"regold: {stem} 重出，L2 手写 {n0} → 保留 {n1}")
            for c in conflicts:
                print(f"  冲突: {c}")
        return 0
    total = 0
    for stem in stems:
        stem, diffs, (hand_l2, auto_l2) = align(stem, zf, zip_sha)
        print(f"== {stem}: {len(diffs)} 处结构差异")
        for d in diffs[:20]:
            print("  ", d)
        total += len(diffs)
        _print_l2(hand_l2, auto_l2)
    print("align: " + (f"六张共 {total} 处结构差异" if total else "全部对齐"))
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
