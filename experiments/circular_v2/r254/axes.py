"""Automatic tactical axis candidates from the resource graph."""
from collections import defaultdict

from . import axes_chains as AC, axes_nodes as AN
from . import model as M, paths as P, profile as PR, relations as REL
from .axes_common import _aid, _union_outputs, _ext_inputs, _locks

def _solver_axes(solver, profiles):
    if not solver:
        return []
    groups = defaultdict(list)
    for res in solver.get("results") or ():
        for tac in res.get("tactics") or ():
            groups[int(res["target"])].append(tac)
    axes = []
    for t, tacs in sorted(groups.items()):
        cards = tuple(sorted({c for x in tacs for c in x["cards"]}))
        verified = [x for x in tacs if x["status"] == "engine_verified"]
        outs = _union_outputs(profiles, cards)
        axes.append(M.axis_record(
            _aid("solver", cards, str(t)), cards, tacs,
            _ext_inputs(profiles, cards), outs, _locks(profiles, cards),
            roles={str(c): "solver_used" for c in cards},
            meta={"kind": "solver_xyz_tactic", "target": t,
                  "target_name": P.name(t), "n_tactics": len(tacs),
                  "n_engine_verified": len(verified),
                  "status": "engine_verified" if verified else
                  "solver_candidate",
                  "hands": [x["hand_req"] for x in tacs]}))
    return axes


def discover_axes(deck, graph=None, solver=None, limit=80):
    graph = graph or REL.build_graph(deck)
    main_cids = sorted(set(int(c) for c in deck.get("main") or ()))
    extra_cids = sorted(set(int(c) for c in deck.get("extra") or ()))
    all_cids = sorted(set(main_cids) | set(extra_cids))
    profiles = {c: PR.profile(c) for c in all_cids}
    axes = []
    axes += AC._chain_axes(graph, profiles, main_cids, extra_cids)
    axes += AC._search_entry_axes(graph, profiles, main_cids)
    axes += AN._reveal_axes(graph, profiles, main_cids)
    axes += AN._extra_axes(graph, profiles, extra_cids)
    axes += _solver_axes(solver, profiles)
    material_candidates = [a for a in axes
                           if a["meta"]["kind"] == "generic_material_hyperedge"]
    axes = [a for a in axes
            if a["meta"]["kind"] != "generic_material_hyperedge"]
    seen, uniq = set(), []
    for a in axes:
        m = a["meta"]
        key = (m["kind"], tuple(sorted(a["cards"])), m.get("enabler"),
               m.get("searcher"), tuple(m.get("targets") or ()),
               m.get("target"), m.get("attribute"))
        if key in seen:
            continue
        seen.add(key)
        uniq.append(a)
    axes = uniq
    by_kind = defaultdict(int)
    for a in axes:
        by_kind[a["meta"]["kind"]] += 1
    return {"axes": axes[:limit], "material_candidates": material_candidates,
            "stats": {
        "total_axes": len(axes), "kept": min(len(axes), limit),
        "truncated": max(0, len(axes) - limit), "by_kind": dict(by_kind),
        "n_generic_material_candidates": len(material_candidates),
        "cards_in_deck": len(all_cids)}}


def axis_for_attribution(axes, cid):
    return [a["id"] for a in axes if int(cid) in a["cards"]]
