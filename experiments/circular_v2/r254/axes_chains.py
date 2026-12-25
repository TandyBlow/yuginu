"""Chain and search-entry axis builders."""
from collections import defaultdict

from . import model as M, paths as P
from .axes_common import (_aid, _union_outputs, _ext_inputs,
                          _locks, _narrow_filter, _narrow_supply)

def _chain_axes(graph, profiles, main_cids, extra_cids):
    groups = {}
    rel_types = ("special_summon_deck", "special_summon_extra",
                 "special_summon_grave", "special_summon_hand", "revive",
                 "search", "send_to_grave")
    for r in graph["relations"]:
        if r["type"] not in rel_types:
            continue
        p, t = r["provider"], r["consumer"]
        if p == t or p not in main_cids:
            continue
        pp, pt = profiles[p], profiles[t]
        cond = [o for o in pp["output_rows"] if o["conditional"]
                and o["tag"] in ("deck_summon", "special_summon", "field_body",
                                 "search", "grave_setup", "extra_summon")]
        if not cond or not _narrow_supply(pp, r["via_effect"]):
            continue
        if r["type"] == "search":
            ok_t = bool(pt["flags"].get("self_special")
                        or pt["flags"].get("deck_summoner")
                        or pt["flags"].get("searcher"))
        elif r["type"] == "send_to_grave":
            ok_t = bool(pt["flags"].get("self_special") or any(
                tag in ("sent_to_grave", "banished")
                for e in pt["effects"] for tag in e.get("conditions") or ()))
        else:
            ok_t = bool(pt["outputs"]["realized"]
                        or pt["outputs"]["conditional"]
                        or pt["flags"].get("self_special"))
        if not ok_t:
            continue
        key = (p, r["via_effect"], r["type"])
        g = groups.setdefault(key, {"targets": [], "rels": [], "cond": []})
        if t not in g["targets"]:
            g["targets"].append(t)
        g["rels"].append(r)
        g["cond"].extend(x for o in cond for x in o["conditions"])
    axes = []
    for (p, eid, rtype), g in sorted(groups.items()):
        targets = sorted(g["targets"])
        cards = tuple(sorted({p} | set(targets)))
        pp = profiles[p]
        cond_tags = sorted(set(g["cond"]))
        outs = _union_outputs(profiles, cards)
        tid = "tac_" + P.canonical_sha({"k": "chain", "p": p, "e": eid,
                                        "t": targets, "r": rtype})[:12]
        steps = [{"op": "supply_relation", "type": rtype, "provider": p,
                  "consumer": r["consumer"], "via_effect": eid}
                 for r in g["rels"]]
        tactic = M.tactic_record(
            tid, cards, steps, {}, [t for t in targets if t in extra_cids],
            outs, external_inputs=_ext_inputs(profiles, cards),
            conditions=cond_tags, locks=_locks(profiles, cards),
            source="graph_chain", status="candidate_graph",
            meta={"relation_type": rtype, "targets": targets})
        roles = {str(p): "enabler"}
        roles.update({str(t): "payoff" for t in targets})
        axes.append(M.axis_record(
            _aid("chain", cards, "%s:%s:%s" % (p, eid, rtype)), cards,
            [tactic], _ext_inputs(profiles, cards), outs,
            _locks(profiles, cards), roles=roles,
            meta={"kind": "conditional_chain", "relation_type": rtype,
                  "enabler": p, "targets": targets, "via_effect": eid,
                  "relations": g["rels"], "enabler_conditions": cond_tags,
                  "enabler_realized_outputs": pp["outputs"]["realized"],
                  "payoff_outputs": {str(t): profiles[t]["outputs"]
                                     for t in targets},
                  "external_trigger_required": any(
                      x in ("external_trigger", "opp_monster_effect_on_field",
                            "opp_add_to_hand_except_draw", "window:chain")
                      for x in cond_tags)}))
    return axes


def _search_entry_axes(graph, profiles, main_cids):
    groups = {}
    for r in graph["relations"]:
        if r["type"] != "search":
            continue
        p, t = r["provider"], r["consumer"]
        if p == t or p not in main_cids:
            continue
        pp, pt = profiles[p], profiles[t]
        if not _narrow_supply(pp, r["via_effect"]):
            continue
        cond_eids = {o["eid"] for o in pp["output_rows"] if o["conditional"]}
        if r["via_effect"] in cond_eids:
            continue
        ok_t = bool(pt["flags"].get("self_special")
                    or pt["flags"].get("deck_summoner")
                    or pt["flags"].get("searcher"))
        if not ok_t:
            continue
        key = (p, r["via_effect"])
        g = groups.setdefault(key, {"targets": [], "rels": []})
        if t not in g["targets"]:
            g["targets"].append(t)
        g["rels"].append(r)
    axes = []
    for (p, eid), g in sorted(groups.items()):
        targets = sorted(g["targets"])
        cards = tuple(sorted({p} | set(targets)))
        outs = _union_outputs(profiles, targets)
        tid = "tac_" + P.canonical_sha({"k": "search_entry", "p": p,
                                        "e": eid, "t": targets})[:12]
        steps = [{"op": "search_relation", "provider": p,
                  "consumer": r["consumer"], "via_effect": eid}
                 for r in g["rels"]]
        tactic = M.tactic_record(
            tid, cards, steps, {}, [], outs,
            external_inputs=_ext_inputs(profiles, cards),
            conditions=[], locks=_locks(profiles, cards),
            source="graph_search_entry", status="candidate_graph",
            meta={"targets": targets})
        roles = {str(p): "searcher"}
        roles.update({str(t): "search_target_starter" for t in targets})
        axes.append(M.axis_record(
            _aid("search_entry", cards, "%s:%s" % (p, eid)), cards,
            [tactic], _ext_inputs(profiles, cards), outs,
            _locks(profiles, cards), roles=roles,
            meta={"kind": "search_entry_chain", "searcher": p,
                  "targets": targets, "via_effect": eid,
                  "relations": g["rels"],
                  "searcher_outputs": profiles[p]["outputs"],
                  "target_outputs": {str(t): profiles[t]["outputs"]
                                     for t in targets}}))
    return axes
