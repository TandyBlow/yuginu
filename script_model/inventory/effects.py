# -*- coding: utf-8 -*-
"""effects — 效果变量识别（v4：作用域机——独立分支环境+汇合不确定）。

v4 评审修正：
- **函数体完全独立**：新作用域栈，参数绑定为未知，体内改写不外溢（未调用的
  函数不再污染外层——unused() 反例已修）。
- **分支独立分析+汇合**：If/ElseIf/循环体在"外层环境拷贝"里分析，块内经 Assign
  改写的外层名，块后统一汇合为**未知**（路径不确定 → 后续 Set* 归
  receiver_unknown）；块内新声明（LocalAssign）不外溢。
- **ElseIf 补扫**：此前类名比对写成 If 恒不匹配 ElseIf，elseif 分支里的
  Effect 创建与槽位全部漏记——已修。
- 绑定三态：E=已确认效果变量 / N=非效果 / U=未知（参数、汇合不确定）。
  Set* 仅在接收者解析为 E 时入已确认集；N/U/未绑定 → receiver_unknown。

Set* 三类（接口含义口径，同 v3）：handler_slot 四槽位+函数引用；setvalue 按首参
参数类型分桶（name_ref 仅名字引用）；attr_set 属性数据（含常量名引用）；
inline_func 非槽位传函数字面量；unknown 形态不明。函数字面量内的 Set* 不识别
（表达式位置局限同前），clone 口径：:Clone() 方法与 Effect.Clone 静态都计。
"""
from ..lua.parse import dotted_name, invoke_parts, node_line

SLOTS = ("SetCondition", "SetCost", "SetTarget", "SetOperation")
_STATICS = {"Effect.CreateEffect": "create", "Effect.GlobalEffect": "global_effect",
            "Effect.Clone": "clone"}
_BLOCKS = ("While", "Repeat", "Fornum", "Forin", "Do")
_FUNCS = ("Function", "LocalFunction", "Method", "AnonymousFunction")
E, N, U = True, False, None


def _is_funcref(arg):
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
    if not name:
        return "absent"
    for s in reversed(scopes):
        if name in s:
            return s[name]
    return "absent"


def _assign_write(scopes, name, val):
    for s in reversed(scopes):
        if name in s:
            s[name] = val
            return
    scopes[0][name] = val


def scan_effect_vars(tree, detail):
    """作用域机扫描 → (已确认 Set* 调用节点 id 集, lifecycle dict)。"""
    ids, life = set(), {"create": 0, "global_effect": 0, "clone": 0}

    def is_effect_expr(v, scopes):
        vt = type(v).__name__
        if vt == "Call":
            return _STATICS.get(dotted_name(v.func)) is not None
        if vt == "Invoke":
            src, method = invoke_parts(v)
            return method == "Clone" and _lookup(src, scopes) is E
        if vt == "Name":
            return _lookup(dotted_name(v), scopes) is E
        return False

    def bind_life(nm, v, line):
        vt = type(v).__name__
        kind = "alias"
        if vt == "Call":
            kind = _STATICS.get(dotted_name(v.func), "alias")
        elif vt == "Invoke":
            kind = "clone"
        life[kind] = life.get(kind, 0) + 1
        detail.append(("lifecycle", kind, line, nm))

    def walk_block(block, scopes):
        """→ 本块内"跨块写"的名字集合（最近绑定不在本块作用域的 Assign 写）。

        语义（v5 评审修正）：
        - 循环变量（Fornum.target/Forin.targets）绑定为本块局部非效果值——遮蔽外层
          同名（`for e=1,2 do e:SetType(..) end` 的 e 不再误认外层 Effect）；
        - If/ElseIf/else 与循环体各自在"外层环境拷贝"中分析，互不可见、也不在分析
          途中污染外层；全部分支结束后按"改写过外层名的并集"一次性汇合为 U；
        - 写入本块已声明名字（LocalAssign 声明或块内遮蔽）不外溢——
          `do local e=5; e=nil end` 不影响外层。
        """
        written = set()
        for st in block.body:
            t = type(st).__name__
            if t in ("Assign", "LocalAssign"):
                vals = [is_effect_expr(v, scopes) for v in st.values]
                for i, tgt in enumerate(st.targets):
                    nm = dotted_name(tgt)
                    if not nm:
                        continue
                    val = vals[i] if i < len(vals) else N
                    if t == "LocalAssign":
                        scopes[-1][nm] = val
                    else:
                        if _lookup(nm, scopes) == "absent":
                            scopes[0][nm] = val
                        else:
                            _assign_write(scopes, nm, val)
                            if nm not in scopes[-1]:
                                written.add(nm)  # 最近绑定不在本块——跨块写
                    if val and st.values:
                        bind_life(nm, st.values[i] if i < len(st.values) else None,
                                  node_line(st))
            elif t == "Invoke":
                recv, method = invoke_parts(st)
                if method and method.startswith("Set") \
                        and _lookup(recv, scopes) is E:
                    ids.add(id(st))
            elif t == "If":
                branches, orelse = [st.body], st.orelse
                while orelse is not None:
                    ot = type(orelse).__name__
                    if ot == "Block":
                        branches.append(orelse)
                        break
                    if ot == "ElseIf":
                        branches.append(orelse.body)
                        orelse = orelse.orelse
                        continue
                    break
                touched = set()
                for body in branches:  # 各分支从同一份进入前环境独立分析
                    touched |= walk_block(body, [dict(s) for s in scopes] + [{}])
                for nm in touched:  # 全部分支结束后一次性汇合
                    _assign_write(scopes, nm, U)
                    if nm not in scopes[-1]:
                        written.add(nm)
            elif t in _BLOCKS:
                child = [dict(s) for s in scopes] + [{}]
                if t == "Forin":
                    for tgt in st.targets:
                        nm = dotted_name(tgt)
                        if nm:
                            child[-1][nm] = N  # 循环变量：非效果，遮蔽外层
                elif t == "Fornum":
                    nm = dotted_name(st.target)
                    if nm:
                        child[-1][nm] = N
                touched = walk_block(st.body, child)
                for nm in touched:  # 逃出循环体的写才汇合；块内局部写丢弃
                    _assign_write(scopes, nm, U)
                    if nm not in scopes[-1]:
                        written.add(nm)
            elif t in _FUNCS:
                child = [{}]
                for a in st.args:
                    nm = dotted_name(a)
                    if nm:
                        child[0][nm] = U  # 参数未知
                if t != "AnonymousFunction":
                    nm = dotted_name(st.name)
                    if nm:
                        bind(scopes, nm, N)  # 函数对象本身非效果
                walk_block(st.body, child)  # 独立环境：体内改写不外溢
        return written

    def bind(scopes, name, val):
        scopes[-1][name] = val

    walk_block(tree.body, [{}])
    return ids, life
