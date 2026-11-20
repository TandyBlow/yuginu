"""S3 守卫链镜像（零生产导入）——verify_semantics_guards 调用。

固定规范独立实现，不 import script_model：真值仅 nil/false 为假
（0 与空串为真，非 Lit 不求值）；链推导/触发规则按
semantics-s3-plan.md §二逐条重写。region_flags 重构 v6
context_flags 的 inherited∪subtree 等价式：链侧 if/loop 元素 ∨
step 子树内同类节点（nodes() 同径，含节点自身）。
"""


def resolve(doc, pointer):
    node = doc
    for token in pointer.split("/")[1:]:
        token = token.replace("~1", "/").replace("~0", "~")
        node = node[int(token)] if isinstance(node, list) else node[token]
    return node


def _lit(cond):
    if isinstance(cond, dict) and cond.get("node") == "Lit":
        value = cond.get("value")
        return "false" if (value is None or value is False) else "true"
    return None


def _conds(step, ptr, idxs):
    branches = step.get("branches") or []
    return [{"ptr": f"{ptr}/branches/{j}/cond",
             "lit": _lit(branches[j].get("cond"))} for j in idxs]


def _if(step, seg, segs, k, ptr):
    if seg == "orelse":
        return {"kind": "if", "step": ptr, "branch": "orelse",
                "phase": "body", "taken": [],
                "negated": _conds(step, ptr,
                                  range(len(step.get("branches") or [])))}
    if seg != "branches" or k + 2 >= len(segs):
        return None
    i = int(segs[k + 1])
    nxt = segs[k + 2].replace("~1", "/").replace("~0", "~")
    if nxt == "body":
        return {"kind": "if", "step": ptr, "branch": i, "phase": "body",
                "taken": _conds(step, ptr, [i]),
                "negated": _conds(step, ptr, range(i))}
    if nxt == "cond" and i > 0:
        return {"kind": "if", "step": ptr, "branch": i,
                "phase": "condition", "taken": [],
                "negated": _conds(step, ptr, range(i))}
    return None


def _loop(step, ptr):
    kind = step["node"].replace("Step", "").lower()
    if kind in ("while", "repeat"):
        return {"kind": kind, "step": ptr, "cond": f"{ptr}/cond",
                "lit": _lit(step.get("cond"))}
    if kind == "fornum":
        return {"kind": kind, "step": ptr,
                "ctrl": [f"{ptr}/{key}" for key in ("start", "stop", "step")
                         if key in step]}
    return {"kind": kind, "step": ptr,
            "exprs": [f"{ptr}/iter_exprs/{i}"
                      for i in range(len(step.get("iter_exprs") or()))]}


LOOPS = ("WhileStep", "RepeatStep", "ForNumStep", "ForInStep")


def chain(script, ptr):
    """守卫链镜像：与生产同契约的独立重写（篡改生产即与本品分歧）。"""
    segs = ptr.split("/")[1:]
    node, out, base = script, [], ""
    for k, raw in enumerate(segs):
        seg = raw.replace("~1", "/").replace("~0", "~")
        if isinstance(node, dict):
            tag = node.get("node")
            if tag == "IfStep":
                el = _if(node, seg, segs, k, base)
                if el is not None:
                    out.append(el)
            elif tag in LOOPS and seg == "body":
                out.append(_loop(node, base))
            elif tag == "FuncLit" and seg == "body":
                out.append({"kind": "closure", "step": base})
        node = node[int(seg)] if isinstance(node, list) else node[seg]
        base += "/" + raw
    return out


def subtree_kinds(node):
    out, stack = set(), [node]
    while stack:
        n = stack.pop()
        if isinstance(n, dict):
            if "node" in n:
                out.add(n["node"])
            stack.extend(n.values())
        elif isinstance(n, list):
            stack.extend(n)
    return out


def region_flags(guards, script, region_ptr):
    kinds = subtree_kinds(resolve(script, region_ptr))
    return {"conditional": any(g["kind"] == "if" for g in guards)
            or "IfStep" in kinds,
            "looped": any(g["kind"] in ("while", "repeat", "fornum",
                                        "forin") for g in guards)
            or bool(kinds & set(LOOPS))}
