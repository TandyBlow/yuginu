# -*- coding: utf-8 -*-
"""consume.evalexpr — 表达式求值：名字解析、多值规则、待求值边界。

- rt_det 节点求值即 PendingValue（新实例，逐次独立），仅当适配器可确定
  （GetID 等引擎环境注入）时给确定值；
- 多值三规则（spec §3）：Call/Invoke 实参末位与 ReturnStep 末位展开，
  Paren 截断；其余位置单值；
- BinOp 可使用同包 constant.lua 的 V2 数值；未知操作数仍为 PendingValue，
  and/or 遵循 Lua 真值，不给待求值条件伪造路径。
"""
from .values import (Builtin, CardRef, FunctionValue, GroupRef, PendingValue,
                     ScriptTable, Site, SymbolicConst, AuxTable, EffectInstance)
from .operations import binary, number, truth
from .tables import TableValue


class Env:
    """词法作用域链：declare 写当前层（遮蔽），set 沿链写已有绑定，
    未绑定的赋值落 globals（Lua 全局语义）。"""

    def __init__(self, parent=None, globals_=None):
        self.vars, self.parent = {}, parent
        self.globals = globals_ if globals_ is not None else (
            parent.globals if parent else {})

    def declare(self, name, value):
        self.vars[name] = value

    def set(self, name, value):
        e = self
        while e is not None:
            if name in e.vars:
                e.vars[name] = value
                return
            e = e.parent
        self.globals[name] = value

    def get(self, name):
        e = self
        while e is not None:
            if name in e.vars:
                return e.vars[name]
            e = e.parent
        return self.globals.get(name)

    def has(self, name):
        e = self
        while e is not None:
            if name in e.vars:
                return True
            e = e.parent
        return name in self.globals


def eval_expr(x, env, rt, site, derived=False):
    """单值求值。rt 是解释器（提供调用/方法分派与事件出口）。"""
    derived = derived or site.path != rt.path
    tag = x["node"]
    if tag == "Lit":
        return x["value"]
    if tag == "ConstRef":
        return SymbolicConst(x["name"], rt.registry.constant(x["name"]))
    if tag == "Name":
        return _eval_name(x["id"], env, rt, site)
    if tag == "Field":
        return _eval_field(eval_expr(x["obj"], env, rt, site), x["name"],
                           rt, site, derived)
    if tag == "DynIndex":
        obj = eval_expr(x["obj"], env, rt, site)
        key = eval_expr(x["key"], env, rt, site)
        if isinstance(obj, TableValue) and not isinstance(key, PendingValue):
            return obj.get(number(key))
        return PendingValue(x, site, "dynindex_read")
    if tag == "Paren":
        return eval_expr(x["expr"], env, rt, site, derived)
    if tag in ("Call", "Invoke"):
        return rt.eval_call(x, env, site, multi=False)
    if tag == "BinOp":
        return _eval_binop(x, env, rt, site)
    if tag == "UnOp":
        v = eval_expr(x["operand"], env, rt, site)
        if x["op"] == "not" and truth(v) is not None:
            return not truth(v)
        if x["op"] == "-" and type(number(v)) in (int, float):
            return -number(v)
        if x["op"] == "#" and isinstance(v, TableValue):
            return len(v.array)
        return PendingValue(x, site, "unop", derived)
    if tag == "FuncLit":
        fv = FunctionValue("<funclit>", x["params"], x["body"],
                           capture=env, path=site.path, fn_key=site.fn)
        fv.site = site
        return fv
    if tag == "TableLit":
        arr, hsh = [], {}
        for i, e in enumerate(x["entries"]):
            if e.get("key") is None:
                arr.extend(eval_multi(e["value"], env, rt, site)
                           if i == len(x["entries"]) - 1 else
                           [eval_expr(e["value"], env, rt, site)])
            else:
                hsh[number(eval_expr(e["key"], env, rt, site))] = eval_expr(
                    e["value"], env, rt, site)
        return TableValue(arr, hsh)
    if tag == "Vararg":
        vals = list(env.get("...") or [])
        return vals[0] if vals else None
    return PendingValue(x, site, f"expr:{tag}", derived)


def eval_multi(x, env, rt, site, derived=False):
    """末位多值展开：Call/Invoke 展开返回值列，其余单值。"""
    if x["node"] in ("Call", "Invoke"):
        return rt.eval_call(x, env, site, multi=True)
    if x["node"] == "Vararg":
        return list(env.get("...") or [])
    return [eval_expr(x, env, rt, site, derived)]


def expand_values(exprs, env, rt, site, derived=False):
    """实参/返回值列表求值：末位展开，其余单值截断（spec §3 规则①）。"""
    out = []
    for i, e in enumerate(exprs):
        if i == len(exprs) - 1:
            out += eval_multi(e, env, rt, site, derived)
        else:
            out.append(eval_expr(e, env, rt, site, derived))
    return out


def _eval_name(id_, env, rt, site):
    if "." in id_:
        head, rest = id_.split(".", 1)
        if env.has(head):
            obj = env.get(head)
            for part in rest.split("."):
                obj = _eval_field(obj, part, rt, site)
            return obj
        obj = _eval_name(head, env, rt, site)
        for part in rest.split("."):
            obj = _eval_field(obj, part, rt, site)
        return obj
    if env.has(id_):
        return env.get(id_)  # 显式 nil 绑定也是绑定，不是引擎符号
    if id_ in {"Card", "Duel", "Effect", "Group", "Debug", "GetID", "type",
               "math", "table", "ipairs", "pairs", "string", "getmetatable",
               "setmetatable", "select", "unpack", "bit32", "aux", "Auxiliary"}:
        return Builtin(id_)
    return PendingValue({"node": "Name", "id": id_}, site, "unbound_name")


def _eval_field(obj, name, rt, site, derived=False):
    if isinstance(obj, ScriptTable):
        fn = obj.fn(name)
        if fn is not None:
            return rt.function_value(fn, obj.path, f"{obj.name}.{name}")
        return obj.fields.get(name)
    if isinstance(obj, AuxTable):
        return obj.fn(name)
    if isinstance(obj, TableValue):
        return obj.get(name)
    if isinstance(obj, Builtin):
        return Builtin(f"{obj.name}.{name}")
    if isinstance(obj, PendingValue):
        return PendingValue({"node": "Field", "obj": obj.expr, "name": name},
                            site, "field_of_pending", True)
    return PendingValue({"node": "Field", "name": name}, site,
                        "field_read", derived)


def _eval_binop(x, env, rt, site):
    op = x["op"]
    if op in ("and", "or"):
        lhs = eval_expr(x["lhs"], env, rt, site)
        if truth(lhs) is None:
            return PendingValue(x, site, f"binop:{op}")  # 不伪造路径
        if op == "and":
            return eval_expr(x["rhs"], env, rt, site) \
                if truth(lhs) else lhs
        return lhs if truth(lhs) \
            else eval_expr(x["rhs"], env, rt, site)
    lhs = eval_expr(x["lhs"], env, rt, site)
    rhs = eval_expr(x["rhs"], env, rt, site)
    value = binary(op, lhs, rhs, x, site)
    if isinstance(value, PendingValue):
        value.derived = site.path != rt.path
    return value
