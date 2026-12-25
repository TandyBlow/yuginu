"""Relation/hyperedge builders for the deck resource graph."""
from experiments.circular_v2.r251 import materials as MT
from experiments.circular_v2.r251 import procedures as PRC
from . import model as M, profile as PR, profile_rules as R

_ATTR_TOKEN = {"ATTRIBUTE_EARTH": "EARTH", "ATTRIBUTE_WATER": "WATER",
               "ATTRIBUTE_FIRE": "FIRE", "ATTRIBUTE_WIND": "WIND",
               "ATTRIBUTE_LIGHT": "LIGHT", "ATTRIBUTE_DARK": "DARK",
               "ATTRIBUTE_DIVINE": "DIVINE"}

_SUPPLY_REL = {
    "search": ("search", "deck", "hand"),
    "revive": ("revive", "grave", "mzone"),
    "send_to_grave": ("send_to_grave", "deck", "grave"),
    "send_to_extra_grave": ("send_to_grave", "extra", "grave"),
    "recover": ("recycle", "grave", "hand"),
    "recycle": ("recycle", "grave", "deck"),
    "to_hand": ("recycle", "field", "hand"),
    "place_field": ("place_field", "deck", "field"),
    "set": ("place_field", "deck", "szone"),
}


def _summon_zones(zones):
    z = (zones or ["deck"])[0]
    t = {"deck": "special_summon_deck", "extra": "special_summon_extra",
         "grave": "special_summon_grave", "hand": "special_summon_hand",
         "removed": "special_summon_removed"}.get(z, "special_summon")
    return t, z, "mzone"


def _add_hyperedge(hys, kind, inputs, target, req, prov, status="model"):
    if not inputs and not req:
        return
    hys.append(M.hyperedge(kind, inputs, target, req, prov, status))


def _reveal_hyper(pr, n, c, main_cids, all_cids, counts, hys):
    filt = n["filter"]
    names = R.attr_names(filt)
    minc = int(n.get("min_count") or 1)
    zones = set(n["zones"])
    cands = main_cids if zones & {"hand", "deck", "grave"} else all_cids
    pool = [x for x in cands if (x != c or counts.get(c, 0) >= 2)]
    if not names:
        return []
    if len(names) == 1 and minc <= 1:
        return [x for x in pool if R.filter_match(x, filt)]
    per_attr, inputs = {}, []
    for tok in names:
        attr = _ATTR_TOKEN.get(tok, tok.replace("ATTRIBUTE_", ""))
        hit = [x for x in pool if PR.profile(x).get("attr_name") == attr]
        per_attr[attr] = hit
        inputs.extend(hit)
    inputs = sorted(set(inputs))
    _add_hyperedge(
        hys, "reveal_multi_attribute", inputs, c,
        {"attrs": list(names), "per_attr": per_attr, "min_count": minc,
         "same_attr_pool": len(names) == 1, "zones": list(zones),
         "eid": n["eid"], "consume": False, "condition": n["condition"]},
        "r23_semantics")
    return []


def _need_relations(pr, c, main_cids, all_cids, counts, hys):
    out = []
    for n in pr.get("needs") or ():
        nk, filt = n["kind"], n["filter"]
        if nk == "require_target":
            continue
        if not R.filter_is_specific(filt):
            continue
        zones = set(n["zones"])
        if nk == "reveal":
            provs = _reveal_hyper(pr, n, c, main_cids, all_cids, counts, hys)
            if not provs:
                continue
            rtype = "reveal_condition"
        else:
            cands = main_cids if zones & {"hand", "deck", "grave"} \
                else all_cids
            provs = [x for x in cands if R.filter_match(x, filt)
                     and (x != c or counts.get(c, 0) >= 2)]
            rtype = {"pay_cost": "pay_cost", "consume": "pay_cost",
                     "require": "demand_identity",
                     "target": "target_demand"}.get(nk, nk)
        consumed = nk in ("pay_cost", "consume") or bool(n.get("consume"))
        fz = ",".join(zones) or "field"
        for p in provs:
            out.append(M.relation(
                p, c, rtype, variable=",".join(R.attr_names(filt)),
                resource=fz, from_zone=fz, to_zone="",
                count=n.get("min_count") or 1, consumed=consumed,
                reusable=not consumed, depends_on=(),
                order_required=False, substitutable=True, legal=True,
                via_effect=n["eid"], provenance=n.get("source") or "r23_semantics",
                engine_status="model"))
    return out


def _supply_relations(pr, c, main_cids, all_cids, counts, target_uses):
    out = []
    main_set, extra_set = set(main_cids), set(all_cids) - set(main_cids)
    for s in pr.get("supplies") or ():
        sk, filt = s["kind"], s["filter"]
        if not R.filter_is_specific(filt):
            continue
        zones = s["zones"]
        if sk == "summon":
            rtype, from_z, to_z = _summon_zones(zones)
            pool = main_set | extra_set
        elif sk == "search":
            rtype, from_z, to_z = "search", "deck", "hand"
            pool = main_set | extra_set if "extra" in zones else main_set
        elif sk in _SUPPLY_REL:
            rtype, from_z, to_z = _SUPPLY_REL[sk]
            if from_z == "extra":
                pool = extra_set
            elif from_z == "grave" or from_z == "field":
                pool = main_set | extra_set
            else:
                pool = main_set
            if "extra" in zones and sk in ("send_to_extra_grave", "revive"):
                pool = extra_set
        else:
            continue
        if s["to"] in ("any", "opp") and sk in ("to_hand", "to_deck"):
            continue
        for t in sorted(pool):
            if not R.filter_match(t, filt):
                continue
            if t == c and counts.get(c, 0) < 2:
                continue
            r = M.relation(
                c, t, rtype, variable="", resource=str(t),
                from_zone=from_z, to_zone=to_z, count=s.get("count") or 1,
                consumed=(from_z == "deck" and rtype.startswith("special_")),
                reusable=False, depends_on=(), order_required=False,
                substitutable=True, legal=True, via_effect=s["eid"],
                provenance="r23_semantics", engine_status="model")
            out.append(r)
            target_uses[t].append({"provider": c, "via_effect": s["eid"],
                                   "type": rtype, "from_zone": from_z})
    return out


def _extra_hyperedges(extra_cids, main_deck, hys):
    pool = [{"cid": int(c)} for c in main_deck]
    legal_n = 0
    for t in extra_cids:
        spec = PRC.procedure(t) or {}
        kind = spec.get("kind")
        if not kind:
            continue
        try:
            if kind == "synchro_mix":
                s2 = {"filter": spec.get("tuner_filter") or {},
                      "non_tuner_filter": spec.get("non_tuner_filter") or {},
                      "non_tuner_min": spec.get("non_tuner_min") or 1,
                      "unmodeled": list(spec.get("unmodeled") or ())}
                res = MT._synchro(s2, pool, int(t), 12)
                res["kind"] = kind
            else:
                res = MT.check(int(t), pool, limit=12, spec=spec)
        except Exception as exc:
            res = {"legal": None, "combinations": [], "unmodeled": [
                "material_check_error:" + type(exc).__name__]}
        combos = [[int(e["cid"]) for e in combo]
                  for combo in res.get("combinations") or ()]
        legal = res.get("legal")
        inputs = sorted({x for cb in combos for x in cb})
        if legal:
            legal_n += 1
        if not inputs and legal is not True:
            inputs = []
        _add_hyperedge(
            hys, "extra_material", inputs, t,
            {"procedure": kind, "level": spec.get("level"),
             "count": spec.get("count") or spec.get("min"),
             "combinations": combos, "legal": legal,
             "unmodeled": res.get("unmodeled") or [],
             "filter": spec.get("filter") or spec.get("non_tuner_filter")
             or {}},
            "r251_procedures",
            "model" if legal else "unmodeled")
    return legal_n
