# -*- coding: utf-8 -*-
"""regold — 黄金样例重出与 L1/L2 分层工具：strip_annotations 剥离语义标注
供比对与计数；regold 以转换器输出为 L1、手写标注为 L2 重出样例。列表配对
可靠性分级：node_id/name 键（丢失即报）> (node,span) 分组（组内等数才按序
配，数不等即冲突，杜绝同签名歧义串挂）> 内容相等按位（无判别键时防重序
错挂）；任一歧义即放弃迁移并记 _CONFLICTS——宁可丢标注，不把 L2 挂到错误
节点（裁决一：转换器为 L1 基准）。"""
import copy
import json

from script_model.format.base import from_dict, to_dict

_ANNOTATION_KEYS = ("rt_det", "unexplained")
_L2_KEYS = {"SharedSlot": ("declared", "readers"),
            "CardScript": ("status", "unexplained_ids"),
            "EngineEnv": ("constants_policy", "injected_globals", "libs")}
_CONFLICTS = []   # 重出配对冲突（手写 L2 丢弃位置）；regold 每样例清空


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
    from .align import SAMPLES, convert_sample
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
    """L1 取 auto；L2 标注键取 hand；列表配对见 _merge_list。"""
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
    """配对可靠性递减；歧义即冲突，不做位置外推。"""
    if _keyed(auto) and _keyed(hand):
        hmap = {h.get("node_id") or h.get("name"): h for h in hand}
        out = [_merge(a, hmap.get(a.get("node_id") or a.get("name"), {}),
                      f"{path}[{a.get('node_id') or a.get('name')}]")
               for a in auto]
        used = {a.get("node_id") or a.get("name") for a in auto}
        _lost(path, [h.get("node_id") or h.get("name") for h in hand
                     if (h.get("node_id") or h.get("name")) not in used],
              "键无对应，")
        return out
    if _signed(auto) and _signed(hand):
        sig = lambda x: (x["node"], x["span"])
        ag, hg = {}, {}
        for a in auto:
            ag.setdefault(sig(a), []).append(a)
        for h in hand:
            hg.setdefault(sig(h), []).append(h)
        pairs, amb = {}, []
        for s, hs in hg.items():
            if len(ag.get(s, [])) == len(hs):
                pairs[s] = list(hs)
            else:
                amb.append(s)
        out = []
        for a in auto:
            hs = pairs.get(sig(a))
            out.append(_merge(a, hs.pop(0) if hs else {},
                              f"{path}[{sig(a)[0]}@{sig(a)[1]}]"))
        _lost(path, [f"{s[0]}@{s[1]}" for s in amb for _ in hg[s]],
              "同签名数目不等，")
        return out
    if len(auto) == len(hand) and all(isinstance(x, dict)
                                      for x in auto + hand):
        out, mism = [], 0
        for i, (a, h) in enumerate(zip(auto, hand)):
            if _l1(h) == _l1(a):
                out.append(_merge(a, h, f"{path}[{i}]"))
            else:
                mism += 1
                out.append(_merge(a, {}, f"{path}[{i}]"))
        if mism:
            _CONFLICTS.append(f"{path}: {mism} 个位置内容不一致（可能重序），"
                              f"其手写 L2 不迁移")
        return out
    if len(auto) != len(hand):
        _CONFLICTS.append(f"{path}: 列表长 {len(auto)}/{len(hand)}，无可配对"
                          f"键，手写 L2 不迁移")
    return auto


def _lost(path, labels, why):
    """统一报告未迁移的手写标注（labels 非空才记）。"""
    if labels:
        head = ", ".join(str(x) for x in labels[:3])
        more = "…" if len(labels) > 3 else ""
        _CONFLICTS.append(f"{path}: {why}丢弃 {len(labels)} 处手写标注"
                          f"（{head}{more}）")


def _keyed(xs):
    """列表所有元素均带 node_id/name 键（可按键配对）。"""
    return all(isinstance(x, dict) and (x.get("node_id") or x.get("name"))
               for x in xs)


def _signed(xs):
    """列表所有元素均带 node+span（可按 (node,span) 分组配对）。"""
    return all(isinstance(x, dict) and isinstance(x.get("node"), str)
               and isinstance(x.get("span"), int) for x in xs)


def _l1(d):
    """dict 的 L1 视图规范化串（剥离语义标注），用于内容一致性比对。"""
    v = copy.deepcopy(d)
    strip_annotations(v)
    return json.dumps(v, sort_keys=True, ensure_ascii=False)
