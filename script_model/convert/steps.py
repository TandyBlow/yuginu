# -*- coding: utf-8 -*-
"""steps — luaparser 语句 → V2 step 节点（控制流 1:1；分支链与①作用域机同口径）。

- If.orelse 挂 ElseIf（类名非 If）——递归展开为 branches 链，Block 即 else；
- Goto.label / Label.id 都是 Name 节点；
- Method/Function/LocalFunction 定义由 script 层装配进 functions 表；
  块内的 LocalFunction 转.LocalFuncDef，匿名函数走 expr 层 FuncLit；
- Method 的隐式 self 补进 params 首位（语义保真）。
"""
from script_model.format.steps import (Assign, Block, Branch, BreakStep,
                                       CallStep, DoStep, ForInStep,
                                       ForNumStep, GotoStep, IfStep,
                                       LabelStep, LocalAssign, LocalFuncDef,
                                       RepeatStep, ReturnStep, WhileStep)

from luaparser.astnodes import Node

from .expr import _cls, _field_name, _params, cv_expr, cv_lvalue
from .runtime import mark

_STMT = {}


def stmt(k):
    def deco(fn):
        _STMT[k] = fn
        return fn
    return deco


def cv_block(n):
    """AST Block → V2 Block（body 逐语句；分号分隔节点不产生步骤）。"""
    body = []
    for s in n.body:
        x = cv_stmt(s)
        if x is not None:
            body.append(x)
    return Block(body=body)


def cv_stmt(s):
    return _STMT[_cls(s)](s)


def _lvalues(targets):
    out = []
    for t in targets:
        e = cv_expr(t)
        if type(e).__name__ == "DynIndex" and not hasattr(t, "notation") \
                or type(e).__name__ == "DynIndex":
            out.append(e)
        else:
            out.append(e)
    return out


@stmt("Assign")
def _(n):
    return Assign(targets=[cv_lvalue(t) for t in n.targets],
                  values=[cv_expr(v) for v in n.values], span=_line(n))


@stmt("LocalAssign")
def _(n):
    return LocalAssign(targets=[cv_lvalue(t) for t in n.targets],
                       values=[cv_expr(v) for v in n.values], span=_line(n))


@stmt("Call")
def _(n):
    return _call_step(n)


@stmt("Invoke")
def _(n):
    return _call_step(n)


def _call_step(n):
    """语句位调用：结果被丢弃，写操作类不标 rt_det（消费位由 cv_expr 缺省
    标记，此处按丢弃位重算）。"""
    e = cv_expr(n)
    mark(e, consumed=False)
    return CallStep(expr=e, span=_line(n))


@stmt("If")
def _(n):
    branches = [Branch(cond=cv_expr(n.test), body=cv_block(n.body))]
    orelse = n.orelse
    while orelse is not None:
        if _cls(orelse) == "Block":
            return IfStep(branches=branches, orelse=cv_block(orelse),
                          span=_line(n))
        branches.append(Branch(cond=cv_expr(orelse.test),
                               body=cv_block(orelse.body)))
        orelse = orelse.orelse
    return IfStep(branches=branches, span=_line(n))


@stmt("While")
def _(n):
    return WhileStep(cond=cv_expr(n.test), body=cv_block(n.body), span=_line(n))


@stmt("Repeat")
def _(n):
    return RepeatStep(body=cv_block(n.body), cond=cv_expr(n.test),
                      span=_line(n))


@stmt("Fornum")
def _(n):
    return ForNumStep(var=str(n.target.id), start=cv_expr(n.start),
                      stop=cv_expr(n.stop),
                      step=cv_expr(n.step) if isinstance(n.step, Node) else None,
                      body=cv_block(n.body), span=_line(n))


@stmt("Forin")
def _(n):
    return ForInStep(targets=[str(t.id) for t in n.targets],
                     iter_exprs=[cv_expr(e) for e in n.iter],
                     body=cv_block(n.body), span=_line(n))


@stmt("Do")
def _(n):
    return DoStep(body=cv_block(n.body), span=_line(n))


@stmt("Break")
def _(n):
    return BreakStep(span=_line(n))


@stmt("Return")
def _(n):
    return ReturnStep(values=[cv_expr(v) for v in n.values], span=_line(n))


@stmt("Goto")
def _(n):
    return GotoStep(label=str(n.label.id), span=_line(n))


@stmt("Label")
def _(n):
    return LabelStep(label=str(n.id.id), span=_line(n))


@stmt("LocalFunction")
def _(n):
    params, varargs = _params(n.args)
    return LocalFuncDef(name=str(n.name.id),
                        func=_funclit(params, varargs, n.body), span=_line(n))


@stmt("Function")
def _(n):
    """顶层命名函数由 script 层处理（functions 表）；块内 function 走这里。"""
    name = _dotted(n.name)
    params, varargs = _params(n.args)
    return LocalFuncDef(name=name,
                        func=_funclit(params, varargs, n.body), span=_line(n))


@stmt("SemiColon")
def _(n):
    return None


@stmt("Method")
def _(n):
    name = _dotted(n.source) + ":" + str(n.name.id)
    params, varargs = _params(n.args)
    return LocalFuncDef(name=name,
                        func=_funclit(["self"] + params, varargs, n.body),
                        span=_line(n))


def _funclit(params, varargs, body):
    from script_model.format.expr import FuncLit
    return FuncLit(params=params, varargs=varargs, body=cv_block(body))


def _dotted(n):
    """a.b.c / a.b:c 的点路径名。"""
    k = _cls(n)
    if k == "Name":
        return str(n.id)
    if k == "Index":
        return f"{_dotted(n.value)}.{_field_name(n.idx)}"
    if k == "Method":
        return f"{_dotted(n.source)}:{str(n.name.id)}"
    return "<complex>"


def _line(n):
    return getattr(n, "line", None)
