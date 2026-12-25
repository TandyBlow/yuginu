"""Compile a V2 effect profile into an action tuple (P,R,C,E,L,T)."""
import json
from functools import lru_cache

from experiments.circular_v2.r12 import v2_ast as A
from experiments.circular_v2.r25 import cap_cache as CC

from . import action_fields as AF
from . import cards as C
from . import filter_enrich as FE
from . import negated as NG
from . import proc_hints as PH
from . import self_cost as SC
from . import filter_parse as FP
from . import compile_util as CU
from . import or_groups as OR

ACTIVE_KINDS = {"activate", "ignition", "trigger_optional", "trigger_forced",
                "quick", "quick_forced"}


def _caps(cid, eid):
    return [c for c in CC.caps_for(int(cid))
            if c.effect_id == eid or c.generated_from == eid
            or str(c.effect_id).split(":")[-1] == eid]


def _self_proc(eff):
    # hand-resident summon procedures only; synthetic @efop extra procs are not self summons
    if "LOCATION_HAND" not in (eff.get("ranges") or ()):
        return False
    if "EFFECT_SPSUMMON_PROC" in (eff.get("special_codes") or ()):
        return True
    return any(p.get("kind") == "capability"
               and p.get("name") == "self_special_summon"
               for p in (eff.get("provisions") or ()))


@lru_cache(maxsize=20000)
def compile_effect(cid, eid):
    cid = int(cid)
    eff = C.effect(cid, eid)
    if not eff:
        return None
    caps = _caps(cid, eid)
    req = AF.compile_reqs(eff)
    prov = AF.compile_provs(eff, caps)
    kind = eff.get("kind")
    if kind not in ACTIVE_KINDS and _self_proc(eff):
        kind = "hand_self_summon"
    P = list(req["P"])
    if eff.get("ranges") and not any(p.get("k") == "self_zone" for p in P):
        P.append({"k": "self_zone", "zones": AF.zones(eff["ranges"]),
                  "src": {"from": "effect_range"}})
    cl = eff.get("count_limit")
    if cl:
        P.append({"k": "count_limit", "n": int(cl),
                  "group": (str(eff["count_limit_group"])
                            if eff.get("count_limit_group") else str(cid)),
                  "src": {"from": "count_limit"}})
    P.append({"k": "timing", "kind": kind, "src": {"from": "effect_kind"}})
    R = CU._dedupe_r(req["R"])
    negs = NG.negated_exists(cid, eid)
    if negs:
        for r in R:
            if r.get("k") != "exists" or r.get("owner") == "opponent":
                continue
            for ne in negs:
                if set(ne["zones"]) & set(r.get("zones") or ()):
                    r["negated"] = True
                    cur = r.get("filter") or {}
                    if not any(v for k, v in cur.items()
                               if k != "unmodeled" and v):
                        r["filter"] = ne["filter"]
                    r["filter_source"] = {"call": ne["call"],
                                          "span": ne["span"],
                                          "rule": "v2_negated_exists"}
                    break
    costs = req["C"]
    self_zones = [z for p in P if p.get("k") == "self_zone" for z in p["zones"]]
    for c in costs:
        if c.get("k") == "cost" and c.get("self") and self_zones:
            c["zones"] = list(self_zones)
    have_costs = {c.get("cost") for c in costs}
    for cp in caps:
        for cc in (cp.costs or ()):
            if cc in ("detach", "remove_counter", "release", "banish",
                      "send_to_grave", "discard") and cc not in have_costs:
                costs.append({"k": "cost", "cost": cc, "self": True,
                              "zones": list(self_zones), "filter": None,
                              "min": 1, "select": False,
                              "src": {"from": "r25_cap"}})
                have_costs.add(cc)
    for c in costs:
        if c.get("cost") in ("release", "send_to_grave", "banish",
                             "discard") and not c.get("self"):
            if SC.cost_self(cid, eid):
                c["self"] = True
                c["src"] = {"from": "v2_cost_handler_self"}
    if any(c.get("cost") == "banish_self" for c in costs):
        costs = [c for c in costs if not (
            c.get("cost") == "banish" and c.get("k") == "cost"
            and set(c.get("zones") or ()) <= set(self_zones))]
    groups = OR.exists_or_groups(cid, eid)
    for gi, grp in enumerate(groups):
        hit = []
        for ci, r in enumerate(R):
            for opt in grp:
                if r.get("owner") == opt["owner"] and                         set(r.get("zones") or ()) & set(opt["zones"]):
                    hit.append(ci)
                    break
        if len(hit) < 2 or any(R[i].get("or_group") is not None for i in hit):
            continue
        for ci in hit:
            R[ci]["or_group"] = gi
        P.append({"k": "any_exists", "group": gi,
                  "options": [R[i].get("zones") for i in hit],
                  "src": {"from": "v2_or_condition"}})
    dropped = []
    non_res = [e for e in prov["E"] if e.get("k") != "resource"]
    E = list(non_res)
    for e in prov["E"]:
        if e.get("k") != "resource":
            continue
        if not CU._keep_resource(e["subtype"], {"E": non_res}):
            dropped.append(e["subtype"])
            continue
        E.append(e)
    unmodeled = list(req["unmodeled"]) + list(prov["unmodeled"])
    hints = PH.procedural_hints(cid, eid, eff)
    for h in hints:
        E.append({"k": "procedural_hint", "call": h,
                  "src": {"from": "v2_handler_ast"}})
        unmodeled.append("procedural:" + h)
    if eff.get("approximations"):
        unmodeled.append("v2_approximation")
    for r in eff.get("requirements") or ():
        f = r.get("filter")
        if isinstance(f, dict) and f.get("unmodeled"):
            unmodeled.extend("filter:" + str(x) for x in f["unmodeled"])
    action = {
        "id": "%d:%s" % (cid, eid), "card": cid, "name": C.name(cid),
        "effect": eid, "kind": kind, "mandatory": bool(eff.get("mandatory")),
        "ranges": AF.zones(eff.get("ranges")),
        "P": P, "R": R, "C": costs, "E": E, "L": prov["L"],
        "T": list(req["T"]) + prov["T"],
        "provenance": req["provenance"] + prov["provenance"],
        "unmodeled": unmodeled,
        "dropped_resources": sorted(set(dropped)),
        "source": "r12_index+r25_caps",
    }
    action, notes = FE.enrich(cid, eid, action)
    action["notes"] = sorted(set(notes))
    action["unmodeled"] = sorted(set(action["unmodeled"]))
    return action


@lru_cache(maxsize=20000)
def actions_for_card(cid):
    out = []
    for e in C.effects(int(cid)):
        eid = e.get("effect_id") or ""
        if e.get("kind") not in ACTIVE_KINDS and not _self_proc(e):
            continue
        a = compile_effect(int(cid), eid)
        if a:
            out.append(a)
    return tuple(out)


def is_active(action):
    return action.get("kind") in ACTIVE_KINDS | {"hand_self_summon"}


def caps_of(action):
    return [c for c in action.get("E") or () if c.get("k") == "cap"]


def moves_of(action):
    return [c for c in action.get("E") or () if c.get("k") == "move"]


def resources_of(action):
    return [c for c in action.get("E") or () if c.get("k") == "resource"]
