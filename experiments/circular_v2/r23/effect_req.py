"""Normalize R12 requirements/costs into R23 demand records."""
from . import effect_util as U
from . import identity as ID
from .effect_req_pre import (classify_requirements, _owner_of_count,
                             _numeric_demand, _default_dest, _default_zone,
                             _cost_alternative)
from .effect_req_post import (_dedupe_cost_atoms, _demand_key, _merge_demands,
                              _supply_sources, _overlap,
                              _matches_supply_source)


def build_demands(ident, eff, meta, used_exists, supplies):
    demands, unmodeled, conditions = [], [], []
    desc = ident.get("desc") or ""
    flags = ident.get("flags") or {}
    exists = meta["exists"]
    used = set(used_exists or ())
    cost_exists = [ex for ex in exists if ex["role"] == "cost"]
    cost_atoms = _dedupe_cost_atoms(meta["cost_atoms"])
    other_word = any(w in desc for w in ("其他的", "其他自己", "其他怪兽",
                                         "其他卡", "除此以外", "这张卡以外"))
    # multi-cost single exists => alternative cost branches (e.g. 照魔师)
    if len(cost_atoms) > 1 and len(cost_exists) == 1 and \
            "IsAbleToRemove" in (cost_exists[0]["filter"] or {}).get(
                "abilities", []):
        ex = cost_exists[0]
        alts = []
        for ca in cost_atoms:
            c = ca["cost"]
            if c == "pay_lp":
                alts.append({"kind": "pay_lp", "value": U.text_lp_cost(desc)})
            elif c in ("banish_self", "send_self_to_grave"):
                alts.append({"kind": "consume_self",
                             "to": "removed" if c == "banish_self" else "grave"})
            else:
                a = _cost_alternative(c, ex)
                if c in ("discard", "send_to_grave") and (
                        "手卡" in desc or "手牌" in desc):
                    a["filter"] = {}
                if c == "banish" and (
                        "把墓地的这张卡除外" in desc or
                        "墓地的这张卡除外" in desc):
                    a["zones"] = ["grave"]
                    a["filter"] = dict(ex["filter"] or {})
                    a["filter"]["codes"] = [ident["code"]]
                if a not in alts:
                    alts.append(a)
        if alts:
            demands.append({"kind": "cost_any", "alternatives": alts})
            used.add(ex["i"])
            cost_atoms = []
    for ca in cost_atoms:
        cost = ca["cost"]
        if cost == "pay_lp":
            demands.append({"kind": "pay_lp", "value": U.text_lp_cost(desc),
                            "optional": False})
            continue
        if cost in ("banish_self", "send_self_to_grave"):
            demands.append({"kind": "consume_self",
                            "to": "removed" if cost == "banish_self" else "grave"})
            continue
        if cost == "release" and ("把这张卡解放" in desc or
                                  "这张卡解放" in desc):
            demands.append({"kind": "consume_self", "to": "grave"})
            continue
        cand = None
        for ex in exists:
            if ex["i"] in used or ex["role"] != "cost":
                continue
            z = set(ex["zone"])
            if cost == "discard" and "hand" in z:
                cand = ex; break
            if cost == "release" and "mzone" in z:
                cand = ex; break
            if cost in ("send_to_grave", "banish") and (
                    z & {"deck", "hand", "mzone", "grave", "extra"}):
                cand = ex; break
            if cost == "return_to_deck" and (z & {"hand", "mzone"}):
                cand = ex; break
        if cand is not None:
            used.add(cand["i"])
            demands.append({
                "kind": "consume_zone",
                "zones": cand["zone"] or _default_zone(cost),
                "owner": cand["owner"], "filter": cand["filter"],
                "min_count": max(1, cand["min_count"]),
                "to": _default_dest(cost), "cost": cost,
                "span": cand["span"], "source": "cost_atom+exists_card",
                "exclude_self": other_word})
        else:
            demands.append({
                "kind": "consume_zone",
                "zones": _default_zone(cost), "owner": "self",
                "filter": {}, "min_count": 1, "to": _default_dest(cost),
                "cost": cost, "span": ca["span"],
                "source": "cost_atom_default", "exclude_self": other_word})
    for ex in exists:
        if ex["i"] in used:
            continue
        if ex["role"] == "cost":
            used.add(ex["i"])
            demands.append({
                "kind": "have_zone", "zones": ex["zone"] or ["hand"],
                "owner": ex["owner"], "filter": ex["filter"],
                "min_count": max(1, ex["min_count"]), "consume": False,
                "condition": "reveal_or_requirement", "span": ex["span"]})
    seen_num = set()
    for p in meta["numeric"]:
        d = _numeric_demand(p, unmodeled)
        if d:
            key = (d["kind"], d.get("owner"), tuple(d.get("zones") or ()))
            if key not in seen_num:
                seen_num.add(key); demands.append(d)
    for lc in meta["location_count"]:
        locs = U.zones_from((lc.get("params") or {}).get("locations")
                            or lc.get("locations") or [])
        if "mzone" in locs:
            if ("free_mzone", "self", ()) not in seen_num:
                seen_num.add(("free_mzone", "self", ()))
                demands.append({"kind": "free_mzone", "owner": "self"})
        else:
            unmodeled.append({"kind": "location_count", "locations": locs})
    supply_sources = _supply_sources(supplies)
    for ex in exists:
        if ex["i"] in used:
            continue
        role = ex["role"]
        zone = ex["zone"] or (["mzone", "szone"] if role in
                              ("target", "target_select") else ["hand"])
        f = ex["filter"] or {}
        if ex["negated"]:
            if U.filter_empty(f) and "额外怪兽区域" in desc:
                demands.append({"kind": "absent_zone", "zones": ["emz"],
                                "owner": ex["owner"], "filter": f,
                                "span": ex["span"]})
            elif U.filter_empty(f) and "自己场上没有怪兽存在" in desc:
                demands.append({"kind": "field_empty", "owner": "self",
                                "zones": ["mzone", "emz"]})
            else:
                demands.append({"kind": "absent_zone", "zones": zone,
                                "owner": ex["owner"], "filter": f,
                                "span": ex["span"]})
            continue
        if ex["self_card"]:
            continue
        if ex["call"] in ("GetFieldGroupCount", "GetMatchingGroupCount") and \
                ex["count_check"]:
            if U.filter_empty(f) and not ex["raw"].get("min_count"):
                owner = ex["owner"] if ex["owner"] != "any" else "self"
                k = ("field_empty", owner, tuple(zone))
                if k not in seen_num:
                    seen_num.add(k)
                    demands.append({"kind": "field_empty", "owner": owner,
                                    "zones": zone})
                continue
        kind = "target_zone" if role in ("target", "target_select") else \
            "have_zone"
        req = {"kind": kind, "zones": zone, "owner": ex["owner"], "filter": f,
               "min_count": max(1, ex["min_count"]), "consume": False,
               "span": ex["span"], "call": ex["call"],
               "exclude_self": other_word}
        if U.filter_empty(f) and "从额外卡组特殊召唤的怪兽在场上存在" in desc:
            req["require_extra_origin"] = True
        demands.append(req)
    for p in meta["phase"]:
        phases = p.get("phases") or []
        if phases and not any("MAIN" in str(x) for x in phases):
            conditions.append({"kind": "phase_window", "phases": phases})
    if meta["trap_ready"] or (flags.get("trap") and eff.get("kind") in
                              ("activate", "quick")):
        demands.append({"kind": "trap_ready"})
    for o in meta["other"]:
        if o["kind"] == "requires_chain":
            conditions.append(o)
        elif o["kind"] == "player_affected":
            continue
        else:
            unmodeled.append(o)
    unmodeled.extend(meta["unmodeled"])
    demands = _merge_demands(demands)
    return {"demands": demands, "conditions": conditions,
            "unmodeled": unmodeled, "used_exists": used}
