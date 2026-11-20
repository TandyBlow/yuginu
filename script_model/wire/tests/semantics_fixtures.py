"""S1 语义夹具：自表绑定/限定函数/effects handlers 的最小卡与库。"""
from .test_receiver_provenance import assign, call, field, invoke, name, step


def fndef(*body, params=()):
    return {"params": list(params), "varargs": False,
            "body": {"node": "Block", "body": list(body)}}


def self_top(*extra):
    """标准卡头：local s,id,o=GetID()（+可选追加语句）。"""
    head = {"node": "LocalAssign", "span": 1,
            "targets": [name("s"), name("id"), name("o")],
            "values": [{"node": "Call",
                        "callee": {"node": "Name", "id": "GetID"},
                        "args": []}]}
    return {"node": "Block", "body": [head] + list(extra)}


def card(functions, effects=(), top_body=None, kind="card",
         path="script/c1.lua", cid=1):
    return {"node": "CardScript", "format_version": "2.0", "card_id": cid,
            "kind": kind, "source": {"path": path, "sha256": "a" * 64},
            "effects": list(effects), "functions": functions,
            "shared_slots": {},
            "top_body": top_body if top_body is not None else self_top(),
            "status": "complete", "unexplained_ids": []}


def effect(handlers=None, span=None, creation=None):
    out = {"node": "EffectRecord", "handlers": handlers or {}}
    if span is not None:
        out["span"] = span
    if creation is not None:
        out["creation"] = creation
    return out


def inv(obj_expr, method, *args):
    return {"node": "Invoke", "obj": obj_expr, "method": method,
            "args": list(args)}


def destroy_step():
    return step(call("Duel", "Destroy", name("tc"),
                     {"node": "ConstRef", "name": "REASON_EFFECT"}))


def rows_by_function(script):
    """conclude 全记录 → {function: [row,...]}（共享 site 双记录并存）。"""
    from script_model.wire.attribution import build_context, conclude
    from script_model.wire.semantics import _records
    ctx = build_context(script)
    out = {}
    for record in _records(script):
        if record["function"]:
            out.setdefault(record["function"], []).append(
                conclude(ctx, record))
    return out
