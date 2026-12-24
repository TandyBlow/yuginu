"""Demand dedupe/merge and supply-source matching helpers."""
from . import effect_util as U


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
