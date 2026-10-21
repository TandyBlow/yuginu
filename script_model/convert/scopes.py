# -*- coding: utf-8 -*-
"""scopes — 读侧作用域机（AST 层，转换前打标）：解析到 local/参数绑定的
Name 节点记 _sm_local，expr.cv_expr 据此对全大写蛇形不再转 ConstRef——
本地绑定不是引擎常量（c10000040 WIN_REASON 口径，文件级+函数级统一，
替代仅顶层 LocalAssign 的后处理）。

Lua 静态作用域规则（luaparser 4.2 节点口径）：
- LocalAssign 目标自下一语句起可见：`local X = X` 右值仍读外层绑定；
- 参数/循环变量在体/循环体内全程可见；LocalFunction 名递归可见；
  方法定义（`function T:foo`）体同样覆盖，显式参数+隐式 self 入作用域；
- 内层块遮蔽同名绑定；块内读到未生效的内层声明按外层绑定解析；
- Repeat 体 local 对 until 条件可见（Lua 5.x）；FuncLit 体捕获外层局部，
  文件级 local 对其后定义的函数体同样可见（闭包捕获）。
"""
from .expr import _blocks, _cls, _loop_vars, _params

_SCALARS = (str, int, float, bool, bytes, bytearray, type(None))


def mark_local_refs(tree):
    """全树打标：读侧 Name 命中任意可见 local/参数即置 _sm_local。"""
    _block(tree.body, [])


def _mark(n, stack):
    name = str(n.id)
    for sc in reversed(stack):
        if name in sc:
            n._sm_local = True
            return


def _mark_tree(n, stack):
    """表达式子树打标；FuncLit 体开新作用域（参数遮蔽）。"""
    if isinstance(n, _SCALARS):
        return
    if isinstance(n, (list, tuple)):
        for x in n:
            _mark_tree(x, stack)
        return
    if _cls(n) == "Name":
        _mark(n, stack)
        return
    if _cls(n) == "AnonymousFunction":
        params, _ = _params(n.args)
        _block(n.body, stack, pre={p: True for p in params})
        return
    for k, v in vars(n).items():
        if not k.startswith("_") and k not in ("comments", "wrapped"):
            _mark_tree(v, stack)


def _block(body, stack, pre=None):
    """块 = 新作用域层；pre（参数/循环变量）入块即生效。"""
    stack.append(dict(pre) if pre else {})
    for s in body.body:
        _stmt(s, stack, stack[-1])
    stack.pop()


def _stmt(s, stack, sc):
    """先标本语句表达式（声明对本语句右值不生效），再登记 local 名，
    最后按语句种类开子块作用域。"""
    k = _cls(s)
    skip = {"body", "orelse"} | ({"test"} if k == "Repeat" else set())
    for attr, v in vars(s).items():
        if attr not in skip and not attr.startswith("_") \
                and attr not in ("comments", "wrapped"):
            _mark_tree(v, stack)
    if k == "LocalAssign":
        for t in s.targets:
            if _cls(t) == "Name":
                sc[str(t.id)] = True
    elif k == "LocalFunction":
        sc[str(s.name.id)] = True
    if k in ("Function", "LocalFunction", "Method"):
        params, _ = _params(s.args)
        pre = {p: True for p in params}
        if k == "LocalFunction":
            pre[str(s.name.id)] = True   # 递归自见
        if k == "Method":
            pre["self"] = True   # 隐式 self（steps 层补参同口径）
        _block(s.body, stack, pre=pre)
    elif k == "Repeat":
        _repeat(s, stack)
    elif k != "If":
        pre = _loop_vars(s) or None   # Fornum/Forin；Do/While 无
        for b in _blocks(s):
            _block(b, stack, pre=pre)
    else:
        _block(s.body, stack)
        o = s.orelse
        while o is not None:   # ElseIf 链：test 归当前块，体开新作用域
            if _cls(o) == "Block":
                _block(o, stack)
                o = None
            else:
                _mark_tree(o.test, stack)
                _block(o.body, stack)
                o = o.orelse


def _repeat(s, stack):
    """Repeat：体与 until 共用一层（Lua 5.x——until 可见体 local）。"""
    stack.append({})
    for st in s.body.body:
        _stmt(st, stack, stack[-1])
    _mark_tree(s.test, stack)
    stack.pop()
