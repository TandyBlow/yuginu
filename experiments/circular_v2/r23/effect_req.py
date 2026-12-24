"""Normalize R12 requirements/costs into R23 demand records."""
from . import effect_util as U

_CHAIN_KINDS = {"chain_check", "chain_info"}
_BENIGN_KINDS = {"phase", "trap_ready", "self_location", "event", "event_any"}


def classify_requirements(eff):
    out = {"exists": [], "cost_atoms": [], "numeric": [], "phase": [],
           "trap_ready": False, "events": [], "self_locs": [], "other": [],
           "unmodeled": [], "location_count": []}
    for i, r in enumerate(eff.get("requirements") or ()):
        k = r.get("kind")
        if k == "exists_card":
            out["exists"].append({
                "i": i, "zone": U.zones_from(r.get("locations")),
                "owner": U.norm_owner(r.get("owner"), "any"),
                "filter": r.get("filter") or {},
                "min_count": int(r.get("min_count") or 1),
                "role": r.get("role") or "condition",
                "call": r.get("call"), "count_check": bool(r.get("count_check")),
                "self_card": bool(r.get("self_card")),
                "negated": bool(r.get("negated")),
                "span": r.get("span"), "raw": r,
            })
        elif k == "cost":
            out["cost_atoms"].append({"cost": r.get("cost"),
                                      "target": r.get("target") or [],
                                      "span": r.get("span"), "raw": r})
        elif k == "numeric_check":
            out["numeric"].append(r.get("params") or r)
        elif k == "location_count":
            out["location_count"].append(r)
        elif k == "phase":
            out["phase"].append(r)
        elif k == "trap_ready":
            out["trap_ready"] = True
        elif k in ("event", "event_any"):
            out["events"].append(r)
        elif k == "self_location":
            out["self_locs"].extend(r.get("locations") or [])
        elif k in _CHAIN_KINDS:
            out["other"].append({"kind": "requires_chain", "source": k,
                                 "span": r.get("span")})
        elif k in _BENIGN_KINDS:
            continue
        else:
            out["other"].append({"kind": k, "span": r.get("span"),
                                 "role": r.get("role"),
                                 "params": r.get("params") or r.get("values")})
    return out


def _owner_of_count(param):
    arg = str((param.get("args") or [""])[0])
    if "opponent" in arg or "1-tp" in arg:
        return "opp"
    return "self"


def _numeric_demand(param, unmodeled):
    call = str(param.get("call") or "")
    op = param.get("op")
    val = param.get("value")
    args = param.get("args") or []
    if call.endswith("GetFieldGroupCount"):
        owner = _owner_of_count(param)
        locs = U.zones_from([str(a) for a in args[1:2]
                             if isinstance(a, str)]) or ["mzone"]
        if op == "==" and val == 0:
            return {"kind": "field_empty", "owner": owner, "zones": locs}
        if op == ">" and val == 0:
            return {"kind": "field_nonempty", "owner": owner, "zones": locs}
    if call.endswith("GetLocationCount") and op == ">" and val == 0:
        return {"kind": "free_mzone", "owner": _owner_of_count(param)}
    unmodeled.append({"kind": "numeric_check", "call": call, "op": op,
                      "value": val, "args": args})
    return None


def _default_dest(cost):
    return {"send_to_grave": "grave", "discard": "grave", "release": "grave",
            "banish": "removed", "return_to_deck": "deck",
            "return_to_hand": "hand"}.get(cost, "grave")


def _default_zone(cost):
    return {"discard": ["hand"], "release": ["mzone"],
            "send_to_grave": ["deck", "hand", "mzone"],
            "banish": ["hand", "mzone", "grave", "deck"],
            "return_to_deck": ["hand", "mzone"]}.get(cost, ["hand", "mzone"])


def _cost_alternative(cost, ex):
    if cost in ("banish",):
        z = [x for x in (ex["zone"] or ["grave"]) if x in ("grave", "removed")]
        return {"kind": "consume_zone", "zones": z or ["grave"],
                "owner": ex["owner"], "filter": ex["filter"],
                "min_count": max(1, ex["min_count"]), "to": "removed",
                "cost": cost, "span": ex["span"], "source": "cost_alt"}
    if cost in ("send_to_grave", "discard"):
        z = ["hand"] if "hand" in (ex["zone"] or []) else (ex["zone"] or ["hand"])
        return {"kind": "consume_zone", "zones": z, "owner": ex["owner"],
                "filter": ex["filter"], "min_count": max(1, ex["min_count"]),
                "to": _default_dest(cost), "cost": cost, "span": ex["span"],
                "source": "cost_alt"}
    if cost == "release":
        return {"kind": "consume_zone", "zones": ["mzone"], "owner": "self",
                "filter": ex["filter"], "min_count": max(1, ex["min_count"]),
                "to": "grave", "cost": cost, "span": ex["span"],
                "source": "cost_alt"}
    return {"kind": "consume_zone", "zones": _default_zone(cost),
            "owner": ex["owner"], "filter": ex["filter"],
            "min_count": max(1, ex["min_count"]),
            "to": _default_dest(cost), "cost": cost, "span": ex["span"],
            "source": "cost_alt"}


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


def _dedupe_cost_atoms(atoms):
    seen, out = set(), []
    for a in atoms or ():
        k = (a.get("cost"), str(a.get("target")))
        if k not in seen:
            seen.add(k); out.append(a)
    return out


def _demand_key(d):
    return (d.get("kind"), d.get("owner"),
            tuple(sorted(d.get("zones") or ())),
            U.filter_sig(d.get("filter")), d.get("min_count"),
            d.get("cost"))


def _merge_demands(demands):
    out = []
    for d in demands:
        if d["kind"] in ("target_zone", "have_zone", "consume_zone"):
            merged = False
            for x in out:
                if x.get("kind") != d["kind"] or x is d:
                    continue
                if x.get("consume") != d.get("consume") or \
                        U.filter_sig(x.get("filter")) != \
                        U.filter_sig(d.get("filter")) or \
                        sorted(x.get("zones") or []) != sorted(d.get("zones")
                                                               or []) or \
                        x.get("min_count") != d.get("min_count"):
                    continue
                owners = {x.get("owner"), d.get("owner")}
                if owners == {"self", "opp"} or "any" in owners:
                    x["owner"] = "any"
                    merged = True
                    break
            if merged:
                continue
        key = _demand_key(d)
        if any(_demand_key(x) == key for x in out):
            continue
        out.append(d)
    return out


def _supply_sources(supplies):
    out = []
    for s in supplies or ():
        if s.get("kind") in ("search", "summon", "send_to_grave",
                             "to_hand", "destroy", "banish", "set",
                             "place_field", "to_deck", "release", "equip"):
            out.append(s)
    return out


def _overlap(a, b):
    a, b = set(a or ()), set(b or ())
    return bool(a & b) if a and b else True


def _matches_supply_source(zone, f, supply_sources):
    for s in supply_sources:
        if not _overlap(zone, s.get("zones")):
            continue
        sf = s.get("filter") or {}
        if U.filter_empty(sf):
            if U.filter_empty(f):
                return True
            continue
        for k in ("setcards", "codes", "type_groups", "race_groups",
                  "attr_groups"):
            if f.get(k) and sf.get(k) and str(f[k]) == str(sf[k]):
                return True
        if U.filter_empty(f):
            return True
    return False
