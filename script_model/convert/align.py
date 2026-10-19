# -*- coding: utf-8 -*-
"""align — 黄金对齐：样例 .lua 自动转换 vs 手写 V2 JSON（spec §9 分层）。
L1 结构层：忽略语义标注（rt_det/unexplained/status/unexplained_ids、
SharedSlot.declared/readers、engine_env.constants_policy/injected_globals/
libs）逐键比对，期望六张零差异；L2 标注层：被忽略字段按两侧清单列出供人工
裁决。用法：python -m script_model.convert.align [--regold] [stem ...]
（缺省全部六张；--regold 重出样例：L1=转换器、L2=手写保留）
"""
import json
import sys
import zipfile
from pathlib import Path

from script_model.format.base import from_dict, to_dict

from .script import convert_source, sha256_of

SAMPLES = Path(__file__).resolve().parent.parent / "docs" / "format" / "samples"
ZIP = Path(r"D:/software/MDPro3/Data/script.zip")
_LIBS = ("script/utility.lua", "script/procedure.lua")
_ANNOTATION_KEYS = ("rt_det", "unexplained")
_L2_KEYS = {"SharedSlot": ("declared", "readers"),
            "CardScript": ("status", "unexplained_ids"),
            "EngineEnv": ("constants_policy", "injected_globals", "libs")}
_CONFLICTS = []   # regold 配对冲突（手写 L2 丢弃位置）；main 打印后随 regold 清空


def strip_annotations(d, path="root"):
    """L1 语义标注剥离（就地剪枝）；返回 [(位置, 键, 值摘要)] 供 L2 裁决。"""
    removed = []
    if isinstance(d, list):
        for i, x in enumerate(d):
            removed += strip_annotations(x, f"{path}[{i}]")
        return removed
    if not isinstance(d, dict):
        return removed
    kind = d.get("node")
    here = f"{path}.{kind}" if kind else path
    for k in _ANNOTATION_KEYS + _L2_KEYS.get(kind, ()):
        if k in d:
            removed.append((here, k,
                            json.dumps(d.pop(k), ensure_ascii=False)[:60]))
    for k, v in d.items():
        removed += strip_annotations(v, f"{here}.{k}")
    return removed


def regold(stem, zf, zip_sha):
    """重出样例：L1=转换器/L2=手写保留；→ (手写 L2 数, 保留数, 冲突清单)。"""
    text = (SAMPLES / f"{stem}.json").read_text(encoding="utf-8")
    n_hand = len(strip_annotations(json.loads(text)))
    auto = convert_sample(stem, zf, zip_sha)
    _CONFLICTS.clear()
    merged = to_dict(from_dict(_merge(auto, json.loads(text), stem)))
    n_keep = len(strip_annotations(json.loads(json.dumps(merged))))
    out = json.dumps(merged, ensure_ascii=False, indent=1) + "\n"
    (SAMPLES / f"{stem}.json").write_text(out, encoding="utf-8")
    return n_hand, n_keep, list(_CONFLICTS)


def _merge(auto, hand, path="root"):
    """L1 取 auto；L2 标注键取 hand。列表配对可靠性递减：node_id/name 键 >
    (node,span) 多重集（插入/删除不串位）> 等长按位；不等长且无判别键则放弃
    迁移并记冲突——宁可丢标注，不把 L2 挂到错误节点。"""
    if isinstance(auto, dict) and isinstance(hand, dict):
        skip = _ANNOTATION_KEYS + _L2_KEYS.get(auto.get("node"), ())
        out = {k: (v if k in skip or k not in hand
                   else _merge(v, hand[k], f"{path}.{k}"))
               for k, v in auto.items()}
        for k in skip:
            if k in hand:
                out[k] = hand[k]
        return out
    if isinstance(auto, list) and isinstance(hand, list):
        return _merge_list(auto, hand, path)
    return auto


def _merge_list(auto, hand, path):
    if _keyed(auto) and _keyed(hand):
        hmap = {h.get("node_id") or h.get("name"): h for h in hand}
        return [_merge(a, hmap.get(a.get("node_id") or a.get("name"), {}),
                       f"{path}[{a.get('node_id') or a.get('name')}]")
                for a in auto]
    if _signed(auto) and _signed(hand):
        groups = {}
        for h in hand:
            groups.setdefault((h["node"], h["span"]), []).append(h)
        out = []
        for i, a in enumerate(auto):
            g = groups.get((a["node"], a["span"]))
            h = g.pop(0) if g else {}
            out.append(_merge(a, h, f"{path}[{i}]"))
        lost = sum(len(g) for g in groups.values())
        if lost:
            _CONFLICTS.append(f"{path}: 手写 {lost} 个节点无对应，其 L2 丢弃")
        return out
    if len(auto) != len(hand):
        _CONFLICTS.append(f"{path}: 列表长 {len(auto)}/{len(hand)} 无可配对键")
        return auto
    return [_merge(a, h, f"{path}[{i}]") for i, (a, h) in
            enumerate(zip(auto, hand))]


def _keyed(xs):
    """列表所有元素均带 node_id/name 键（可按键配对）。"""
    return all(isinstance(x, dict) and (x.get("node_id") or x.get("name"))
               for x in xs)


def _signed(xs):
    """列表所有元素均带 node+span（可按多重集配对）。"""
    return all(isinstance(x, dict) and isinstance(x.get("node"), str)
               and isinstance(x.get("span"), int) for x in xs)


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
