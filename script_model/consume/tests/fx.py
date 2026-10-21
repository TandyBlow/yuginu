# -*- coding: utf-8 -*-
"""consume.tests.fx — 验收夹具构造器：以 V2 节点 dict 直接表达动作序列。

样例是 V2 fixtures（消费者实际读取执行），不是 Lua 对照——验收文档 §0：
只对照 Lua 或直接返回预填期望值不能计为通过。
"""
import copy

_SHA = "aa" * 32


def name(id_):
    return {"node": "Name", "id": id_}


def lit(v):
    return {"node": "Lit", "value": v}


def call(callee, *args):
    return {"node": "Call", "callee": callee, "args": list(args)}


def invoke(obj, method, *args):
    return {"node": "Invoke", "obj": obj, "method": method,
            "args": list(args)}


def field(obj, nm):
    return {"node": "Field", "obj": obj, "name": nm}


def const(nm):
    return {"node": "ConstRef", "name": nm}


def local_(targets, values):
    return {"node": "LocalAssign",
            "targets": [name(t) for t in targets], "values": values}


def assign(targets, values):
    return {"node": "Assign",
            "targets": [name(t) for t in targets], "values": values}


def callstep(expr):
    return {"node": "CallStep", "expr": expr}


def doblock(*steps):
    return {"node": "DoStep", "body": block(*steps)}


def ifstep(cond, *then_steps):
    return {"node": "IfStep",
            "branches": [{"node": "Branch", "cond": cond,
                          "body": block(*then_steps)}]}


def block(*steps):
    return {"node": "Block", "body": list(steps)}


def fndef(params, *steps):
    return {"node": "FunctionDef", "params": params, "body": block(*steps),
            "role": "handler"}


def record(node_id, origin="create", creation=None, **kw):
    d = {"node": "EffectRecord", "node_id": node_id, "origin": origin}
    if creation is not None:
        d["creation"] = creation
    if origin == "clone":
        d.setdefault("clone_of", kw.pop("clone_of", None))
    d.update(kw)
    return d


def create():
    return call(field(name("Effect"), "CreateEffect"), name("c"))


def clone_of(var):
    return invoke(name(var), "Clone")


def script(card_id, functions, effects, top_body=None):
    return {"node": "CardScript", "format_version": "2.0", "card_id": card_id,
            "kind": "card",
            "source": {"node": "SourceRef",
                       "path": f"script/c{card_id}.lua", "sha256": _SHA,
                       "zip_sha256": _SHA},
            "engine_env": {"node": "EngineEnv", "namespaces": ["Effect"],
                           "libs": []},
            "top_body": top_body or block(),
            "functions": functions, "effects": effects,
            "status": "complete", "unexplained_ids": []}


def init_fn(*steps):
    """s.initial_effect(c) 函数体。"""
    return fndef(["c"], *steps)


def entry(script_d, key="s.initial_effect"):
    return script_d["functions"][key]


def run(script_d, registry=None):
    from script_model.consume import Interp
    from script_model.consume.helpers import LibRegistry
    if registry is None:
        registry = LibRegistry(loader=lambda p: None)
    return Interp(script_d, registry).run()


def snapshot(d):
    return copy.deepcopy(d)


def unchanged(d, snap):
    return copy.deepcopy(d) == snap


def instance_by_var(interp, var):
    return next(i for i in interp.instances if i.site.var == var)


def by_id(interp, eff_id):
    return next(i for i in interp.instances if i.id == eff_id)
