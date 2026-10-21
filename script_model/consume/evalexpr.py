# -*- coding: utf-8 -*-
"""consume.evalexpr — 表达式求值：名字解析、多值规则、待求值边界。

- rt_det 节点求值即 PendingValue（新实例，逐次独立），仅当适配器可确定
  （GetID 等引擎环境注入）时给确定值；
- 多值三规则（spec §3）：Call/Invoke 实参末位与 ReturnStep 末位展开，
  Paren 截断；其余位置单值；
- BinOp 只对字面量确定求值；含符号常量/待求值一律 PendingValue，
  and/or 短路只在字面量分支生效，不给待求值条件伪造路径。
"""
from .values import (Builtin, CardRef, FunctionValue, GroupRef, PendingValue,
                     ScriptTable, Site, SymbolicConst, AuxTable, EffectInstance)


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


class TableValue:
    """表构造器求值产物：数组部+哈希部源序保留（消费层只读）。"""

    KIND = "table_lit"

    def __init__(self, array, hash_):
        self.array, self.hash_ = array, hash_


def eval_expr(x, env, rt, site, derived=False):
    """单值求值。rt 是解释器（提供调用/方法分派与事件出口）。"""
    tag = x["node"]
    if tag == "Lit":
        return x["value"]
    if tag == "ConstRef":
        return SymbolicConst(x["name"])
    if tag == "Name":
        return _eval_name(x["id"], env, rt, site)
    if tag == "Field":
        return _eval_field(eval_expr(x["obj"], env, rt, site), x["name"],
                           rt, site, derived)
    if tag == "Paren":
        return eval_expr(x["expr"], env, rt, site, derived)
    if tag in ("Call", "Invoke"):
        return rt.eval_call(x, env, site, multi=False)
    if tag == "BinOp":
        return _eval_binop(x, env, rt, site)
    if tag == "UnOp":
        v = eval_expr(x["operand"], env, rt, site)
        if x["op"] == "not" and (v is None or isinstance(v, bool)):
            return not v
        return PendingValue(x, site, "unop", derived)
    if tag == "FuncLit":
        return FunctionValue(f"<funclit>", x["params"], x["body"],
                             capture=env, path=site.path)
    if tag == "TableLit":
        arr, hsh = [], {}
        for e in x["entries"]:
            v = eval_expr(e["value"], env, rt, site)
            if e.get("key") is None:
                arr.append(v)
            else:
                hsh[_key_str(e["key"])] = v
        return TableValue(arr, hsh)
    if tag == "Vararg":
        vals = list(env.get("...") or [])
        return vals[0] if vals else None
    return PendingValue(x, site, f"expr:{tag}", derived)


def eval_multi(x, env, rt, site, derived=False):
    """末位多值展开：Call/Invoke 展开返回值列，其余单值。"""
    if x["node"] in ("Call", "Invoke"):
        return rt.eval_call(x, env, site, multi=True)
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
        return Builtin(id_)  # Card.GetLevel 等引擎符号，不在脚本作用域
    if env.has(id_):
        return env.get(id_)  # 显式 nil 绑定也是绑定，不是引擎符号
    return Builtin(id_)


def _eval_field(obj, name, rt, site, derived=False):
    if isinstance(obj, ScriptTable):
        fn = obj.fn(name)
        if fn is not None:
            return rt.function_value(fn, obj.path, f"{obj.name}.{name}")
        return obj.fields.get(name)
    if isinstance(obj, AuxTable):
        return obj.fn(name)
    if isinstance(obj, Builtin):
        return Builtin(f"{obj.name}.{name}")
    if isinstance(obj, PendingValue):
        return PendingValue({"node": "Field", "obj": obj.expr, "name": name},
                            site, "field_of_pending", True)
    return PendingValue({"node": "Field", "name": name}, site,
                        "field_read", derived)


def _key_str(k):
    return k["value"] if k["node"] == "Lit" else f"$({k['node']})"


def _is_nil(v):
    return v is None or v is False  # Lua 真值：仅 false/nil 为假（0 为真）


def _undecidable(v):
    return isinstance(v, (PendingValue, SymbolicConst))


def _eval_binop(x, env, rt, site):
    op = x["op"]
    if op in ("and", "or"):
        lhs = eval_expr(x["lhs"], env, rt, site)
        if _undecidable(lhs):
            return PendingValue(x, site, f"binop:{op}")  # 不伪造路径
        if op == "and":
            return eval_expr(x["rhs"], env, rt, site) \
                if not _is_nil(lhs) else lhs
        return lhs if not _is_nil(lhs) \
            else eval_expr(x["rhs"], env, rt, site)
    lhs = eval_expr(x["lhs"], env, rt, site)
    rhs = eval_expr(x["rhs"], env, rt, site)
    if isinstance(lhs, (int, float)) and isinstance(rhs, (int, float)) \
            and not isinstance(lhs, bool) and not isinstance(rhs, bool):
        return _numop(op, lhs, rhs, x, site)
    return PendingValue(x, site, f"binop:{op}")


_NUM_OPS = {"+": lambda a, b: a + b, "-": lambda a, b: a - b,
            "*": lambda a, b: a * b, "//": lambda a, b: a // b,
            "%": lambda a, b: a % b, "^": lambda a, b: a ** b,
            "..": lambda a, b: f"{a}{b}", "==": lambda a, b: a == b,
            "~=": lambda a, b: a != b, "<": lambda a, b: a < b,
            "<=": lambda a, b: a <= b, ">": lambda a, b: a > b,
            ">=": lambda a, b: a >= b}


def _numop(op, a, b, x, site):
    try:
        return _NUM_OPS[op](a, b)
    except (ZeroDivisionError, ValueError, KeyError):
        return PendingValue(x, site, f"binop:{op}")
