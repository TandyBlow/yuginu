"""Demand classification and pre-build helpers for R23 effect requirements."""
from . import effect_util as U
from . import identity as ID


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
