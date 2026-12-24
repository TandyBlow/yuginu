"""Resource-constrained directed hypergraph over extracted local tactics."""
from collections import defaultdict

from . import card_meta as CM
from . import resources as RS


def node_for_resource(res, direction="in"):
    k = res.get("kind")
    if k == "card":
        zone = res.get("zone") or "unknown"
        pats = res.get("patterns") or CM.patterns(res.get("code"))
        if res.get("is_extra") and zone == "extra":
            return f"{zone}:extra_deck_monster"
        if "monster" in pats:
            lv = res.get("level")
            cat = "monster" + (f":lv{lv}" if lv else "")
            if "tuner" in pats:
                cat += ":tuner"
            return f"{zone}:{cat}"
        if "spell" in pats:
            return f"{zone}:spell"
        if "trap" in pats:
            return f"{zone}:trap"
        return f"{zone}:card"
    if k == "generic_card":
        pats = sorted(p for p in (res.get("patterns") or [])
                      if not str(p).startswith("zone:"))
        key = "+".join(pats[:4]) or "any"
        return f"{res.get('zone')}:generic:{key}"
    if k == "deck_card":
        return f"deck:card:{res.get('code')}"
    if k == "deck_count":
        return "deck:count"
    if k == "normal_summon":
        return "action:normal_summon"
    if k == "lp":
        return "resource:lp"
    if k == "effect_use":
        return f"constraint:effect_use:{res.get('key')}"
    return f"other:{k}"


def node_for_output(o):
    k = o.get("kind")
    if k == "card":
        zone = o.get("zone") or "unknown"
        return node_for_resource({
            "kind": "card", "zone": zone, "code": o.get("code"),
            "patterns": o.get("patterns"), "level": o.get("level"),
            "is_extra": o.get("is_extra"),
        }, "out")
    if k == "damage":
        return "outcome:damage"
    if k == "lp_gain":
        return "resource:lp"
    if k == "win_damage":
        return "outcome:win"
    if k == "card_state":
        return f"{o.get('zone')}:state_change"
    return f"outcome:{k}"


def node_for_restr(r):
    v = r.get("value")
    return "restriction:" + str(r.get("kind")) + (f":{v}" if v else "")


def conservation(tactic):
    cons = 0
    prod = 0
    for r in tactic.get("C") or []:
        k = r.get("kind")
        if k in ("card", "generic_card", "deck_card", "deck_count"):
            cons += int(r.get("count") or 0)
    for o in tactic.get("O") or []:
        if o.get("kind") == "card":
            prod += int(o.get("count") or 1)
    delta = prod - cons
    note = "balanced"
    if delta > 0:
        note = "created_cards_or_tokens"
    elif delta < 0:
        note = "cards_left_tracked_zones"
    return {"consumed_cards": cons, "produced_cards": prod,
            "delta": delta, "balanced": delta == 0, "note": note}


def build_resource_graph(tactics, deck_tag=None):
    nodes = {}

    def touch(nid, role, res=None):
        n = nodes.setdefault(nid, {
            "id": nid, "roles": set(), "sample_cards": set(),
            "tactics": set(),
        })
        n["roles"].add(role)
        if res:
            if res.get("code"):
                n["sample_cards"].add(res["code"])
            for r in res.get("R") or []:
                pass
        return n

    edges = []
    for t in tactics:
        tid = t.get("id")
        inputs, consumes, outputs, constrs = [], [], [], []
        for r in t.get("P") or []:
            nid = node_for_resource(r, "in")
            inputs.append(nid)
            touch(nid, "requirement", r)["tactics"].add(tid)
        for r in t.get("C") or []:
            nid = node_for_resource(r, "in")
            consumes.append(nid)
            touch(nid, "consumed", r)["tactics"].add(tid)
        for o in t.get("O") or []:
            if o.get("kind") == "card_state":
                continue
            nid = node_for_output(o)
            outputs.append(nid)
            touch(nid, "produced", o)["tactics"].add(tid)
        for r in t.get("R") or []:
            nid = node_for_restr(r)
            constrs.append(nid)
            touch(nid, "restriction", None)["tactics"].add(tid)
        for r in t.get("C") or []:
            if r.get("kind") == "effect_use":
                nid = node_for_resource(r, "in")
                constrs.append(nid)
                touch(nid, "constraint", r)["tactics"].add(tid)
        cons = conservation(t)
        edges.append({
            "id": tid, "tactic_id": tid, "stage": t.get("stage") or [],
            "inputs": sorted(set(inputs)),
            "consumes": sorted(set(consumes)),
            "outputs": sorted(set(outputs)),
            "constraints": sorted(set(constrs)),
            "inputs_detail": t.get("P") or [],
            "consumes_detail": t.get("C") or [],
            "outputs_detail": t.get("O") or [],
            "restrictions": t.get("R") or [],
            "bindings": t.get("B") or [],
            "ops_count": len(t.get("ops") or []),
            "ops": t.get("ops") or [],
            "context_start": t.get("context_start"),
            "root_safe": t.get("root_safe"),
            "n_sources": t.get("n_sources", 1),
            "n_win_sources": t.get("n_win_sources", 0),
            "n_fail_sources": t.get("n_fail_sources", 0),
            "support": t.get("support") or [],
            "source": t.get("source") or {},
            "verification": t.get("verification") or {},
            "conservation": cons,
        })
    out_nodes = []
    for nid, n in nodes.items():
        out_nodes.append({
            "id": nid, "roles": sorted(n["roles"]),
            "degree": len(n["tactics"]),
            "sample_cards": sorted(n["sample_cards"]),
            "sample_names": [CM.name(c) for c in sorted(n["sample_cards"])[:6]],
            "label": nid,
        })
    out_nodes.sort(key=lambda x: (-x["degree"], x["id"]))
    balanced = sum(1 for e in edges if e["conservation"]["balanced"])
    stats = {
        "deck_tag": deck_tag,
        "n_tactics": len(tactics), "n_hyperedges": len(edges),
        "n_nodes": len(out_nodes),
        "n_balanced_conservation": balanced,
        "n_unbalanced_conservation": len(edges) - balanced,
        "n_restriction_edges": sum(1 for e in edges if e["constraints"]),
        "n_multi_source_edges": sum(1 for e in edges if e["n_sources"] > 1),
        "n_win_source_edges": sum(1 for e in edges
                                  if e["n_win_sources"] > 0),
        "n_fail_only_edges": sum(1 for e in edges
                                 if e["n_fail_sources"] > 0 and
                                 e["n_win_sources"] == 0),
        "avg_inputs": round(sum(len(e["inputs"]) + len(e["consumes"])
                                for e in edges) / len(edges), 3)
        if edges else 0,
        "avg_outputs": round(sum(len(e["outputs"]) for e in edges) /
                             len(edges), 3) if edges else 0,
        "top_nodes": out_nodes[:15],
    }
    return {
        "deck_tag": deck_tag, "stats": stats,
        "nodes": out_nodes, "edges": edges, "tactics": tactics,
    }
