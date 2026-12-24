"""Helper predicates for R23 role scanning."""
from . import identity as ID


def _specific_part(part):
    f = part.get("filter") or {}
    keys = ("setcards", "codes", "race_groups", "attr_groups", "level_min",
            "level_max", "level_eq", "rank_min", "rank_max", "rank_eq",
            "link_min", "link_max", "link_eq", "attack_min", "attack_max",
            "attack_eq", "defense_min", "defense_max", "defense_eq")
    if any(f.get(k) not in (None, [], False) for k in keys):
        return True
    for g in f.get("type_groups") or ():
        mask = int(g.get("mask") or 0)
        if mask & ~1:
            return True
    return False


def _supplies_brief(eff):
    out = []
    for s in eff.get("supplies") or ():
        item = {"kind": s.get("kind")}
        if s.get("type"):
            item["type"] = s.get("type")
        if s.get("count") not in (None, 1):
            item["count"] = s.get("count")
        if s.get("filter") and not MAT_empty(s["filter"]):
            item["filter"] = s["filter"]
        out.append(item)
    return out


def MAT_empty(f):
    from . import effect_util as U
    return U.filter_empty(f)


def _demands_brief(eff):
    out = []
    for d in eff.get("demands") or ():
        item = {"kind": d.get("kind")}
        for k in ("zones", "owner", "min_count", "cost", "to"):
            if d.get(k) not in (None, [], 1):
                item[k] = d.get(k)
        if d.get("filter") and not MAT_empty(d["filter"]):
            item["filter"] = d["filter"]
        if d.get("alternatives"):
            item["alternatives"] = [{"kind": a.get("kind"),
                                     "zones": a.get("zones"),
                                     "filter": a.get("filter")}
                                    for a in d["alternatives"]]
        out.append(item)
    return out


def _hand_cost_filter(eff):
    for d in eff.get("demands") or ():
        if d.get("kind") == "consume_zone" and "hand" in (d.get("zones")
                                                          or []):
            return d.get("filter") or {}
        if d.get("kind") == "have_zone" and "hand" in (d.get("zones") or [])                 and not MAT_empty(d.get("filter") or {}):
            return d.get("filter") or {}
        if d.get("kind") == "cost_any":
            for a in d.get("alternatives") or ():
                if a.get("kind") == "consume_zone" and                         "hand" in (a.get("zones") or []):
                    return a.get("filter") or {}
    return None
