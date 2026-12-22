"""Precondition extraction for auto-generated combo templates."""
from .template_replay import parse_label, state_has


def _find_loc(state, code):
    code = int(code)
    for loc in ("mzone", "szone", "grave", "hand", "deck", "removed"):
        if state_has(state, loc, code):
            return loc
    return None


def _effect_for(facts, code, desc_idx):
    fact = facts.get(int(code)) or {}
    if desc_idx is None:
        return None
    return (fact.get("desc_map") or {}).get(desc_idx)


def _preconditions(units, spec, facts):
    from collections import defaultdict
    pres = defaultdict(set)
    center_free = set()
    extra_req = set()
    need_normal = False
    szone_slot = False
    count_limits = []
    extra = {int(x) for x in spec.get("extra", ())}
    forbidden = {int(x) for x in spec.get("forbidden", ())}
    internal = set()
    for u in units:
        unit_codes = set()
        for ent in u["entries"]:
            info = parse_label(ent["label"])
            pref = info["prefix"]
            codes = {int(x) for x in (info.get("codes") or ())}
            if info.get("code"):
                codes.add(int(info["code"]))
            if pref in ("select", "select_sum"):
                if codes and codes <= forbidden:
                    unit_codes.update(codes)
                    continue
                for c, loc in zip(info.get("codes") or (),
                                  info.get("locations") or ()):
                    if int(c) not in internal:
                        pres[int(c)].add(loc)
            elif pref == "tribute":
                for c in info.get("tribute") or ():
                    if int(c) not in internal:
                        loc = _find_loc(u["before"], c)
                        if loc:
                            pres[int(c)].add(loc)
            elif pref == "place" and info.get("place"):
                _pl, loc, seq = info["place"]
                if loc == 4 and seq == 2:
                    center_free.add(2)
                if loc == 8:
                    szone_slot = True
            elif pref in ("activate", "chain", "yes"):
                actor = info.get("code")
                if actor:
                    if int(actor) not in internal:
                        loc = _find_loc(u["before"], actor)
                        if loc:
                            pres[int(actor)].add(loc)
                    eff = _effect_for(facts, actor, info.get("desc_idx"))
                    if eff is not None and eff.get("count_limit") is not None:
                        count_limits.append({
                            "code": int(actor), "effect_id": eff["id"],
                            "desc_idx": info.get("desc_idx"),
                            "count_limit": eff["count_limit"]})
            elif pref == "spsummon":
                actor = info.get("code")
                if actor:
                    if actor in extra:
                        extra_req.add(int(actor))
                        if int(actor) not in internal:
                            pres[int(actor)].add("extra")
                    else:
                        if int(actor) not in internal:
                            loc = _find_loc(u["before"], actor)
                            if loc:
                                pres[int(actor)].add(loc)
                        ss = (facts.get(int(actor)) or {}).get("self_special")
                        if ss and ss.get("center_only"):
                            center_free.add(2)
            elif pref == "summon":
                actor = info.get("code")
                if actor:
                    if int(actor) not in internal:
                        pres[int(actor)].add("hand")
                    need_normal = True
            unit_codes.update(codes)
        internal.update(unit_codes)
    presence = [{"code": c, "loc": loc}
                for c, locs in sorted(pres.items())
                for loc in sorted(locs)]
    return {
        "required_presence": presence,
        "center_zones_free": sorted(center_free),
        "required_extra": sorted(extra_req),
        "require_normal_free": need_normal,
        "require_szone_slot": szone_slot,
        "count_limits_used": count_limits,
    }
