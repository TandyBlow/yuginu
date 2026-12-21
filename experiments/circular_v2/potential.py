"""Potential resources measured by legal continuation search."""
from .card_data import FILLERS
from .goaless_search import explore_goaless, make_order_fn


def nonfiller_zones(snap):
    z = snap["zones"]["0"]
    out = {}
    order = ("hand", "mzone", "szone", "grave", "removed", "extra")
    for name in order:
        for c in z[name]:
            if c["code"] not in FILLERS:
                out[c["code"]] = name
        if name == "mzone":
            for c in z[name]:
                for o in c["overlays"]:
                    if o["code"] not in FILLERS:
                        out[o["code"]] = "overlay"
    for c in snap["deck_order"][0]:
        if c["code"] not in FILLERS:
            out[c["code"]] = "deck"
    return out


def _zone_delta(start_zones, future_zones):
    out = []
    for code, zone in start_zones.items():
        destinations = set()
        for fz in future_zones:
            fut = fz.get(code)
            if fut is not None and fut != zone:
                destinations.add(fut)
        if destinations:
            out.append({"code": code, "from": zone,
                        "reachable_zones": sorted(destinations)})
    return out


def _activated_diff(start_activated, future_activated):
    base = {tuple(x) for x in start_activated}
    added = {tuple(x) for x in future_activated} - base
    return sorted([[x[0], x[1], x[2]] for x in added])


def potential_continuations(spec, terminal, initial_snap, max_nodes=120,
                            timeout=25.0, root=None, order=None):
    """Enumerate legal continuations after a voluntary or terminal board."""
    start_snap = terminal.get("snapshot")
    if start_snap is None:
        return None
    res = explore_goaless(
        spec, mode="optimized", max_nodes=max_nodes, timeout=timeout,
        order="default" if order is None else order, root=root,
        collect_snapshots=True, measure_memory=False, dedup_states=True,
        symmetry_prune={"unselect": True, "position": False, "place": False},
        start_prefix=terminal["prefix"], initial_snap=initial_snap)
    start_zones = nonfiller_zones(start_snap)
    future_terms = [t for t in res["terminals"] if t.get("snapshot")]
    future_zones = [nonfiller_zones(t["snapshot"]) for t in future_terms]
    transitions = _zone_delta(start_zones, future_zones)
    start_act = terminal["features"].get("activated", []) if terminal.get("features") else []
    new_acts = set()
    for t in future_terms:
        f = t.get("features")
        if f:
            new_acts.update(tuple(x) for x in _activated_diff(start_act, f.get("activated", [])))
    new_acts = sorted([[x[0], x[1], x[2]] for x in new_acts])
    future_boards = set()
    for t in future_terms:
        future_boards.add((tuple(sorted(t["snapshot"]["zones"]["0"]["mzone"][i]["code"] for i in range(len(t["snapshot"]["zones"]["0"]["mzone"])))),
                           t["features"]["hand_count"] if t.get("features") else None))
    return {
        "start_prefix_len": len(terminal["prefix"]),
        "start": {k: terminal["features"][k] for k in (
            "hand_count", "field_monsters", "field_links", "szone_count",
            "overlay_material_count", "normal_summon_available", "lp",
            "restriction_count")},
        "continuation_stats": res["stats"],
        "future_terminal_count": len(future_terms),
        "transitions": transitions,
        "newly_activated": new_acts,
        "future_board_classes": len(future_boards),
        "reached_max_nodes_budget": "nodes" in res["stats"]["budget"],
        "reached_time_budget": "time" in res["stats"]["budget"],
    }
