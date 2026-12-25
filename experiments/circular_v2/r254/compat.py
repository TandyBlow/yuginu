"""Pairwise directional axis compatibility matrix (10 relations)."""
from collections import defaultdict

from . import profile as PR
from .compat_facts import _axis_facts, _core_cards
from .compat_rel import RELATIONS, _dir_relations

def compatibility_matrix(axes, graph, profiles=None):
    if profiles is None:
        cids = sorted({c for a in axes for c in a["cards"]})
        profiles = {c: PR.profile(c) for c in cids}
    facts = _axis_facts(axes, profiles, graph)
    out = []
    for a in axes:
        for b in axes:
            if a["id"] == b["id"]:
                continue
            ev = _dir_relations(facts[a["id"]], facts[b["id"]], graph,
                                profiles)
            entry = {"a": a["id"], "b": b["id"],
                     "a_kind": a["meta"].get("kind"),
                     "b_kind": b["meta"].get("kind"),
                     "relations": {}}
            for k in RELATIONS:
                entry["relations"][k] = {
                    "present": bool(ev[k]), "n": len(ev[k]),
                    "evidence": ev[k][:6]}
            out.append(entry)
    counts = defaultdict(int)
    for e in out:
        for k in RELATIONS:
            if e["relations"][k]["present"]:
                counts[k] += 1
    return {"axes": [a["id"] for a in axes], "relations": RELATIONS,
            "pairs": out, "present_counts": dict(counts),
            "note": "directional; evidence lists are capped at 6 items"}


def summarize_pair(entry):
    return {"a": entry["a"], "b": entry["b"],
            "present": [k for k, v in entry["relations"].items()
                        if v["present"]]}
