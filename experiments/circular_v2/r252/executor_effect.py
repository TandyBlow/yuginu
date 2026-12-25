"""Apply compiled effect schemas to an entity-aware World."""
from experiments.circular_v2.r251 import cards as C

from . import schema as S

_MOVE_DEST = {"send_to_grave": "GRAVE", "discard": "GRAVE",
              "banish": "REMOVED", "release": "GRAVE"}

def _entity(world, cid, zones):
    cid = int(cid)
    for z in zones:
        for eid in world.zones.get(z, ()):
            e = world.ents[eid]
            if e["cid"] == cid:
                return e
    return None

def _match_filter(world, eid, filt):
    return S.matches_filter(world.ents[eid]["cid"], filt)

def _pay_cost(ns, source, schema, cost, spec):
    if spec is None:
        return "missing_cost_choice"
    cid = int(spec.get("cid", spec.get("card", -1)))
    zone = spec.get("zone")
    cost_name = cost.get("cost")
    if cost.get("self") and cost_name in ("release", "send_to_grave",
                                          "banish", "discard"):
        ent = source
    else:
        zones = [zone] if zone else (cost.get("zones") or ["HAND"])
        ent = _entity(ns, cid, zones)
        if ent is None:
            return "cost_entity_absent"
        if not _match_filter(ns, ent["eid"], cost.get("filter") or {}):
            return "cost_filter_failed"
    if cost_name in ("send_to_grave", "discard", "release"):
        ns.move(ent["eid"], "GRAVE")
    elif cost_name == "banish":
        ns.move(ent["eid"], "REMOVED")
    elif cost_name == "banish_self":
        ns.move(ent["eid"], "REMOVED")
    elif cost_name == "send_self_to_grave":
        ns.move(ent["eid"], "GRAVE")
    elif cost_name == "detach":
        host = source
        if not host.get("mats"):
            return "no_material_to_detach"
        mid = host["mats"].pop()
        ns.move(mid, "GRAVE")
    else:
        return "unsupported_cost:" + str(cost_name)
    return None

def _exists(world, clause, allow_unmodeled=False):
    owner = clause.get("owner") or "self"
    zones = clause.get("zones") or []
    filt = clause.get("filter") or {}
    unm = list(filt.get("unmodeled") or ())
    if unm and unm != ["GetSequence"] and not allow_unmodeled:
        return False
    if owner == "opponent":
        cnt = sum(1 for c in world.opp_field
                  if S.matches_filter(c["cid"] if isinstance(c, dict) else c, filt))
    else:
        seen = set()
        cnt = 0
        for z in zones:
            for eid in world.zones.get(z, ()):
                if eid in seen:
                    continue
                seen.add(eid)
                if _match_filter(world, eid, filt):
                    cnt += 1
        if "GetSequence" in (filt.get("unmodeled") or ()) and "MZONE" in zones:
            cnt = world.emz_count()
    if clause.get("negated"):
        return cnt == 0
    return cnt >= int(clause.get("min") or 1)

def _check_reqs(world, schema, allow_unmodeled=False):
    for grp in schema["reqs"]:
        if not any(_exists(world, c, allow_unmodeled) for c in grp):
            return "requirement_failed"
    return None

def _trigger_ok(world, schema, source):
    trig = schema.get("trigger")
    if not trig:
        return None
    events = set(trig.get("events") or ())
    for ev, cid, eid in world.last_events:
        if ev not in events:
            continue
        if trig.get("self_event"):
            if eid == source["eid"]:
                return None
        else:
            if eid == source["eid"]:
                continue
            sc = trig.get("same_setcode")
            if sc and not set(C.setcodes(cid)) & set(sc):
                continue
            return None
    return "trigger_event_absent"

def _mzone_space(world, delta=1):
    return len(world.zones["MZONE"]) + delta <= 6

def apply_schema(world, schema, step):
    ns = world.clone()
    cid = int(schema["card"])
    src_zone = step.get("source_zone")
    zones = [src_zone] if src_zone else list(schema["source_zones"])
    source = _entity(ns, cid, zones)
    if source is None:
        return None, "source_absent"
    err = _trigger_ok(ns, schema, source)
    if err:
        return None, err
    if schema.get("trap_ready"):
        if source["zone"] != "SZONE" or (source.get("set_turn") or 99) >= ns.turn:
            return None, "trap_not_ready"
    if schema.get("unmodeled") and not step.get("allow_unmodeled"):
        return None, "unmodeled:" + ",".join(schema["unmodeled"])
    err = _check_reqs(ns, schema, bool(step.get("allow_unmodeled")))
    if err:
        return None, err
    cl = schema.get("count_limit")
    if cl:
        grp = cl.get("group") or str(cid)
        if ns.used[grp] >= int(cl.get("n") or 1):
            return None, "count_limit"
    wants_summon = bool(schema.get("self_special") or schema.get("revive"))
    if wants_summon and not _mzone_space(ns):
        return None, "mzone_full"
    ns.last_events = []
    for i, cost in enumerate(schema.get("costs") or ()):
        specs = step.get("costs") or []
        if i >= len(specs):
            return None, "missing_cost:%s" % cost.get("cost")
        err = _pay_cost(ns, source, schema, cost, specs[i])
        if err:
            return None, err
    if schema.get("self_special"):
        ns.move(source["eid"], "MZONE", normal=False, summoned=True)
        ns.emit("EVENT_SPSUMMON", cid, source["eid"])
        ns.emit("EVENT_SPSUMMON_SUCCESS", cid, source["eid"])
    if schema.get("revive"):
        tids = step.get("targets") or []
        if not tids:
            return None, "missing_revive_target"
        tgt = _entity(ns, tids[0], ["GRAVE"])
        if tgt is None:
            return None, "revive_target_absent"
        if not _match_filter(ns, tgt["eid"], schema["revive"].get("filter") or {}):
            return None, "revive_filter_failed"
        ns.move(tgt["eid"], "MZONE", normal=False, summoned=True,
                cannot_trigger=True)
        ns.emit("EVENT_SPSUMMON", tgt["cid"], tgt["eid"])
        ns.emit("EVENT_SPSUMMON_SUCCESS", tgt["cid"], tgt["eid"])
    if schema.get("search"):
        sids = step.get("search") or step.get("targets") or []
        if not sids:
            return None, "missing_search_target"
        tgt = _entity(ns, sids[0], ["DECK"])
        if tgt is None:
            return None, "search_target_absent"
        if not _match_filter(ns, tgt["eid"], schema["search"].get("filter") or {}):
            return None, "search_filter_failed"
        ns.move(tgt["eid"], "HAND")
        ns.emit("EVENT_TO_HAND", tgt["cid"], tgt["eid"])
    if C.is_spell(cid) or C.is_trap(cid):
        if source["zone"] in ("HAND", "SZONE"):
            ns.move(source["eid"], "GRAVE")
    if cl:
        ns.used[cl.get("group") or str(cid)] += 1
    ns.steps.append({"op": step.get("op"), "card": cid,
                     "effect": schema.get("effect"),
                     "source_eid": source["eid"]})
    return ns, None
