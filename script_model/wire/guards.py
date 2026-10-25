# -*- coding: utf-8 -*-
"""wire.guards — S3 分支守卫：纯结构链推导 + 四族指针收集（只记录、不新增求值）。

chain(script, ptr) 沿 RFC 6901 指针自脚本树根下行，在穿越控制结构处产出
守卫元素（根→叶路径序）：
- if：进入 branches/{i}/body → phase="body"，taken=[第 i 支 cond]，
  negated=[第 0..i-1 支]（elseif 到达需前面全假）；进入 branches/{i}/cond
  （i>0）→ phase="condition"，taken=[]，negated=[第 0..i-1 支]——条件自身
  尚未证明为真，不记自己的 taken；branches/0/cond 不产本级元素；进入
  orelse 块 → branch="orelse"，taken=[]，negated=[全部支 cond]；
- while/repeat/fornum/forin：进入 body → 循环外罩元素；header 表达式
  （cond/ctrl/iter_exprs）只继承外层链，不插本级元素；repeat 外罩不声称
  首次进入体内须先满足 until 为假；
- closure：进入 FuncLit 的 body（独立表达式或 LocalFuncDef.func 同一规则）
  → 显式边界元素；closure 前的链只描述定义点语境；DoStep 不插元素。
lit 判据调用 walk._lit_truth 同一函数："true"/"false"/null，非字面量不求
值。链推导对不可达结构保持全忠（忠实记录 lit，不删指针、不拒结构）；
池级 lit 观测闸门在 verify_semantics_guards（semantics-s3-plan.md §四.3）。
"""
from .walk import _lit_truth

FAMILIES = ("site", "witness", "derivation", "protocol_region")
_LOOPS = ("WhileStep", "RepeatStep", "ForNumStep", "ForInStep")


def _unesc(seg):
    return seg.replace("~1", "/").replace("~0", "~")


def _lit(cond):
    return {True: "true", False: "false", None: None}[_lit_truth(cond)]


def _cond_entries(step, if_ptr, idxs):
    branches = step.get("branches") or []
    return [{"ptr": f"{if_ptr}/branches/{j}/cond",
             "lit": _lit(branches[j].get("cond"))} for j in idxs]


def _if_elem(step, seg, segs, k, if_ptr):
    if seg == "orelse":
        return {"kind": "if", "step": if_ptr, "branch": "orelse",
                "phase": "body", "taken": [],
                "negated": _cond_entries(step, if_ptr,
                                         range(len(step.get("branches")
                                               or [])))}
    if seg != "branches" or k + 2 >= len(segs):
        return None
    i = int(segs[k + 1])
    nxt = _unesc(segs[k + 2])
    if nxt == "body":
        return {"kind": "if", "step": if_ptr, "branch": i, "phase": "body",
                "taken": _cond_entries(step, if_ptr, [i]),
                "negated": _cond_entries(step, if_ptr, range(i))}
    if nxt == "cond" and i > 0:
        return {"kind": "if", "step": if_ptr, "branch": i,
                "phase": "condition", "taken": [],
                "negated": _cond_entries(step, if_ptr, range(i))}
    return None


def _loop_elem(step, ptr):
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
                      for i in range(len(step.get("iter_exprs") or []))]}


def chain(script, ptr):
    """守卫链：指针路径上穿越控制结构的元素序列（根→叶）。"""
    segs = ptr.split("/")
    if segs and segs[0] == "":
        segs = segs[1:]
    node, out, base = script, [], ""
    for k, raw in enumerate(segs):
        seg = _unesc(raw)
        if isinstance(node, dict):
            tag = node.get("node")
            if tag == "IfStep":
                el = _if_elem(node, seg, segs, k, base)
                if el is not None:
                    out.append(el)
            elif tag in _LOOPS and seg == "body":
                out.append(_loop_elem(node, base))
            elif tag == "FuncLit" and seg == "body":
                out.append({"kind": "closure", "step": base})
        if isinstance(node, list):
            node = node[int(seg)]
        else:
            node = node[seg]
        base += "/" + raw
    return out


def collect(records, target_rows, region_sites):
    """单卡指针集：{ptr: families 固定序列表}；族内去重、跨族合并。"""
    fams = {}

    def add(ptr, fam):
        if ptr:
            fams.setdefault(ptr, set()).add(fam)

    for r in records:
        add(r.get("site"), "site")
    for r in target_rows:
        for w in r.get("witnesses") or []:
            add(w, "witness")
        for d in r.get("derivations") or []:
            for p in d.get("ptrs") or []:
                add(p, "derivation")
    for s in region_sites or ():
        add(s, "protocol_region")
    return {p: [f for f in FAMILIES if f in fs] for p, fs in fams.items()}
