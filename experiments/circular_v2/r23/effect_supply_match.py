"""Supply op dedupe, alt grouping and exists matching."""
from . import effect_util as U
from .effect_supply_scope import _empty_filter


def _filter_key(op):
    f = (op.get("target") or {}).get("filter") or {}
    return U.filter_sig(f)


def _exists_for(meta, zones, filt, owner, roles=("target", "target_select",
                                                 None, "condition")):
    best, score = None, -1
    fk = U.filter_sig(filt)
    zs = set(zones or ())
    for ex in meta["exists"]:
        if ex.get("_used"):
            continue
        if ex["role"] not in roles and ex["role"] != "cost":
            continue
        s = 0
        ez = set(ex["zone"] or ())
        if zs and ez and (zs & ez):
            s += 3
        if fk and U.filter_sig(ex["filter"]) == fk:
            s += 4
        elif not fk and not U.filter_empty(ex["filter"]):
            s += 1
        if ex["role"] in ("target", "target_select"):
            s += 2
        if ex["role"] == "cost" and "cost" in roles:
            s += 1
        if ex["owner"] == owner:
            s += 1
        if s > score:
            best, score = ex, s
    return best if score > 0 else None


def _dedupe_ops(ops):
    out = []
    has_search = any(o.get("op") == "search" for o in ops)
    has_token = any(o.get("op") == "create_token" for o in ops)
    for o in ops:
        name = o.get("op")
        if name == "to_hand" and has_search:
            sf = (o.get("target") or {}).get("filter") or {}
            same = any(oo.get("op") == "search" and
                       ((oo.get("target") or {}).get("filter") or {}) == sf
                       for oo in ops)
            if same:
                continue
        if name == "special_summon" and has_token:
            f = (o.get("target") or {}).get("filter") or {}
            call = (o.get("target") or {}).get("call") or ""
            if not f and call in ("SpecialSummonStep", "SpecialSummonComplete",
                                  "SpecialSummon"):
                continue
        if any(x.get("op") == name and _filter_key(x) == _filter_key(o)
               and x.get("span") == o.get("span") for x in out):
            continue
        out.append(o)
    return out


def _alt_group(ident, eff, ops):
    desc = ident.get("desc") or ""
    if len(ops) <= 1:
        return None
    if any(w in desc for w in ("选择1个", "选1个", "其中1个", "以下效果",
                               "●", "或者")) or "或" in desc:
        return "alt:%s" % eff.get("effect_id")
    return None
