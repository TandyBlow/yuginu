"""Cross-series candidate builders over graph and profiles."""
from collections import defaultdict

from .axes_common import _narrow_filter

GENERIC_TAGS = ("search", "special_summon", "negate", "removal",
                "field_body", "draw")
CHAIN_TYPES = ("search", "special_summon_deck", "special_summon_extra",
               "special_summon_grave", "special_summon_hand", "revive",
               "send_to_grave", "to_hand", "recover", "recycle",
               "place_field", "set")

def _series(profiles):
    return {c: set(int(s) for s in (profiles[c].get("setcodes") or ())
                   if int(s) != 0) for c in profiles}


def _same_series(s, a, b):
    return bool(s[a] & s[b])


def _narrow(flt):
    return _narrow_filter(flt)


def _rel_candidates(graph, profiles, series):
    out = []
    for r in graph["relations"]:
        if r["type"] == "lock_conflict":
            continue
        p, c = r["provider"], r["consumer"]
        if p == c or _same_series(series, p, c):
            continue
        pp, cp = profiles[p], profiles[c]
        if not (pp["outputs"]["realized"] or pp["outputs"]["conditional"]):
            continue
        if not (cp["outputs"]["realized"] or cp["outputs"]["conditional"]):
            continue
        narrow = any(s["eid"] == r["via_effect"] and _narrow(s["filter"])
                     for s in pp.get("supplies") or ())
        flags = []
        if not series[p]:
            flags.append("provider_generic_no_setcode")
        if not narrow and r["type"] not in ("reveal_condition", "pay_cost"):
            flags.append("filter_not_narrow")
        if r["type"] in ("reveal_condition", "pay_cost", "demand_identity",
                         "target_demand"):
            flags.append("identity_or_cost_dependency")
        out.append({
            "kind": "2-card", "path": "A_resource_supply_demand",
            "provider": p, "consumer": c, "relation": r["type"],
            "via_effect": r["via_effect"], "from_zone": r["from_zone"],
            "to_zone": r["to_zone"], "cards": sorted({p, c}),
            "provider_outputs": pp["outputs"],
            "consumer_outputs": cp["outputs"],
            "provider_setcodes": sorted(series[p]),
            "consumer_setcodes": sorted(series[c]),
            "flags": flags,
            "generic_staple": "provider_generic_no_setcode" in flags,
        })
    return out


def _chain_candidates(graph, profiles, series, max_n=200):
    adj = defaultdict(list)
    for r in graph["relations"]:
        if r["type"] not in CHAIN_TYPES:
            continue
        adj[r["provider"]].append(r)
    out, seen = [], set()
    for p, rs in adj.items():
        for r1 in rs:
            x = r1["consumer"]
            if x == p or _same_series(series, p, x):
                continue
            for r2 in adj.get(x, ()):
                z = r2["consumer"]
                if z in (p, x):
                    continue
                if _same_series(series, x, z) and _same_series(series, p, z):
                    continue
                cards = tuple(sorted({p, x, z}))
                key = ("chain", cards, r1["type"], r2["type"])
                if key in seen:
                    continue
                seen.add(key)
                if not (profiles[z]["outputs"]["realized"]
                        or profiles[z]["outputs"]["conditional"]):
                    continue
                flags = []
                if not series[p] or not series[x]:
                    flags.append("generic_member")
                if r1["type"] in ("reveal_condition", "pay_cost") or \
                        r2["type"] in ("reveal_condition", "pay_cost"):
                    flags.append("identity_or_cost_dependency")
                out.append({
                    "kind": "3-card", "path": "A_resource_chain",
                    "cards": list(cards),
                    "relations": [
                        {"provider": p, "consumer": x,
                         "type": r1["type"], "via": r1["via_effect"]},
                        {"provider": x, "consumer": z,
                         "type": r2["type"], "via": r2["via_effect"]}],
                    "outputs": profiles[z]["outputs"],
                    "setcodes": {str(c): sorted(series[c]) for c in cards},
                    "flags": flags, "generic_staple": False})
                if len(out) >= max_n:
                    return out
    return out


def _hyper_candidates(graph, profiles, series, max_n=120):
    out = []
    for h in graph["hyperedges"]:
        if h["kind"] != "extra_material":
            continue
        req = h.get("requirement") or {}
        if not req.get("legal"):
            continue
        t = h["target"]
        combos = req.get("combinations") or []
        cross = []
        for cb in combos:
            sc = [series.get(int(c), set()) for c in cb]
            distinct = 0
            seen = []
            for s in sc:
                if s and s not in seen:
                    seen.append(s)
                    distinct += 1
            if distinct >= 2 or (distinct >= 1 and not series.get(t)):
                cross.append(cb)
        if not cross:
            continue
        cb = cross[0]
        cards = sorted(set(int(c) for c in cb) | {int(t)})
        flags = []
        if not series.get(t):
            flags.append("target_generic_no_setcode")
        if all(not series.get(int(c)) for c in cb):
            flags.append("materials_generic")
        out.append({
            "kind": f"{len(cards)}-card", "path": "A_hyperedge_materials",
            "cards": cards, "materials": [int(c) for c in cb],
            "target": int(t), "procedure": req.get("procedure"),
            "count": req.get("count"), "level": req.get("level"),
            "n_legal_combinations": len(combos),
            "n_cross_series_combinations": len(cross),
            "setcodes": {str(c): sorted(series.get(int(c), set()))
                         for c in cards},
            "target_outputs": profiles[int(t)]["outputs"],
            "flags": flags,
            "generic_staple": "target_generic_no_setcode" in flags})
        if len(out) >= max_n:
            break
    return out


def _path_b(profiles, series, pool_cids):
    """Capability-backwards: cards by generic output tag, cross-series pairs."""
    by_tag = defaultdict(list)
    for c in pool_cids:
        for tag in (profiles[c]["outputs"]["realized"]
                    + profiles[c]["outputs"]["conditional"]):
            if tag in GENERIC_TAGS:
                by_tag[tag].append(c)
    return {tag: {"n_providers": len(cs),
                  "providers": cs[:40],
                  "cross_series_pairs_possible": sum(
                      1 for i, a in enumerate(cs) for b in cs[i + 1:]
                      if not _same_series(series, a, b))}
            for tag, cs in sorted(by_tag.items())}


def _dedupe(cands):
    seen, out = set(), []
    for c in cands:
        key = (c["kind"], tuple(c["cards"]), c.get("target"),
               c.get("relation"), tuple(
                   (r["provider"], r["consumer"], r["type"])
                   for r in c.get("relations") or ()))
        if key in seen:
            continue
        seen.add(key)
        out.append(c)
    return out
