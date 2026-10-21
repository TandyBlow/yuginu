# -*- coding: utf-8 -*-
"""expr — luaparser AST 表达式 → V2 expr 节点（③黄金对齐的核心映射）。

映射要点（AST 实测，luaparser 4.2.0）：
- 括号以 `wrapped: True` 保留 → Paren 节点（多值规则②可机械转换）；
- 运算符就是节点类（AddOp/Concat/EqToOp/…），无 BinaryOp 包装（①已知坑）；
- Index.notation: DOT → Field(name)；否则 DynIndex（a.b 与 a["b"] 语义等价，
  统一 Field）；
- Table.fields 即源序：无 key 的 Field=数组部（TableEntry.key 省略），
  name=v 的键转 Lit 字符串；
- Method 定义的隐式 self 由 steps 层补进 params。
"""
import re

from script_model.format.expr import (BinOp, Call, ConstRef, DynIndex, Field,
                                      FuncLit, Invoke, Lit, Name, Paren,
                                      TableEntry, TableLit, UnOp, Vararg)
from script_model.lua.parse import dotted_name

from .runtime import mark

_OP = {"AddOp": "+", "SubOp": "-", "MultOp": "*", "FloatDivOp": "/",
       "FloorDivOp": "//", "ModOp": "%", "ExpoOp": "^", "Concat": "..",
       "LessThanOp": "<", "GreaterThanOp": ">", "LessOrEqThanOp": "<=",
       "GreaterOrEqThanOp": ">=", "EqToOp": "==", "NotEqToOp": "~=",
       "AndLoOp": "and", "OrLoOp": "or", "BAndOp": "&", "BOrOp": "|",
       "BXorOp": "~", "BShiftLOp": "<<", "BShiftROp": ">>"}
_UNOP = {"ULengthOp": "#", "UMinusOp": "-", "ULNotOp": "not", "UBNotOp": "~"}
_LIT = {"TrueExpr": True, "FalseExpr": False, "Nil": None}
_CONST = re.compile(r"[A-Z][A-Z0-9_]*\Z")
# luaparser 运算符类名大小写不一致（ULengthOp/ULengthOP、UMinusOp）——casefold 索引
_OP_CF = {k.casefold(): v for k, v in _OP.items()}
_UNOP_CF = {k.casefold(): v for k, v in _UNOP.items()}


def _cls(n):
    return type(n).__name__


def cv_expr(n):
    """AST 表达式 → V2 expr 实例（经 to_dict 得规范 JSON）。"""
    if getattr(n, "wrapped", False) and _cls(n) != "Name":
        n.wrapped = False  # 就地剥括号（luaparser 节点可写）
        return Paren(expr=cv_expr(n))
    k = _cls(n)
    if k == "Number":
        v = n.n
        return Lit(value=int(v) if float(v).is_integer() else v)
    if k == "String":
        return Lit(value=n.raw)
    if k in _LIT:
        return Lit(value=_LIT[k])
    if k == "Name":
        ident = str(n.id)
        if _CONST.fullmatch(ident) and not getattr(n, "_sm_local", False):
            return ConstRef(name=ident)  # 全大写蛇形=引擎/库常量（spec §3）
        return Name(id=ident)
    if k == "Dots":
        return Vararg()
    if k == "Index":
        if "DOT" in str(getattr(n, "notation", "")):
            return Field(obj=cv_expr(n.value), name=_field_name(n.idx))
        return DynIndex(obj=cv_expr(n.value), key=cv_expr(n.idx))
    if k == "Call":
        fn = n.func
        callee = (Field(obj=cv_expr(fn.value), name=_field_name(fn.idx))
                  if _cls(fn) == "Index" and "DOT" in str(
                      getattr(fn, "notation", "")) else cv_expr(fn))
        call = Call(callee=callee, args=[cv_expr(a) for a in n.args])
        mark(call)   # 消费位缺省：读取类/间接 callee 标 rt_det
        return call
    if k == "Invoke":
        inv = Invoke(obj=cv_expr(n.source), method=str(n.func.id),
                     args=[cv_expr(a) for a in n.args])
        mark(inv)
        return inv
    if k == "AnonymousFunction":
        params, varargs = _params(n.args)
        return FuncLit(params=params, varargs=varargs, body=_body(n.body))
    if k.casefold() in _OP_CF:
        return BinOp(op=_OP_CF[k.casefold()], lhs=cv_expr(n.left),
                     rhs=cv_expr(n.right))
    if k.casefold() in _UNOP_CF:
        return UnOp(op=_UNOP_CF[k.casefold()], operand=cv_expr(n.operand))
    if k == "Table":
        entries = []
        for f in n.fields:
            key = getattr(f, "key", None)
            if key is None:
                entries.append(TableEntry(value=cv_expr(f.value)))
            elif _cls(key) == "Name":
                entries.append(TableEntry(key=Lit(value=str(key.id)),
                                          value=cv_expr(f.value)))
            else:
                entries.append(TableEntry(key=cv_expr(key),
                                          value=cv_expr(f.value)))
        return TableLit(entries=entries)
    raise ValueError(f"未支持的表达式节点 {k}（line {getattr(n, 'line', '?')}）"
                     f" repr={repr(n)[:120]}")


def cv_lvalue(n):
    """赋值目标：恒为 Name/Field/DynIndex（schema 限定），全大写蛇形也不转
    ConstRef——绑定不是常量读取；Field.obj/DynIndex.key 仍是读取走 cv_expr。"""
    k = _cls(n)
    if k == "Index":
        if "DOT" in str(getattr(n, "notation", "")):
            return Field(obj=cv_expr(n.value), name=_field_name(n.idx))
        return DynIndex(obj=cv_expr(n.value), key=cv_expr(n.idx))
    return Name(id=str(n.id))


def _field_name(idx):
    """点访问字段名：idx 是 Name（a.b）或 String（a["b"]）。"""
    return str(idx.raw) if _cls(idx) == "String" else str(idx.id)


def _params(args):
    """参数表 → ([str], varargs)；Varargs 出现即 varargs=True。"""
    params = [str(a.id) for a in args if _cls(a) == "Name"]
    return params, any(_cls(a) == "Varargs" for a in args)


def _body(n):
    from .steps import cv_block
    return cv_block(n)


def _tail_name(fn):
    """调用名末段：Name.id 或 Index.idx（Name/String）。"""
    idx = getattr(fn, "idx", None)
    return str(getattr(fn, "id", "") or getattr(fn, "raw", "") or
               getattr(idx, "id", "") or getattr(idx, "raw", ""))


_LOOP_KINDS = ("Do", "While", "Fornum", "Forin", "Repeat")


def _blocks(s):
    """s 的子块列表（源序）：If 为 test 块→elseif 链各块→else 块（ElseIf/
    Block 均取 .body）；循环/Do 取 body。luaparser 4.2：数值 for=Fornum、
    do-while=Repeat、generic=Forin。"""
    k = _cls(s)
    if k in _LOOP_KINDS:
        return [s.body]
    if k != "If":
        return []
    out, o = [s.body], s.orelse
    while o is not None:
        out.append(o if _cls(o) == "Block" else o.body)
        o = None if _cls(o) == "Block" else o.orelse
    return out


def _walk(body):
    """块内语句展平（源序），供 shared_slots 扫描等无作用域用途。"""
    for s in body.body:
        yield s
        for b in _blocks(s):
            yield from _walk(b)


def _loop_vars(s):
    """循环语句的循环变量名 → 遮蔽标记表（块内作用域）；非循环返回 {}。"""
    if _cls(s) == "Fornum":
        t = getattr(s, "target", None)
        return {str(t.id): None} if t is not None else {}
    if _cls(s) == "Forin":
        return {str(t.id): None for t in getattr(s, "targets", []) or []}
    return {}


def _call_parts(n):
    """统一取 (接收者点路径或None, 方法末段名)：a:b(...) 与 a.b(...) 两形态。"""
    if _cls(n) == "Invoke":
        return dotted_name(n.source), str(getattr(n.func, "id", ""))
    if _cls(n) == "Call":
        fn = n.func
        if _cls(fn) == "Index":
            return dotted_name(fn.value), _tail_name(fn)
        return None, _tail_name(fn)
    return None, None
