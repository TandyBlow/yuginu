"""Pending prompt-item extraction from a plan step (split for module size)."""
from experiments.circular_v2.r255.engine_prompts import ZONE

EXTRA_OPS = ("xyz_summon", "link_summon", "synchro_summon", "fusion_summon",
             "contact_fusion")


def pending(step):
    out = []
    op = step.get("op")
    if op in EXTRA_OPS:
        if op == "fusion_summon":
            out.append({"kind": "fusion_target", "cid": int(step["target"])})
        for m in step.get("materials") or ():
            out.append({"kind": "material", "cid": int(m)})
    for cost in step.get("costs") or ():
        if cost.get("cid") is not None and \
                cost.get("kind") not in ("detach",):
            out.append({"kind": "cost", "cid": int(cost["cid"]),
                        "zone": ZONE.get(str(cost.get("zone") or "").upper())})
    for t in step.get("targets") or ():
        out.append({"kind": "target", "cid": int(t), "zone": None})
    for s in step.get("search") or ():
        out.append({"kind": "search", "cid": int(s), "zone": 1})
    for d in step.get("discard") or ():
        out.append({"kind": "discard",
                    "cid": int(d) if d not in (None, 0) else None, "zone": None})
    for d in step.get("choices") or ():
        if isinstance(d, dict):
            out.append({"kind": "choice", "cid": int(d["cid"]),
                        "zone": ZONE.get(str(d.get("zone") or "").upper())})
        else:
            out.append({"kind": "choice", "cid": int(d), "zone": None})
    return out
