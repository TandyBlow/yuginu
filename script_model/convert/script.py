# -*- coding: utf-8 -*-
"""script — 文件级组装：.lua 源 → CardScript（③转换器主入口）。

组装口径：
- 顶层 Function 定义 → functions 表（点路径名）；顶层非定义语句 → top_body
  （local s,id=GetID() 绑定）；GetID 绑定 ⇒ engine_env 注入 self_table/self_code；
- 名末段为 initial_effect 的函数：体走 effect.assemble 装配 effects；
- 其余顶层函数体内创建的效果同样建模（node_id 加 @<函数末段名> 后缀）；
- shared_slots：全文件对 aux.* 槽位的 Assign 写（writers=函数@行，scope=aux）；
- engine_env.namespaces 取本脚本实际引用的引擎/基础命名空间（Duel/Effect/
  Group/Card/table/math/string）∩ 树中前缀。
"""
import hashlib

from script_model.format.script import (CardScript, EngineEnv, FunctionDef,
                                        SourceRef)
from script_model.lua.parse import dotted_name

from .effect import assemble
from .expr import _cls, _walk
from .runtime import apply_getid_derivation
from .steps import cv_block

_NAMESPACES = ("Duel", "Effect", "Group", "Card", "table", "math", "string",
               "bit")


def convert_source(text, path, sha256, zip_sha256, card_id=None, kind="card",
                   libs=None):
    """.lua 源文本 → CardScript 实例（③黄金对齐与全量转换的入口）。"""
    from luaparser import ast as last
    tree = last.parse(text)
    detail = {"unexplained_ids": []}
    functions, top_stmts, effects = {}, [], []
    initial, initial_name, ast_bodies = None, None, {}
    for s in tree.body.body:
        if _cls(s) == "Function":
            name = dotted_name(s.name)
            functions[name] = _fdef(s)
            ast_bodies[name] = s.body
            if name.split(".")[-1] == "initial_effect":
                initial, initial_name = s, name
        elif _cls(s) == "LocalFunction":
            functions[str(s.name.id)] = _fdef(s)
        else:
            top_stmts.append(s)
    if initial is not None:
        effects = assemble(initial.body, detail["unexplained_ids"],
                           ast_bodies)
        effects += _side_effects(ast_bodies, initial_name, detail)
    shared = _shared_slots(top_stmts, tree)
    cs = CardScript(
        format_version="2.0", card_id=card_id, kind=kind, span=None,
        source=SourceRef(path=path, sha256=sha256, zip_sha256=zip_sha256),
        engine_env=_engine_env(tree, libs), top_body=cv_block(_fake(top_stmts)),
        functions=functions, effects=effects, shared_slots=shared,
        status="partial" if detail["unexplained_ids"] else "complete",
        unexplained_ids=detail["unexplained_ids"])
    cs = apply_getid_derivation(cs, top_stmts)
    return apply_local_const_refs(cs, top_stmts)


def apply_local_const_refs(cs, top_stmts):
    """文件级 ALL-CAPS local：读侧 ConstRef -> Name（本地绑定不是引擎常量，
    c10000040 口径）；仅限顶层 LocalAssign 绑定的名字，函数内 local 的
    全作用域解析属①作用域机/消费层，此处不展开。"""
    from script_model.format.base import from_dict, to_dict
    from .expr import _CONST
    names = {str(t.id) for st in top_stmts
             if type(st).__name__ == "LocalAssign"
             for t in st.targets
             if getattr(t, "id", None) and _CONST.fullmatch(str(t.id))}
    if not names:
        return cs
    d = to_dict(cs)

    def walk(x):
        if isinstance(x, dict):
            if x.get("node") == "ConstRef" and x.get("name") in names:
                name = x.pop("name")
                x["node"] = "Name"
                x["id"] = name
            else:
                for v in x.values():
                    walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)

    walk(d)
    return from_dict(d)


def _side_effects(ast_bodies, initial_name, detail):
    """非 initial 顶层函数体内创建的效果也全量建模（样例 c41546 口径）：
    node_id 加 @<函数末段名> 后缀消歧，initial 在前、其余按声明序。"""
    out = []
    for name, body in ast_bodies.items():
        if name == initial_name:
            continue
        ids = []
        recs = assemble(body, ids, ast_bodies)
        if not recs:
            continue
        tag = f"@{name.split('.')[-1]}"
        for rec in recs:
            rec.node_id += tag
        detail["unexplained_ids"].extend(i + tag for i in ids)
        out += recs
    return out


def _fake(stmts):
    from luaparser.astnodes import Block
    b = Block(body=stmts)
    return b


def _fdef(s):
    from script_model.convert.expr import _params
    from script_model.convert.steps import _funclit
    params, varargs = _params(s.args)
    return FunctionDef(span=s.line, params=params, body=cv_block(s.body),
                       varargs=varargs, role="handler"
                       if "initial_effect" not in _fname(s) else "initial")


def _fname(s):
    from script_model.lua.parse import dotted_name
    return dotted_name(s.name) or str(getattr(s.name, "id", ""))


def _shared_slots(top_stmts, tree):
    """aux.* 槽位写入台账（scope=aux；readers 跨脚本静态不可知，留 L2）。"""
    slots = {}
    for scope_name, body, fn_label in _scopes(tree):
        for st in body:
            k = _cls(st)
            if k not in ("Assign", "LocalAssign"):
                continue
            for t in st.targets:
                dn = dotted_name(t)
                if dn and dn.startswith("aux."):
                    slots.setdefault(dn, []).append(f"{fn_label}@{st.line}")
    return [{"node": "SharedSlot", "name": n, "scope": "aux",
             "declared": "aux 命名空间共享槽位（跨函数/跨脚本写入）",
             "writers": ws, "readers": []}
            for n, ws in sorted(slots.items())]


def _scopes(tree):
    yield "top", tree.body.body, "top"
    for s in tree.body.body:
        if _cls(s) == "Function":
            yield _fname(s), _walk(s.body), _fname(s)


def _engine_env(tree, libs=None):
    used = set()
    injected = []
    from script_model.lua.parse import iter_nodes
    for n in iter_nodes(tree):
        k = _cls(n)
        if k == "Index":
            base = getattr(n, "value", None)
            base = str(getattr(base, "id", "")) if _cls(base) == "Name" else None
            if base in _NAMESPACES:
                used.add(base)
        elif k == "Call":
            fn = getattr(n, "func", None)
            if fn is not None and str(getattr(fn, "id", "")) == "GetID":
                injected = ["self_table", "self_code"]
        elif k == "Name" and str(getattr(n, "id", "")) in (
                "self_code", "self_table") and not injected:
            injected = [str(n.id)]
    return EngineEnv(namespaces=sorted(used & set(_NAMESPACES)),
                     injected_globals=injected,
                     constants_policy="常量以符号名保留（ConstRef）；取值由"
                                      "引擎注入，依赖确认后解析",
                     libs=libs or [])


def sha256_of(data):
    return hashlib.sha256(data).hexdigest()
