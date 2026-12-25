"""Detect summon procedure calls in V2 handler ASTs."""
from experiments.circular_v2.r12 import v2_ast as A

from . import filter_parse as FP
from . import filter_enrich as FE


def procedural_hints(cid, eid, eff):
    doc, funcs, aliases = FP.document(int(cid))
    if not funcs:
        return []
    names = set()
    stack = [fn.get("body") for fn in FE._handler_fns(funcs, aliases, eff)]
    while stack:
        x = stack.pop()
        if isinstance(x, dict):
            if x.get("node") in ("Call", "Invoke"):
                nm = x.get("method") or ""
                if not nm:
                    d = A.dotted(x.get("callee") or {}) or ""
                    nm = d.split(".")[-1] if d else ""
                if nm.endswith("Summonable") or nm in (
                        "LinkSummon", "SynchroSummon", "XyzSummon",
                        "FusionSummon", "RitualSummon"):
                    names.add(nm)
                elif nm in ("GetLinkedGroup", "GetLinkedGroupCount",
                            "GetLinkedZone", "GetLocationCountFromEx",
                            "GetMZoneCount"):
                    names.add("need:" + nm)
            stack.extend(v for k, v in x.items() if k not in ("node", "span"))
        elif isinstance(x, list):
            stack.extend(x)
    return sorted(names)
