"""Effect-provider regression rules over real-card schemas."""
from experiments.circular_v2.r251 import cards as C

from . import schema as S
from .provider_state import (SUM_OK, clone_state, _can_hand, _can_deck, _prio,
                             _schema_limit, _req_possible, _source_pool)

def _hand_initial(cid, st, cfg, decision):
    if not _can_hand(cid, st, cfg):
        return []
    ns = clone_state(st)
    ns["hand_req"][cid] += 1
    ns["trace"].append(dict(decision, action="init_hand", card=cid))
    return [ns]

def _self_special(cid, st, cfg, rest, decision):
    out = []
    for schema in S.self_special_schemas(cid):
        if schema.get("trigger") or schema.get("unmodeled"):
            continue
        if not _req_possible(schema, st, cfg):
            continue
        grp, ok = _schema_limit(schema, st, cid)
        if not ok:
            continue
        costs = schema.get("costs") or []
        if len(costs) > 1:
            continue
        zones = [z for z in schema["source_zones"] if z in ("HAND", "GRAVE")]
        for z in zones:
            base = clone_state(st)
            prereq = [{"k": "hand" if z == "HAND" else "grave", "card": cid}]
            cost_specs = []
            if costs:
                cost = costs[0]
                cn = cost.get("cost")
                if cn in ("send_to_grave", "banish") and "DECK" in (cost.get("zones") or ()):
                    cands = [x for x in cfg["deck_avail"]
                             if x != cid and S.matches_filter(x, cost.get("filter") or {})
                             and _can_deck(x, base, cfg)]
                    for t in sorted(cands, key=lambda x: _prio(x, cfg)):
                        b = clone_state(base)
                        b["deck_used"][t] += 1
                        if cn == "send_to_grave":
                            b["grave_produced"][t] += 1
                        cost_specs = [{"cid": t, "zone": "DECK"}]
                        b["planned_field"][cid] += 1
                        b["planned_events"].append(("EVENT_SPSUMMON_SUCCESS", cid))
                        b["planned_events"].append(("EVENT_SPSUMMON", cid))
                        if grp:
                            b["used_groups"][grp] += 1
                        step = {"op": "activate", "card": cid,
                                "effect": schema["effect"], "source_zone": z,
                                "costs": cost_specs}
                        b["steps"].append(step)
                        b["goals"] = list(rest) + prereq
                        b["trace"].append(dict(decision, action="self_special",
                                               schema=schema["id"], source=z,
                                               cost=t))
                        out.append(b)
                    continue
                elif cn in ("discard",) and "HAND" in (cost.get("zones") or ()):
                    continue
                else:
                    continue
            b = clone_state(base)
            b["planned_field"][cid] += 1
            b["planned_events"].append(("EVENT_SPSUMMON_SUCCESS", cid))
            b["planned_events"].append(("EVENT_SPSUMMON", cid))
            if grp:
                b["used_groups"][grp] += 1
            b["steps"].append({"op": "activate", "card": cid,
                               "effect": schema["effect"], "source_zone": z,
                               "costs": []})
            b["goals"] = list(rest) + prereq
            b["trace"].append(dict(decision, action="self_special",
                                   schema=schema["id"], source=z))
            out.append(b)
    return out

def _revive_providers(cid, st, cfg, rest, decision):
    out = []
    for s in _source_pool(cfg):
        for schema in S.revive_schemas(s):
            if schema.get("unmodeled"):
                continue
            rf = schema["revive"].get("filter") or {}
            if not S.matches_filter(cid, rf):
                continue
            if len([m for m in schema["moves"] if m.get("op") == "special_summon"]) != 1:
                continue
            grp, ok = _schema_limit(schema, st, s)
            if not ok:
                continue
            trig = schema.get("trigger")
            if trig and trig.get("field_event"):
                continue
            if schema.get("costs"):
                continue
            if not _req_possible(schema, st, cfg):
                continue
            b = clone_state(st)
            prereq = [{"k": "grave", "card": cid}]
            if trig:
                evs = [e for e in trig["events"] if e in SUM_OK]
                if not evs:
                    continue
                prereq += [{"k": "on_field", "card": s, "reuse": True},
                           {"k": "event_self", "card": s, "event": evs[0]}]
                step_op = "trigger"
            else:
                if C.is_trap(s) or schema.get("trap_ready"):
                    continue
                if C.is_spell(s):
                    prereq.append({"k": "hand", "card": s})
                else:
                    prereq.append({"k": "on_field", "card": s, "reuse": True})
                step_op = "activate"
            b["planned_field"][cid] += 1
            b["planned_events"].append(("EVENT_SPSUMMON_SUCCESS", cid))
            b["planned_events"].append(("EVENT_SPSUMMON", cid))
            if grp:
                b["used_groups"][grp] += 1
            b["steps"].append({"op": step_op, "card": s,
                               "effect": schema["effect"],
                               "source_zone": "MZONE" if trig else None,
                               "targets": [cid]})
            b["goals"] = list(rest) + prereq
            b["trace"].append(dict(decision, action="revive", schema=schema["id"],
                                   source=s, target=cid))
            out.append(b)
    return out

def _search_providers(cid, st, cfg, rest, decision):
    out = []
    for s in _source_pool(cfg):
        for schema in S.search_schemas(s):
            if schema.get("unmodeled"):
                continue
            sf = schema["search"].get("filter") or {}
            if not S.matches_filter(cid, sf) or not _can_deck(cid, st, cfg):
                continue
            if len([m for m in schema["moves"] if m.get("op") in ("search", "to_hand")]) != 1:
                continue
            grp, ok = _schema_limit(schema, st, s)
            if not ok:
                continue
            trig = schema.get("trigger")
            if trig:
                if not trig.get("field_event") or schema.get("costs"):
                    continue
                evs = [e for e in trig["events"] if e in SUM_OK]
                if not evs:
                    continue
                b = clone_state(st)
                b["deck_used"][cid] += 1
                if grp:
                    b["used_groups"][grp] += 1
                prereq = [{"k": "on_field", "card": s, "reuse": True},
                          {"k": "event_other", "source": s, "event": evs[0],
                           "same_setcode": tuple(trig.get("same_setcode") or ())}]
                b["steps"].append({"op": "trigger", "card": s,
                                   "effect": schema["effect"],
                                   "source_zone": "MZONE", "search": [cid]})
                b["goals"] = list(rest) + prereq
                b["trace"].append(dict(decision, action="search_trigger",
                                       schema=schema["id"], source=s, target=cid))
                out.append(b)
                continue
            if schema.get("kind") != "activate" or not C.is_spell(s):
                continue
            if len(schema.get("costs") or ()) != 1:
                continue
            cost = schema["costs"][0]
            if cost.get("cost") != "discard" or "HAND" not in (cost.get("zones") or ()):
                continue
            if not _req_possible(schema, st, cfg):
                continue
            possible = [x for x in _source_pool(cfg)
                        if x not in (s, cid) and _can_hand(x, st, cfg) and
                        S.matches_filter(x, cost.get("filter") or {})]
            for t in sorted(possible, key=lambda x: _prio(x, cfg)):
                b = clone_state(st)
                b["deck_used"][cid] += 1
                b["grave_produced"][t] += 1
                if grp:
                    b["used_groups"][grp] += 1
                prereq = [{"k": "hand", "card": s}, {"k": "hand", "card": t}]
                b["steps"].append({"op": "activate", "card": s,
                                   "effect": schema["effect"],
                                   "source_zone": "HAND",
                                   "costs": [{"cid": t, "zone": "HAND"}],
                                   "search": [cid]})
                b["goals"] = list(rest) + prereq
                b["trace"].append(dict(decision, action="search_spell",
                                       schema=schema["id"], source=s,
                                       cost=t, target=cid))
                out.append(b)
    return out
