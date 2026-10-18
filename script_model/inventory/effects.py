# -*- coding: utf-8 -*-
"""effects — 效果变量识别（v3：作用域感知）与 Set* 按接口含义分类。

v3 评审修正：
- **作用域栈**：函数体/do 块/循环体各开新作用域；for 循环变量、函数参数在子作用域
  绑定（参数绑定为"未知"，遮蔽外层同名）。
- **改赋值失效**：已确认的效果变量被重赋值为非效果值（含被局部声明遮蔽）后，失效
  ——后续 Set* 归 receiver_unknown。
- **返回值改为"已确认的 Set* 调用节点 id 集"**（statement 位置的 Invoke；嵌在
  表达式内的 Set* 不识别，落 receiver_unknown——局限已记）。walk 侧按 id(n) 判定。
- 无法确认的接收者（未绑定/参数/已失效/嵌套表达式）→ receiver_unknown。

Set* 三类（接口含义口径，同 v2）：handler_slot 四槽位+函数引用；setvalue 按首参
参数类型分桶（name_ref 仅名字引用）；attr_set 属性数据（含常量名引用）；inline_func
非槽位传函数字面量；unknown 形态不明；receiver_unknown 接收者不可确认。
"""
from ..lua.parse import dotted_name, invoke_parts, node_line

SLOTS = ("SetCondition", "SetCost", "SetTarget", "SetOperation")
_STATICS = {"Effect.CreateEffect": "create", "Effect.GlobalEffect": "global_effect",
            "Effect.Clone": "clone"}
_BLOCKS = ("While", "Repeat", "Fornum", "Forin", "Do")
_FUNCS = ("Function", "LocalFunction", "Method", "AnonymousFunction")


def _is_funcref(arg):
    """函数引用（按槽位接口含义）：函数字面量或可解析点分名。"""
    t = type(arg).__name__
    if t in ("Function", "AnonymousFunction"):
        return True
    if t in ("Name", "Index"):
        return dotted_name(arg) is not None
    return False


def _param_kind(arg):
    """SetValue 首参参数类型。name_ref 只是名字引用，指向类型未解析。"""
    t = type(arg).__name__ if arg is not None else "none"
    if t in ("Function", "AnonymousFunction"):
        return "function"
    if t == "Number":
        try:
            return "integer" if float(arg.n).is_integer() else "float"
        except (TypeError, ValueError):
            return "other"
    if t == "UMinusOp" and type(arg.operand).__name__ == "Number":
        return "integer"
    if t in ("TrueExpr", "FalseExpr"):
        return "boolean"
    if t == "Name" or (t == "Index" and dotted_name(arg) is not None):
        return "name_ref"
    if t.endswith("Op") or t in ("Invoke", "Call", "Dots", "Varargs"):
        return "expression"
    return "other"


def classify_set(stats, detail, method, args, line):
    """效果变量上的一条 Set* 调用 → 三类（接口含义口径）。"""
    if method == "SetValue":
        kind = _param_kind(args[0] if args else None)
        stats["setvalue_param"][kind] += 1
        stats["set_class"]["setvalue"] += 1
        detail.append(("setvalue", kind, line, method))
        return
    if method in SLOTS and args and _is_funcref(args[0]):
        stats["set_class"]["handler_slot"] += 1
        stats["slot"][method] += 1
        detail.append(("slot", method, line, ""))
        return
    t = type(args[0]).__name__ if args else "none"
    if not args:
        bucket = "unknown"
    elif t in ("Function", "AnonymousFunction"):
        bucket = "inline_func"
    elif t in ("Name", "Index", "Number", "TrueExpr", "FalseExpr", "String") \
            or (t == "UMinusOp" and type(args[0].operand).__name__ == "Number"):
        bucket = "attr_set"
    else:
        bucket = "unknown"
    stats["set_class"][bucket] += 1
    detail.append(("set_class", f"{method}:{bucket}", line, ""))


def _lookup(name, scopes):
    """True=效果变量 / False=非效果 / None=未绑定（参数、未声明）。"""
    if not name:
        return None
    for s in reversed(scopes):
        if name in s:
            return s[name]
    return None


def scan_effect_vars(tree, detail):
    """文档序 + 作用域栈扫描 → (已确认 Set* 调用节点 id 集, lifecycle dict)。"""
    ids, life = set(), {"create": 0, "global_effect": 0, "clone": 0}

    def is_effect_expr(v, scopes):
        vt = type(v).__name__
        if vt == "Call":
            return _STATICS.get(dotted_name(v.func)) is not None
        if vt == "Invoke":
            src, method = invoke_parts(v)
            return method == "Clone" and _lookup(src, scopes) is True
        if vt == "Name":
            return _lookup(dotted_name(v), scopes) is True
        return False

    def bind(scopes, name, val):
        scopes[-1][name] = val

    def assign(scopes, name, val):
        for s in reversed(scopes):
            if name in s:
                s[name] = val
                return
        scopes[0][name] = val  # 脚本级全局

    def walk_block(block, scopes):
        for st in block.body:
            t = type(st).__name__
            if t in ("Assign", "LocalAssign"):
                vals = [is_effect_expr(v, scopes) for v in st.values]
                for i, tgt in enumerate(st.targets):
                    nm = dotted_name(tgt)
                    if not nm:
                        continue
                    val = vals[i] if i < len(vals) else False
                    (bind if t == "LocalAssign" else assign)(scopes, nm, val)
                    if val:
                        kind = "alias"
                        v = st.values[i]
                        if type(v).__name__ == "Call":
                            kind = _STATICS.get(dotted_name(v.func), "alias")
                        elif type(v).__name__ == "Invoke":
                            kind = "clone"
                        life[kind] = life.get(kind, 0) + 1
                        detail.append(("lifecycle", kind, node_line(st), nm))
            elif t == "Invoke":
                recv, method = invoke_parts(st)
                if method and method.startswith("Set") \
                        and _lookup(recv, scopes) is True:
                    ids.add(id(st))
            elif t in _BLOCKS:
                child = scopes + [{}]
                if t == "Forin":
                    for tgt in st.targets:
                        nm = dotted_name(tgt)
                        if nm:
                            bind(child, nm, None)
                elif t == "Fornum":
                    nm = dotted_name(st.target)
                    if nm:
                        bind(child, nm, None)
                walk_block(st.body, child)
            elif t == "If":
                walk_block(st.body, scopes + [{}])
                orelse = st.orelse
                while orelse is not None:
                    ot = type(orelse).__name__
                    if ot == "Block":
                        walk_block(orelse, scopes + [{}])
                        break
                    if ot == "If":
                        walk_block(orelse.body, scopes + [{}])
                        orelse = orelse.orelse
                        continue
                    break
            elif t in _FUNCS:
                child = scopes + [{}]
                for a in st.args:
                    nm = dotted_name(a)
                    if nm:
                        bind(child, nm, None)  # 参数：未知，遮蔽外层
                if t != "AnonymousFunction":
                    nm = dotted_name(st.name)
                    if nm:
                        bind(scopes, nm, False)  # 函数对象本身非效果
                walk_block(st.body, child)

    walk_block(tree.body, [{}])
    return ids, life
