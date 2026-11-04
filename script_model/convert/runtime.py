# -*- coding: utf-8 -*-
"""runtime — rt_det 生成（裁决二口径 A）：调用按方法类别语义完整分类——
runtime=读取/玩家输入（Get*/Is*/Check*/Select*/Announce*/Toss*/Filter 等，
结果由引擎状态或玩家决定，恒标）；action=写操作（Merge/Destroy/Draw 等，
仅结果被消费时标——Merge 是变更操作，复核裁定归 action）；pure=工具与其他
（不标）。rt_det 判"值由运行时状态/玩家输入决定"，非"函数对给定输入是否
确定性"。静态性判定与 format.rules._static_path 同口径；动态接收者的调用
连带标出（目标绑定属运行时）。另含 GetID 派生引用的作用域标注
（apply_getid_derivation）。手写 22 点仅为初始正例，不按位置特判；新增
候选经 regold（rt_det=auto 权威，改表即生效）入样例，逐条清单供人工确认，
误标修正走本表而非样例。
"""
_READ_PREFIX = ("Select", "Announce", "Toss", "Get", "Is", "Check", "Filter")
_ACTION_EXACT = {"Merge", "Destroy", "Release", "Remove", "SpecialSummon",
                 "SpecialSummonStep", "Draw", "DiscardDeck", "SendtoGrave",
                 "SendtoHand", "SendtoDeck", "ShuffleDeck", "ShuffleHand",
                 "ShuffleExtra"}


def classify_method(m):
    """'runtime'（读取/玩家输入）/ 'action'（写操作）/ 'pure'（工具等）。"""
    if m.startswith(_READ_PREFIX):
        return "runtime"
    return "action" if m in _ACTION_EXACT else "pure"


def is_static(e):
    """V2 callee/obj 静态名：Name、Field(obj 递归)、Paren 透传。"""
    k = type(e).__name__
    if k == "Name":
        return True
    if k == "Field":
        return is_static(e.obj)
    return k == "Paren" and is_static(e.expr)


def mark(e, consumed=True):
    """就地置 rt_det：间接 callee/obj 恒标；读取类恒标；写操作类仅消费位
    标；pure 不标。非调用表达式原样返回。"""
    k = type(e).__name__
    if k == "Paren":
        return mark(e.expr, consumed)
    if k == "Invoke":
        indirect, m = not is_static(e.obj), e.method
    elif k == "Call":
        indirect, m = not is_static(e.callee), _method(e.callee)
    else:
        return
    kind = classify_method(m)
    e.rt_det = indirect or kind == "runtime" or (kind == "action" and consumed)


def _method(callee):
    """V2 Call 的被调方法末段名；动态 callee 返回 ''。"""
    while type(callee).__name__ == "Paren":
        callee = callee.expr
    k = type(callee).__name__
    return callee.name if k == "Field" else (
        callee.id if k == "Name" else "")


def apply_getid_derivation(card, top_stmts):
    """GetID 派生标注入口：顶层 GetID 绑定名（除首个表参数）按作用域全树
    标引用 rt_det。函数/匿名函数参数、local、循环变量、repeat 体局部在
    作用域内遮蔽派生名；GetID 绑定自身仍是派生名。赋值 targets 顶层 Name
    是绑定不标，复合目标（t[id]）内部是引用照标。"""
    names = _getid_names(top_stmts)
    if not names:
        return card
    from script_model.format.base import from_dict, to_dict
    return from_dict(_mark_refs(to_dict(card), names))


def _getid_names(top_stmts):
    """顶层 GetID 派生绑定名（local s,id,o=GetID() → {id,o}）。"""
    out = set()
    for st in top_stmts:
        if type(st).__name__ != "LocalAssign":
            continue
        for t, v in zip(st.targets, st.values):
            if str(getattr(getattr(v, "func", None), "id", "")) == "GetID":
                out |= {str(x.id) for x in st.targets[1:]
                        if getattr(x, "id", None)}
    return out


def _mark_refs(d, names):
    """文件作用域播种派生名后走树（就地）。"""
    _walk(d, [dict.fromkeys(names, True)])
    return d


def _is_derived(name, scopes):
    """名字解析到派生绑定（True）即标；内层 None 绑定=非派生遮蔽。"""
    for sc in reversed(scopes):
        if name in sc:
            return bool(sc[name])
    return False


def _is_getid(v):
    """V2 值是否为 GetID() 调用（含括号与辅助点路径）。"""
    while isinstance(v, dict) and v.get("node") == "Paren":
        v = v.get("expr")
    if not isinstance(v, dict) or v.get("node") != "Call":
        return False
    callee = v.get("callee") or {}
    return (callee.get("node") in ("Name", "Field")
            and (callee.get("id") == "GetID"
                 or callee.get("name") == "GetID"))


def _walk(d, scopes):
    """泛递归；作用域承载节点（Block/FunctionDef/FuncLit/循环/If/Repeat/
    局部函数/赋值）单独分发，其余字典泛展开。"""
    if isinstance(d, list):
        for x in d:
            _walk(x, scopes)
        return
    if not isinstance(d, dict):
        return
    k = d.get("node")
    if k == "Block":
        scopes.append({})
        for s in d.get("body", []):
            _walk(s, scopes)
        scopes.pop()
    elif k == "FunctionDef":
        scopes.append(dict.fromkeys(d.get("params", [])))
        _walk(d.get("body"), scopes)
        scopes.pop()
    elif k == "ForNumStep":
        for key in ("start", "stop", "step"):
            _walk(d.get(key), scopes)
        scopes.append({d["var"]: None})
        _walk(d.get("body"), scopes)
        scopes.pop()
    elif k == "ForInStep":
        for v in d.get("iter_exprs", []):
            _walk(v, scopes)
        scopes.append(dict.fromkeys(d.get("targets", [])))
        _walk(d.get("body"), scopes)
        scopes.pop()
    elif k == "IfStep":
        for br in d.get("branches", []):
            _walk(br.get("cond"), scopes)
            _walk(br.get("body"), scopes)
        _walk(d.get("orelse"), scopes)
    elif k == "LocalFuncDef":
        scopes[-1][d.get("name")] = None
        fn = d.get("func") or {}
        scopes.append(dict.fromkeys(fn.get("params", [])))
        _walk(fn.get("body"), scopes)
        scopes.pop()
    elif k == "LocalAssign":
        values = d.get("values", [])
        for v in values:
            _walk(v, scopes)
        getid = any(_is_getid(v) for v in values)
        for t in d.get("targets", []):
            if t.get("node") == "Name":
                nm = str(t.get("id"))
                # GetID 绑定本身仍是派生名；其余 local 才是遮蔽。
                scopes[-1][nm] = True if getid and nm in scopes[0] else None
            else:
                _walk(t, scopes)
    elif k == "Assign":
        for v in d.get("values", []):
            _walk(v, scopes)
        for t in d.get("targets", []):
            if t.get("node") != "Name":
                _walk(t, scopes)   # 顶层 Name 是绑定；复合目标内部是引用
    elif k == "FuncLit":
        scopes.append(dict.fromkeys(d.get("params", [])))
        _walk(d.get("body"), scopes)
        scopes.pop()
    elif k == "RepeatStep":
        # repeat 体的 local 在 until 条件内仍可见。
        scopes.append({})
        body = d.get("body") or {}
        for s in body.get("body", []):
            _walk(s, scopes)
        _walk(d.get("cond"), scopes)
        scopes.pop()
    elif k == "Name":
        if _is_derived(str(d.get("id")), scopes):
            d["rt_det"] = True
    else:
        for v in d.values():
            _walk(v, scopes)
