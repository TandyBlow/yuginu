"""Detect negated existence conditions in V2 handler ASTs."""
import json

from experiments.circular_v2.r12 import v2_ast as A

from . import filter_parse as FP
from . import filter_enrich as FE


def negated_exists(cid, eid):
    """Find `not Duel.IsExistingMatchingCard(f, tp, loc...)` style conditions."""
    doc, funcs, aliases = FP.document(int(cid))
    if not funcs:
        return ()
    from . import cards as C
    eff = C.effect(int(cid), eid) or {}
    out, seen = [], set()
    for fn in FE._handler_fns(funcs, aliases, eff):
        stack = [fn.get("body")]
        while stack:
            x = stack.pop()
            if isinstance(x, dict):
                if x.get("node") == "UnOp" and x.get("op") == "not":
                    op = x.get("operand") or {}
                    if op.get("node") == "Call":
                        d = A.dotted(op.get("callee") or {}) or ""
                        nm = d.split(".")[-1] if d else ""
                        if nm in FE._CALLS:
                            args = op.get("args") or ()
                            f = FP.analyze_expr(args[0], funcs, aliases) if args else {}
                            zs = FE._zones(args, nm)
                            sig = json.dumps([nm, zs, f], sort_keys=True)
                            if sig not in seen:
                                seen.add(sig)
                                out.append({"call": nm, "zones": zs,
                                            "filter": f, "span": x.get("span")})
                stack.extend(v for k, v in x.items() if k not in ("node", "span"))
            elif isinstance(x, list):
                stack.extend(x)
    return tuple(out)
