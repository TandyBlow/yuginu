"""Compile R12 index requirements/provisions into P/R/C/E/L/T clauses."""
from .filter_parse import filter_from_spec

ZONE = {"LOCATION_DECK": "DECK", "LOCATION_HAND": "HAND",
        "LOCATION_MZONE": "MZONE", "LOCATION_SZONE": "SZONE",
        "LOCATION_ONFIELD": "ONFIELD", "LOCATION_GRAVE": "GRAVE",
        "LOCATION_REMOVED": "REMOVED", "LOCATION_EXTRA": "EXTRA",
        "LOCATION_PZONE": "PZONE", "LOCATION_FZONE": "FZONE"}

MOVE_OPS = {"search", "to_hand", "special_summon", "destroy", "banish",
            "send_to_grave", "to_deck", "discard", "draw", "recover",
            "overlay", "set_szone", "place_field", "create_token",
            "control_change", "control_swap", "release", "equip", "damage"}

TO_ZONE = {"search": "HAND", "to_hand": "HAND", "special_summon": "MZONE",
           "destroy": "GRAVE", "send_to_grave": "GRAVE", "to_deck": "DECK",
           "banish": "REMOVED", "discard": "GRAVE", "draw": "HAND",
           "set_szone": "SZONE", "place_field": "FZONE",
           "create_token": "MZONE", "overlay": "MZONE"}


def zones(locs):
    out = []
    for x in locs or ():
        z = ZONE.get(str(x))
        if z and z not in out:
            out.append(z)
    return out


def _src(r):
    return {"span": r.get("span"), "rule": r.get("rule")}


def _numeric(r, P):
    pr = r.get("params") or {}
    call = str(pr.get("call") or "")
    if call.endswith("GetLocationCount") and pr.get("op") in (">", ">="):
        args = pr.get("args") or []
        owner = "self" if (not args or str(args[0]) == "tp") else "opponent"
        P.append({"k": "field_slot", "zone": "MZONE", "owner": owner,
                  "min": 1, "src": _src(r)})
        return True
    P.append({"k": "condition", "kind": "numeric_check", "params": pr,
              "modeled": False, "src": _src(r)})
    return False


def compile_reqs(eff):
    P, R, C, T, unmodeled, prov = [], [], [], [], [], []
    cost_clause = None
    for r in eff.get("requirements") or ():
        k = r.get("kind")
        prov.append({"field": "requirement", "kind": k, **_src(r)})
        if k == "self_location":
            P.append({"k": "self_zone", "zones": zones(r.get("locations")),
                      "src": _src(r)})
        elif k == "event":
            ev = r.get("event")
            if ev == "EVENT_FREE_CHAIN":
                T.append({"k": "free_chain", "src": _src(r)})
            else:
                T.append({"k": "trigger_event", "event": ev,
                          "actor": r.get("actor") or "any",
                          "via_custom": r.get("via_custom"), "src": _src(r)})
            if r.get("via_custom"):
                T.append({"k": "custom_event", "event": ev,
                          "via": r.get("via_custom"), "src": _src(r)})
        elif k == "trap_ready":
            P.append({"k": "trap_ready",
                      "needs_prior_turn": r.get("needs_prior_turn", True),
                      "src": _src(r)})
        elif k == "phase":
            P.append({"k": "phase", "params": r.get("params"),
                      "modeled": False, "src": _src(r)})
        elif k == "exists_card":
            cl = {"k": "exists", "owner": r.get("owner") or "self",
                  "zones": zones(r.get("locations")),
                  "filter": filter_from_spec(r.get("filter")),
                  "min": r.get("min_count") or 1,
                  "role": r.get("role") or "target",
                  "targeting": r.get("role") == "target_select"
                               or str(r.get("call") or "").startswith("Select"),
                  "src": _src(r)}
            if r.get("role") == "cost":
                cost_clause = cl
            else:
                R.append(cl)
        elif k == "cost":
            name = r.get("cost")
            self_cost = name in ("banish_self", "send_self_to_grave")
            c = {"k": "cost", "cost": name, "self": self_cost,
                 "zones": ["MZONE"] if self_cost else [],
                 "filter": None, "min": 1, "select": False, "src": _src(r)}
            if cost_clause is not None and not c["zones"] and \
                    not self_cost:
                c["zones"] = cost_clause["zones"]
                c["filter"] = cost_clause["filter"]
                c["min"] = cost_clause["min"]
                c["select"] = True
                c["owner"] = cost_clause["owner"]
                cost_clause = None
            C.append(c)
        elif k == "numeric_check":
            _numeric(r, P)
        elif k == "location_count":
            pr = r.get("params") or {}
            z = zones(pr.get("locations"))
            if "MZONE" in z:
                P.append({"k": "field_slot", "zone": "MZONE",
                          "owner": pr.get("owner") or "self",
                          "min": 1, "src": _src(r)})
            else:
                P.append({"k": "condition", "kind": k, "params": pr,
                          "modeled": False, "src": _src(r)})
        else:
            P.append({"k": "condition", "kind": k, "params": r.get("params"),
                      "modeled": False, "src": _src(r)})
            unmodeled.append("req:" + str(k))
    if cost_clause is not None:
        C.append(dict(cost_clause, k="cost", cost="select_matching",
                      self=False, select=True))
    return {"P": P, "R": R, "C": C, "T": T, "unmodeled": unmodeled,
            "provenance": prov}


def _op_target(p):
    t = p.get("target")
    return t if isinstance(t, dict) else {}


