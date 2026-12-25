"""Detect OR conditions between existence checks in V2 handler ASTs."""
import json
from functools import lru_cache

from experiments.circular_v2.r12 import v2_ast as A

from . import filter_parse as FP
from .filter_enrich import _CALLS, _SELECT_FIRST, _handler_fns


def _assign_calls(fn):
    out = []
    for n in A.walk(fn.get("body")):
        if not isinstance(n, dict) or n.get("node") != "LocalAssign":
            continue
        tg = n.get("targets") or []
        vs = n.get("values") or []
        if len(tg) != 1 or len(vs) != 1 or tg[0].get("node") != "Name":
            continue
        v = vs[0]
        if isinstance(v, dict) and v.get("node") == "Call":
            nm = (A.dotted(v.get("callee") or {}) or "").split(".")[-1]
            if nm in _CALLS:
                out.append((tg[0].get("id"), nm, v.get("args") or []))
    return out


def _name_ids(node):
    out = []
    stack = [node]
    while stack:
        x = stack.pop()
        if isinstance(x, dict):
            if x.get("node") == "Name":
                out.append(x.get("id"))
            stack.extend(v for k, v in x.items() if k not in ("node", "span"))
        elif isinstance(x, list):
            stack.extend(x)
    return out


def _parse_call_side(name, args):
    from .action_fields import zones
    if name in _SELECT_FIRST:
        return None
    if name in ("SelectTarget",):
        locs = []
        pl = A.expr_const_text(args[2]) if len(args) > 2 else ""
        for i in (3, 4):
            if i < len(args):
                locs.extend(A.const_names([args[i]]))
        zs = zones(locs)
        return (zs, "opponent" if "1-tp" in pl else "self")
    if len(args) < 5:
        return None
    pl = A.expr_const_text(args[1]) if len(args) > 1 else ""
    sl = A.const_names([args[2]]) if len(args) > 2 else []
    ol = A.const_names([args[3]]) if len(args) > 3 else []
    sz, oz = zones(sl), zones(ol)
    if sz and not oz:
        return (sz, "opponent" if "1-tp" in pl else "self")
    if oz and not sz:
        return (oz, "opponent" if "1-tp" not in pl else "self")
    if sz and oz:
        return (list(dict.fromkeys(sz + oz)), "either")
    return None


@lru_cache(maxsize=20000)
def exists_or_groups(cid, eid):
    doc, funcs, aliases = FP.document(int(cid))
    if not funcs:
        return ()
    from . import cards as C
    eff = C.effect(int(cid), eid) or {}
    groups = []
    for fn in _handler_fns(funcs, aliases, eff):
        assigns = {v: (nm, args) for v, nm, args in _assign_calls(fn)}
        if not assigns:
            continue
        for n in A.walk(fn.get("body")):
            if not isinstance(n, dict) or n.get("node") != "BinOp"                     or n.get("op") != "or":
                continue
            ids = [x for x in _name_ids(n) if x in assigns]
            if len(set(ids)) < 2:
                continue
            opts = []
            for vid in dict.fromkeys(ids):
                nm, args = assigns[vid]
                side = _parse_call_side(nm, args)
                if side:
                    opts.append({"owner": side[1], "zones": side[0],
                                 "call": nm})
            if len(opts) >= 2:
                groups.append(opts)
    # dedupe
    out, seen = [], set()
    for g in groups:
        key = json.dumps(g, sort_keys=True)
        if key not in seen:
            seen.add(key)
            out.append(g)
    return tuple(out)
