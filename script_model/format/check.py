# -*- coding: utf-8 -*-
"""check — ②固定样例与格式一致性验证（schema-first，十道检查）。

① 样例清单与文件完整性（samples.py）：glob 与 EXPECTED_CARDS 一一对应（删样例
   即 FAIL），.lua 存在且 SHA-256 == source.sha256，zip_sha256 可达时复核；
② JSON Schema：schema-first，样例先过落盘 schema 再做对象级检查；
③ 防漂移：落盘 schema 与模型重新生成一致（含「字段缺显式 SCHEMA 记号即生成
   报错」的完整性约束）；
④ round-trip：JSON → dataclass → JSON **结构等价**（canonical 逐键一致）且
   **键序稳定**（按 dataclass 声明序，非字节比较）；
⑤ 类型树：按各类 SCHEMA 记号递归校验；
⑥ goto/Label：同函数作用域内每个 Goto 有同名 Label 落点（FuncLit 独立标签域）；
⑦ 引用解析：handlers/view 指向存在的函数；<函数名>@<行号> 步骤引用的行号在
   该函数的 span 集内；AssocCheck.against 指向存在的效果/函数；
⑧ view↔handlers 一致：PhasesView 四槽位与 handlers 对应角色逐一相等；
⑨ UNEXPLAINED 汇总一致：unexplained 节点与 unresolved_writer 均计入，
   unexplained_ids 与实际引用键集合相等（EffectRecord→node_id，
   SharedSlot→slot/<name>，其余→<函数名>@<行号>）；
⑩ 状态一致：存在 UNEXPLAINED ⇔ status=partial。

用法：python -m script_model.format.check
"""
import json
import sys
from pathlib import Path

import jsonschema

from .base import check_key_order, check_types, from_dict, to_dict
from .gen_schema import build
from .samples import check_files
from .script import CardScript

if sys.stdout.encoding != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

SAMPLES = Path(__file__).resolve().parent.parent / "docs" / "format" / "samples"
SCHEMA = Path(__file__).resolve().parent / "schema" / "atom_effect_v2.schema.json"
_VIEW_ROLES = (("activation_check", "condition"), ("cost", "cost"),
               ("targets", "target"), ("resolution", "operation"))


def _canon(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True)


def _refkey(d, scope):
    """可携带 unexplained 的节点的引用键（⑨ 的口径）。"""
    if d.get("node") == "EffectRecord":
        return d.get("node_id")
    if d.get("node") == "SharedSlot":
        return f"slot/{d.get('name')}"
    return f"{scope}@{d.get('span')}"


def _walk(d, scope, label_scope, chk):
    """dict 树遍历：scope=函数名（引用键），label_scope=goto 标签域。"""
    if isinstance(d, list):
        for x in d:
            _walk(x, scope, label_scope, chk)
        return
    if not isinstance(d, dict):
        return
    kind = d.get("node")
    sp = d.get("span")
    if isinstance(sp, int):
        chk.setdefault("spans", {}).setdefault(scope, set()).add(sp)
    if kind == "GotoStep":
        chk.setdefault("gotos", []).append((d.get("label"), label_scope))
    elif kind == "LabelStep":
        chk.setdefault("labels", {}).setdefault(label_scope, set()).add(d.get("label"))
    elif kind == "FuncLit":
        _walk(d.get("body"), scope, f"{scope}:lit@{id(d)}", chk)
        return
    if isinstance(d.get("unexplained"), dict):
        chk.setdefault("unexp", set()).add(_refkey(d, scope))
    if kind == "SharedSlot" and isinstance(d.get("unresolved_writer"), dict):
        chk.setdefault("unexp", set()).add(f"slot/{d.get('name')}")
    if kind == "EffectRecord":
        chk.setdefault("eff_ids", []).append(d.get("node_id"))
        hs = d.get("handlers") or {}
        chk.setdefault("fn_refs", []).append((d.get("node_id"), list(hs.values())))
        view = d.get("view") or {}
        chk.setdefault("views", []).append(
            (d.get("node_id"), hs, {k: view.get(k) for k, _ in _VIEW_ROLES}))
        for r in d.get("labels") or []:
            for c in (r.get("obj_ref") or {}).get("assoc_checks") or []:
                chk.setdefault("againsts", []).append(c.get("against"))
        if isinstance(d.get("label_object"), dict):
            for c in d["label_object"].get("assoc_checks") or []:
                chk.setdefault("againsts", []).append(c.get("against"))
    if kind == "AssocCheck" and d.get("against"):
        chk.setdefault("againsts", []).append(d.get("against"))
    for key in ("writers", "readers", "written_by", "read_by"):
        for r in d.get(key) or []:
            chk.setdefault("step_refs", []).append(r)
    for v in d.values():
        if isinstance(v, (dict, list)):
            _walk(v, scope, label_scope, chk)


def check_sample(path, schema, errs):
    raw = json.loads(path.read_text(encoding="utf-8"))
    for e in jsonschema.Draft202012Validator(schema).iter_errors(raw):
        errs.append(f"{path.name}: schema: {e.message[:160]}")
    if not isinstance(raw, dict) or not all(
            k in raw for k in ("node", "source", "card_id", "status",
                               "unexplained_ids")):
        errs.append(f"{path.name}: 顶层关键字段缺失（详见 schema 错误），跳过对象级检查")
        return (path, raw)
    check_key_order(raw, errs, path.name)
    try:
        cs = from_dict(raw)
        rt = to_dict(cs)
    except Exception as e:  # 转换崩溃也要汇总为 FAIL，不许 traceback
        errs.append(f"{path.name}: from_dict/to_dict 异常 {type(e).__name__}: {e}")
        return (path, raw)
    if not isinstance(cs, CardScript):
        errs.append(f"{path.name}: 顶层不是 CardScript")
    if _canon(rt) != _canon(raw):
        errs.append(f"{path.name}: round-trip 结构不一致")
    errs.extend(f"{path.name}: {e}" for e in check_types(cs))
    _check_refs(raw, chk := {})
    _resolve(chk, raw, errs, path.name)
    return (path, raw)


def _check_refs(raw, chk):
    """⑦⑨ 的收集：树遍历 + 函数域装配。"""
    _walk(raw, "top", "top", chk)
    for fn, fd in (raw.get("functions") or {}).items():
        _walk(fd, fn, fn, chk)
    _walk(raw.get("top_body") or {}, "top", "top", chk)


def _resolve(chk, raw, errs, name):
    for lbl, lscope in chk.get("gotos", []):
        if lbl not in chk.get("labels", {}).get(lscope, set()):
            errs.append(f"{name}: goto {lbl!r} 无同作用域 Label 落点")
    ids = chk.get("eff_ids", [])
    if len(ids) != len(set(ids)):
        errs.append(f"{name}: effect node_id 重复")
    fns = set((raw.get("functions") or {}).keys())
    spans = chk.get("spans", {})
    for eid, refs in chk.get("fn_refs", []):
        for r in refs:
            key = r[3:] if isinstance(r, str) and r.startswith("fn/") else r
            if key not in fns:
                errs.append(f"{name}: 效果 {eid} 引用不存在的函数 {r!r}")
    for eid, hs, view in chk.get("views", []):
        for vk, role in _VIEW_ROLES:
            if view.get(vk) and view[vk] != hs.get(role):
                errs.append(f"{name}: 效果 {eid} view.{vk}={view[vk]!r} "
                            f"与 handlers.{role}={hs.get(role)!r} 不一致")
            if hs.get(role) and view.get(vk) != hs[role]:
                errs.append(f"{name}: 效果 {eid} handlers.{role} 无对应 view.{vk}")
    for r in chk.get("step_refs", []):
        if r.startswith("ext:"):
            continue
        fn, _, line = r.rpartition("@")
        if fn not in fns or not line.isdigit() or int(line) not in spans.get(fn, set()):
            errs.append(f"{name}: 步骤引用 {r!r} 无法解析")
    fkeys = fns | {f"fn/{f}" for f in fns} | set(ids)
    for a in chk.get("againsts", []):
        if a and a not in fkeys:
            errs.append(f"{name}: AssocCheck.against {a!r} 无法解析")
    unexp = chk.get("unexp", set())
    listed = set(raw.get("unexplained_ids") or [])
    if unexp != listed:
        errs.append(f"{name}: UNEXPLAINED 引用键不一致："
                    f"节点 {sorted(unexp)} vs 汇总 {sorted(listed)}")
    if bool(unexp) != (raw.get("status") == "partial"):
        errs.append(f"{name}: UNEXPLAINED({len(unexp)}) 与 status 不一致")


def main():
    errs = []
    try:
        schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
        if _canon(schema) != _canon(build()):
            errs.append("schema 落盘文件与模型重新生成不一致（防漂移）")
    except Exception as e:
        print("FAIL", f"schema 生成失败（缺显式记号等）: {e}")
        return 1
    raw_by_card = {}
    for p in sorted(SAMPLES.glob("*.json")):
        cid = int(p.stem[1:]) if p.stem[1:].isdigit() else -1
        raw_by_card[cid] = check_sample(p, schema, errs)
    check_files(SAMPLES, raw_by_card, errs)
    for e in errs:
        print("FAIL", e)
    print(f"check: {len(errs)} 处不一致" if errs else "check: 全部通过")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
