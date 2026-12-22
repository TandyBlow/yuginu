"""Abstract Link-summon operators with link-rating and material validation."""
import itertools

from .core import TYPE_LINK, decode_level
from .filters import card_matches_filter
from .state import (add_grave, can_extra_summon, clone, field_entries_for,
                    place_field)


def _db(facts, code):
    return (facts.get(int(code)) or {}).get("db")


def _filter_ok(db, filter_entry, target_db, entry=None):
    if not filter_entry:
        return True
    filt = filter_entry.get("filter") if isinstance(filter_entry, dict) else filter_entry
    if not filt:
        return True
    if entry is not None and db is not None:
        db = dict(db)
        db["normal_summoned"] = bool(entry.get("normal_summoned"))
    return card_matches_filter(db, filt, actor_db=target_db)


def _link_contributions(vs, rating, facts):
    options = []
    for v in vs:
        db = _db(facts, v["code"]) or {}
        if int(db.get("type", 0)) & TYPE_LINK:
            r = max(1, decode_level(db))
            options.append(list(range(1, min(r, rating) + 1)))
        else:
            options.append([1])

    def rec(i, left, acc):
        if i == len(options):
            if left == 0:
                yield list(acc)
            return
        for c in options[i]:
            if c <= left:
                acc.append(c)
                yield from rec(i + 1, left - c, acc)
                acc.pop()
    yield from rec(0, rating, [])


def link_combos(state, facts, target_code, fact, proc, tdb, rating):
    min_m = max(1, int(proc.get("min_materials") or 1))
    max_m = proc.get("max_materials")
    max_m = int(max_m) if max_m is not None else rating
    max_m = max(min_m, min(max_m, rating + 2, 7))
    filt = proc.get("material_filter")
    cands = [(seq, v) for seq, v in field_entries_for(state)
             if _filter_ok(_db(facts, v["code"]), filt, tdb, entry=v)]
    if len(cands) < min_m:
        return
    for size in range(min_m, min(len(cands), max_m) + 1):
        for combo in itertools.combinations(cands, size):
            vs = [v for _s, v in combo]
            if proc.get("distinct_link_attributes"):
                attrs = [int((_db(facts, v["code"]) or {}).get("attribute", 0))
                         for v in vs]
                if len(set(attrs)) != len(attrs):
                    continue
            contribs = next(_link_contributions(vs, rating, facts), None)
            if contribs is None:
                continue
            if not can_extra_summon(state, facts, target_code):
                continue
            ns = clone(state)
            if ns["extra"][target_code] <= 0:
                continue
            ns["extra"][target_code] -= 1
            if ns["extra"][target_code] == 0:
                del ns["extra"][target_code]
            mats = []
            for seq, v in combo:
                mat = ns["field"].pop(seq)
                add_grave(ns, mat["code"])
                mats.append(mat["code"])
            zone = place_field(ns, target_code, rating, link=True,
                               allow_emz=True, has_level=False)
            if zone is None:
                continue
            ns["be_material"] = state["be_material"] | set(mats)
            step = {"op": "link", "target": target_code,
                    "materials": sorted(mats), "zone": zone,
                    "link_contributions": contribs}
            if proc.get("unknown"):
                step["approx"] = list(proc["unknown"])
            yield ns, step
