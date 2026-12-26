"""Recursive resource-demand derivation and pool provider queries."""
import json

from experiments.circular_v2.r251 import cards as C

from . import extra as EX, forward_moves as FM, semantics as SM


def _fkey(flt):
    return json.dumps(flt or {}, sort_keys=True, ensure_ascii=False)


def provider_summary(pool, cid):
    f = pool.feat(cid)
    ops, zones, triggers = set(), set(), set()
    for a in f["actions"]:
        for m in a["moves"] or ():
            ops.add(m["op"])
        if a.get("fusion"):
            ops.add("fusion")
        for z in a.get("zones") or ():
            zones.add(str(z).upper())
        if a.get("tkind"):
            triggers.add(str(a["tkind"]))
    return {
        "cid": int(cid), "name": f["name"],
        "main": cid in pool.main_set, "extra": cid in pool.extra_set,
        "setcodes": f["setcodes"], "level": f["level"],
        "normal_summonable": bool(f["normal_summonable"]),
        "hand_actions": bool(f["hand_actions"]),
        "gy_actions": bool(f["gy_actions"]),
        "hand_self_special": bool(f["hand_self_special"]),
        "n_actions": len(f["actions"]),
        "ops": sorted(ops), "zones": sorted(zones),
        "triggers": sorted(triggers),
    }


def query_providers(pool, flt, zone):
    zn = str(zone or "DECK").upper()
    if zn in ("DECK",):
        base = pool.main
    elif zn in ("EXTRA", "EDECK"):
        base = pool.extra
    else:
        base = list(pool.main) + list(pool.extra)
    return [c for c in base if pool.matches(c, flt or {})]

from .providers_demands import _fusion_material_demands, action_demands


def _select_expand(pool, provs, limit=6):
    rows = []
    for p in provs:
        s = provider_summary(pool, p)
        score = len(s["ops"])
        if s["hand_actions"]:
            score += 2
        if s["gy_actions"]:
            score += 2
        rows.append((score, s, p))
    rows.sort(key=lambda x: (-x[0], x[2]))
    return [p for score, s, p in rows[:limit] if score > 0]


def derive_demands(pool, root_cid, max_depth=2, expand_limit=6, node_cap=90):
    nodes = []
    edges = []
    expanded_cards = []
    card_demands = {}
    queue = [(int(root_cid), 0)]
    seen_cards = set()
    while queue and len(nodes) < node_cap:
        cid, depth = queue.pop(0)
        if cid in seen_cards or depth > max_depth:
            continue
        seen_cards.add(cid)
        expanded_cards.append({"cid": cid, "depth": depth,
                               "name": SM.brief(cid)["name"]})
        for act in pool.actions(cid):
            for d in action_demands(pool, cid, act):
                if len(nodes) >= node_cap:
                    break
                flt = d.get("filter") or {}
                nid = "d%d" % len(nodes)
                provs = query_providers(pool, flt, d.get("zones", ["DECK"])[0]
                                        if d.get("zones") else "DECK")
                summ = [provider_summary(pool, p) for p in provs[:40]]
                node = {
                    "id": nid, "source_cid": cid,
                    "source_name": SM.brief(cid)["name"],
                    "source_eid": d.get("eid"), "role": d["role"],
                    "zones": d.get("zones"), "filter": flt,
                    "filter_desc": SM.describe_filter(flt),
                    "count": d.get("count", 1),
                    "for_extra": d.get("for_extra"),
                    "codes": d.get("codes") or [],
                    "n_providers": len(provs),
                    "providers": summ,
                    "depth": depth,
                }
                nodes.append(node)
                for s in summ:
                    edges.append({"demand": nid, "cid": s["cid"],
                                  "name": s["name"],
                                  "hand_actions": s["hand_actions"],
                                  "gy_actions": s["gy_actions"],
                                  "ops": s["ops"]})
                if depth < max_depth and flt:
                    for p in _select_expand(pool, provs, expand_limit):
                        if p not in seen_cards:
                            queue.append((p, depth + 1))
    return {"root": int(root_cid), "root_name": SM.brief(root_cid)["name"],
            "max_depth": max_depth, "node_cap": node_cap,
            "expanded_cards": expanded_cards,
            "n_nodes": len(nodes), "n_edges": len(edges),
            "nodes": nodes}


def summarize_demands(doc):
    by_role = {}
    for n in doc["nodes"]:
        r = n["role"]
        by_role.setdefault(r, {"n_nodes": 0, "n_providers_sum": 0})
        by_role[r]["n_nodes"] += 1
        by_role[r]["n_providers_sum"] += n["n_providers"]
    return {"root": doc["root"], "root_name": doc["root_name"],
            "n_nodes": doc["n_nodes"], "n_edges": doc["n_edges"],
            "expanded_cards": len(doc["expanded_cards"]),
            "by_role": by_role}
