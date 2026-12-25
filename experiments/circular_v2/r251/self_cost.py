"""Detect cost handlers that pay the effect's own card (e.g. Release(GetHandler()))."""
from functools import lru_cache

from experiments.circular_v2.r12 import v2_ast as A

from . import cards as C
from . import filter_parse as FP
from . import filter_enrich as FE

_PAY = {"Release", "SendtoGrave", "Remove", "Banish", "Discard"}


def _has_gethandler(node):
    stack = [node]
    while stack:
        x = stack.pop()
        if isinstance(x, dict):
            if x.get("node") == "Invoke" and x.get("method") == "GetHandler":
                return True
            stack.extend(v for k, v in x.items() if k != "span")
        elif isinstance(x, list):
            stack.extend(x)
    return False


@lru_cache(maxsize=20000)
def cost_self(cid, eid):
    doc, funcs, aliases = FP.document(int(cid))
    if not funcs:
        return False
    eff = C.effect(int(cid), eid) or {}
    ref = (eff.get("handlers") or {}).get("cost")
    if not ref:
        return False
    fns = FE._handler_fns(funcs, aliases, {"handlers": {"cost": ref}})
    for fn in fns:
        body = fn.get("body")
        names = set()
        for n in A.walk(body):
            if isinstance(n, dict) and n.get("node") == "LocalAssign":
                vals = n.get("values") or ()
                if len(vals) == 1 and _has_gethandler(vals[0]):
                    for t in n.get("targets") or ():
                        if t.get("node") == "Name":
                            names.add(t.get("id"))
        for n in A.walk(body):
            if not isinstance(n, dict) or n.get("node") != "Call":
                continue
            d = A.dotted(n.get("callee") or {}) or ""
            if d.split(".")[-1] not in _PAY:
                continue
            for a in n.get("args") or ():
                if _has_gethandler(a):
                    return True
                if a.get("node") == "Name" and a.get("id") in names:
                    return True
    return False
