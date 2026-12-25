"""Attribute reveal and extra-material axis builders."""
from collections import defaultdict

from . import model as M, paths as P, profile_rules as R
from .axes_common import (_ATTR, _aid, _union_outputs, _ext_inputs,
                          _locks)

def _reveal_axes(graph, profiles, main_cids):
    axes = []
    attr_consumers = defaultdict(list)
    for c in main_cids:
        for n in profiles[c].get("needs") or ():
            if n["kind"] != "reveal":
                continue
            for tok in R.attr_names(n["filter"]):
                attr_consumers[tok].append((c, n))
    for tok, uses in sorted(attr_consumers.items()):
        attr = _ATTR.get(tok, tok.replace("ATTRIBUTE_", ""))
        consumers = sorted({c for c, _ in uses})
        providers = [c for c in main_cids
                     if profiles[c].get("attr_name") == attr]
        if not consumers or not providers:
            continue
        cards = tuple(sorted(set(consumers) | set(providers)))
        outs = _union_outputs(profiles, consumers)
        prov_outs = _union_outputs(profiles, providers)
        subaxes = []
        for c in consumers:
            ns = [n for cc, n in uses if cc == c]
            for n in ns:
                sub_cards = sorted(set([c] + providers))
                subaxes.append({
                    "consumer": c, "eid": n["eid"], "attrs": [attr],
                    "min_count": n["min_count"],
                    "cards": sub_cards,
                    "providers_matching": providers})
        tid = "tac_" + P.canonical_sha({"k": "reveal_attr", "attr": attr,
                                        "c": consumers})[:12]
        tactic = M.tactic_record(
            tid, cards,
            [{"op": "reveal_condition", "attribute": attr,
              "consumers": consumers, "providers": providers}],
            {}, [], outs,
            external_inputs=_ext_inputs(profiles, consumers),
            conditions=["reveal_hand_attribute:" + attr],
            locks=_locks(profiles, cards), source="graph_reveal",
            status="candidate_graph", meta={"attribute": attr})
        axes.append(M.axis_record(
            _aid("reveal_attr", cards, attr), cards, [tactic],
            _ext_inputs(profiles, consumers), outs, _locks(profiles, cards),
            roles={**{str(c): "reveal_consumer" for c in consumers},
                   **{str(p): "attribute_provider" for p in providers}},
            subaxes=subaxes,
            meta={"kind": "attribute_reveal_network", "attribute": attr,
                  "consumers": consumers, "providers": providers,
                  "provider_outputs": prov_outs,
                  "provider_conditional_outputs": sorted(
                      {o["tag"] for p in providers
                       for o in profiles[p]["output_rows"]
                       if o["conditional"]}),
                  "shared_provider_pool": True}))
    return axes


def _extra_axes(graph, profiles, extra_cids):
    axes = []
    for h in graph["hyperedges"]:
        if h["kind"] != "extra_material":
            continue
        req = h.get("requirement") or {}
        if not req.get("legal"):
            continue
        t = h["target"]
        cards = tuple(sorted(set(h["inputs"]) | {t}))
        combos = req.get("combinations") or []
        common = set(combos[0]) if combos else set()
        for cb in combos[1:]:
            common &= set(cb)
        outs = _union_outputs(profiles, [t])
        t_sc = set(profiles[t].get("setcodes") or ()) - {0}
        shared_series = any(t_sc & (set(profiles[m].get("setcodes") or ()) -
                                    {0}) for m in h["inputs"])
        kind = ("extra_material_hyperedge" if shared_series
                else "generic_material_hyperedge")
        axes.append(M.axis_record(
            _aid(kind, cards, str(t)), cards, [],
            _ext_inputs(profiles, [t]), outs, _locks(profiles, cards),
            roles={**{str(x): "material" for x in h["inputs"]},
                   str(t): "extra_target"},
            meta={"kind": kind, "target": t,
                  "target_name": P.name(t),
                  "procedure": req.get("procedure"),
                  "count": req.get("count"), "level": req.get("level"),
                  "n_combinations": len(combos),
                  "essential_materials": sorted(common),
                  "substitutable_materials": sorted(set(h["inputs"]) - common),
                  "requirement": {"filter": req.get("filter"),
                                  "count": req.get("count"),
                                  "level": req.get("level")}}))
    return axes
