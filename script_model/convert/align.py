# -*- coding: utf-8 -*-
"""align — 黄金对齐：样例 .lua 自动转换 vs 手写 V2 JSON 的分检比对。

③第一增量的正确性锚。比对分层（spec §9 口径）：
- L1 结构层：忽略语义标注（rt_det/unexplained/status/unexplained_ids、
  SharedSlot 的 declared 文案与 readers、engine_env 的 constants_policy/
  injected_globals/libs）后逐键比对——期望六张零差异；
- L2 标注层：被忽略字段单独列出，供人工裁决（规则名单 vs 样例手写）。

用法：python -m script_model.convert.align [stem ...]（缺省全部六张）
"""
import json
import sys
import zipfile
from pathlib import Path

from script_model.format.base import to_dict

from .script import convert_source, sha256_of

SAMPLES = Path(__file__).resolve().parent.parent / "docs" / "format" / "samples"
ZIP = Path(r"D:/software/MDPro3/Data/script.zip")
_LIBS = ("script/utility.lua", "script/procedure.lua")
_ANNOTATION_KEYS = ("rt_det", "unexplained")
_ANNOTATED_NODES = ("EffectRecord", "SharedSlot")


def strip_annotations(d):
    """L1 语义标注剥离（就地剪枝，返回副本路径计数）。"""
    removed = []
    if isinstance(d, list):
        for x in d:
            removed += strip_annotations(x)
        return removed
    if not isinstance(d, dict):
        return removed
    kind = d.get("node")
    for k in _ANNOTATION_KEYS:
        if k in d:
            removed.append(f"{kind}.{k}")
            if k == "unexplained" or k == "rt_det":
                del d[k]
    if kind == "SharedSlot":
        for k in ("declared", "readers"):
            if k in d:
                removed.append(f"SharedSlot.{k}")
                del d[k]
    if kind == "CardScript":
        for k in ("status", "unexplained_ids"):
            if k in d:
                removed.append(f"CardScript.{k}")
                del d[k]
        ee = d.get("engine_env")
        if isinstance(ee, dict):
            for k in ("constants_policy", "injected_globals", "libs"):
                if k in ee:
                    removed.append(f"EngineEnv.{k}")
                    del ee[k]
    for v in d.values():
        removed += strip_annotations(v)
    return removed


def convert_sample(stem, zf, zip_sha):
    path = f"script/{stem}.lua"
    data = zf.read(path)
    text, _ = _decode(data)
    libs = [{"node": "LibRef", "name": p.split("/")[-1].split(".")[0],
             "sha256": sha256_of(zf.read(p))} for p in _LIBS]
    cid = int(stem[1:]) if stem[1:].isdigit() else None
    cs = convert_source(text, path=path, sha256=sha256_of(data),
                        zip_sha256=zip_sha, card_id=cid, kind="card", libs=libs)
    return to_dict(cs)


def _decode(data):
    from script_model.lua.parse import decode_source
    return decode_source(data)


def align(stem, zf, zip_sha):
    """→ (stem, 结构差异列表, 标注剥离清单)。"""
    hand = json.loads((SAMPLES / f"{stem}.json").read_text(encoding="utf-8"))
    auto = convert_sample(stem, zf, zip_sha)
    strip_annotations(hand)
    strip_annotations(auto)
    diffs = []
    _diff(hand, auto, stem, diffs)
    return stem, diffs, []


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


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    stems = sorted(p.stem for p in SAMPLES.glob("*.json")) \
        if not argv else argv
    zf = zipfile.ZipFile(ZIP)
    zip_sha = sha256_of(ZIP.read_bytes())
    total = 0
    for stem in stems:
        stem, diffs, _ = align(stem, zf, zip_sha)
        print(f"== {stem}: {len(diffs)} 处结构差异")
        for d in diffs[:20]:
            print("  ", d)
        total += len(diffs)
    print(f"align: 六张共 {total} 处结构差异" if total
          else "align: 全部对齐")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
