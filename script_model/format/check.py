# -*- coding: utf-8 -*-
"""check — ②固定样例与格式一致性验证（六道检查）。

① round-trip：JSON → dataclass → JSON 逐字节还原；
② 类型树：按各类 SCHEMA/ENUMS 声明递归校验；
③ JSON Schema：样例通过落盘 schema 校验（jsonschema）；
④ schema 防漂移：落盘文件与模型重新生成结果一致；
⑤ goto/Label：同函数作用域内每个 Goto 有同名 Label 落点（FuncLit 独立作用域）；
⑥ 引用完整：handlers/PhasesView 指向存在的函数；node_id 唯一；
   UNEXPLAINED 节点 ⇔ status=partial 且卡级汇总一致。

用法：python -m script_model.format.check
"""
import json
import sys
from pathlib import Path

import jsonschema

from .base import NODES, check_types, from_dict, to_dict
from .gen_schema import build
from .script import CardScript

SAMPLES = Path(__file__).resolve().parent.parent / "docs" / "format" / "samples"
SCHEMA = Path(__file__).resolve().parent / "schema" / "atom_effect_v2.schema.json"


def _canon(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True)


def _walk(d, scope, errs, check):
    """dict 树遍历：scope=当前函数标签作用域（None=函数顶层体）。"""
    if isinstance(d, list):
        for x in d:
            _walk(x, scope, errs, check)
        return
    if not isinstance(d, dict):
        return
    kind = d.get("node")
    if kind == "GotoStep":
        check.setdefault("gotos", []).append((d.get("label"), scope))
    elif kind == "LabelStep":
        check.setdefault("labels", {}).setdefault(scope, set()).add(d.get("label"))
    elif kind == "FuncLit":
        _walk(d.get("body"), f"lit@{id(d)}", errs, check)
        return
    if kind == "EffectRecord":
        check.setdefault("eff_ids", []).append(d.get("node_id"))
        refs = list((d.get("handlers") or {}).values())
        view = d.get("view") or {}
        refs += [view[k] for k in ("activation_check", "cost", "targets",
                                   "resolution") if view.get(k)]
        check.setdefault("fn_refs", []).append((d.get("node_id"), refs))
    if isinstance(d.get("unexplained"), dict):
        check.setdefault("unexp", []).append((d.get("node"), id(d)))
    for v in d.values():
        if isinstance(v, (dict, list)):
            _walk(v, scope, errs, check)


def check_sample(path, schema, errs):
    raw = json.loads(path.read_text(encoding="utf-8"))
    rt = to_dict(from_dict(raw))
    if _canon(rt) != _canon(raw):
        errs.append(f"{path.name}: round-trip 不一致")
    errs.extend(f"{path.name}: {e}" for e in check_types(from_dict(raw)))
    validator = jsonschema.Draft202012Validator(schema)
    for e in validator.iter_errors(raw):
        errs.append(f"{path.name}: schema: {e.message[:160]}")
    cs = from_dict(raw)
    if not isinstance(cs, CardScript):
        errs.append(f"{path.name}: 顶层不是 CardScript")
    chk: dict = {}
    _walk(raw, "top", errs, chk)
    for fn, fd in (raw.get("functions") or {}).items():
        _walk(fd, fn, errs, chk)
    for lbl, scope in chk.get("gotos", []):
        if lbl not in chk.get("labels", {}).get(scope, set()):
            errs.append(f"{path.name}: goto {lbl!r} 无同作用域 Label 落点")
    ids = chk.get("eff_ids", [])
    if len(ids) != len(set(ids)):
        errs.append(f"{path.name}: effect node_id 重复")
    fns = set((raw.get("functions") or {}).keys())
    for eid, refs in chk.get("fn_refs", []):
        for r in refs:
            key = r[3:] if isinstance(r, str) and r.startswith("fn/") else r
            if key not in fns:
                errs.append(f"{path.name}: 效果 {eid} 引用不存在的函数 {r!r}")
    n_unexp = len(chk.get("unexp", []))
    if (n_unexp > 0) != (raw.get("status") == "partial"):
        errs.append(f"{path.name}: UNEXPLAINED({n_unexp}) 与 status 不一致")
    listed = set(raw.get("unexplained_ids") or [])
    if n_unexp != len(listed):
        errs.append(f"{path.name}: 卡级 unexplained 汇总 {len(listed)}≠节点 {n_unexp}")


def main():
    errs = []
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    if _canon(schema) != _canon(build()):
        errs.append("schema 落盘文件与模型重新生成不一致（防漂移）")
    for p in sorted(SAMPLES.glob("*.json")):
        check_sample(p, schema, errs)
    for e in errs:
        print("FAIL", e)
    print(f"check: {len(errs)} 处不一致" if errs else "check: 全部通过")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
