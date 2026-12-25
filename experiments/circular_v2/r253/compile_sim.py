"""Entity provenance simulation for compiling concrete plans."""
import json

from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r251 import filters as F
from experiments.circular_v2.r252 import schema as S

from . import filters as FL


def _new(ents, cid, zone, origin):
    eid = len(ents)
    e = {"eid": eid, "cid": int(cid), "zone": zone, "origin": origin,
         "roles": set(), "filters": [], "cost_zone": None}
    ents.append(e)
    return e


def _find(ents, zone, cid, exclude=()):
    for e in reversed(ents):
        if e["eid"] not in exclude and e["zone"] == zone and e["cid"] == int(cid):
            return e
    return None


def uniq_filters(fs):
    seen, out = set(), []
    for f in fs:
        if not f:
            continue
        if F.is_empty(f) and not f.get("normal_summonable"):
            continue
        k = json.dumps(f, sort_keys=True, ensure_ascii=False, default=str)
        if k not in seen:
            seen.add(k)
            out.append(f)
    return out


def simulate(steps, hand_req, goal):
    ents, events, locks, refs, xyz_steps = [], [], [], [], []
    for cid, n in (hand_req or {}).items():
        for _ in range(int(n)):
            _new(ents, cid, "HAND", "hand")
    for idx, step in enumerate(steps):
        op = step.get("op")
        ref = {}
        if op == "normal_summon":
            cid = int(step["card"])
            ent = _find(ents, "HAND", cid)
            if ent is None:
                return None, "normal_summon_hand_missing"
            ent["roles"].add("normal_summon")
            ent["zone"] = "MZONE"
            events.append(("EVENT_SUMMON_SUCCESS", cid, ent["eid"]))
            events.append(("EVENT_NORMAL_SUMMON", cid, ent["eid"]))
            ref["card"] = ent["eid"]
        elif op in ("activate", "trigger"):
            cid = int(step["card"])
            eff = step.get("effect")
            schema = S.schema_for(cid, eff)
            if schema is None:
                return None, "schema_missing"
            src = None
            zs = [step.get("source_zone")] if step.get("source_zone") \
                else schema["source_zones"]
            for z in zs:
                src = _find(ents, z, cid)
                if src is not None:
                    break
            if src is None:
                return None, "source_missing"
            src["roles"].add("effect_source")
            ref["card"] = src["eid"]
            trig = schema.get("trigger")
            if trig:
                evs, match = set(trig.get("events") or ()), None
                for ev in reversed(events):
                    if ev[0] not in evs:
                        continue
                    if trig.get("self_event"):
                        if ev[2] == src["eid"]:
                            match = ev
                            break
                        continue
                    if ev[2] == src["eid"]:
                        continue
                    sc = trig.get("same_setcode") or ()
                    if sc and not set(C.setcodes(ev[1])) & set(sc):
                        continue
                    match = ev
                    break
                if match is None:
                    return None, "trigger_event_missing"
                if not trig.get("self_event"):
                    te = next(e for e in ents if e["eid"] == match[2])
                    te["roles"].add("trigger_target")
                    if trig.get("same_setcode"):
                        te["filters"].append(
                            {"setcards": list(trig["same_setcode"])})
            for j, spec in enumerate(step.get("costs") or ()):
                ccs = schema.get("costs") or ()
                if j >= len(ccs):
                    break
                cc = ccs[j]
                cz = spec.get("zone") or (cc.get("zones") or ["HAND"])[0]
                cidc = int(spec.get("cid", spec.get("card")))
                if cc.get("self"):
                    ent = src
                elif cz == "DECK":
                    ent = _new(ents, cidc, "DECK", "deck")
                else:
                    ent = _find(ents, cz, cidc)
                    if ent is None:
                        return None, "cost_entity_missing"
                ent["roles"].add("cost")
                ent["cost_zone"] = cz
                ent["filters"].append(cc.get("filter") or {})
                ent["zone"] = "REMOVED" if cc.get("cost") in (
                    "banish", "banish_self") else "GRAVE"
                ref.setdefault("costs", []).append(ent["eid"])
            if schema.get("self_special"):
                src["roles"].add("self_special")
                src["zone"] = "MZONE"
                events.append(("EVENT_SPSUMMON_SUCCESS", cid, src["eid"]))
                events.append(("EVENT_SPSUMMON", cid, src["eid"]))
                for lk in FL.locks_for_effect(cid, eff):
                    locks.append(dict(lk, step=idx, card=cid))
            if schema.get("revive"):
                tids = step.get("targets") or []
                tent = _find(ents, "GRAVE", tids[0]) if tids else None
                if tent is None:
                    return None, "revive_target_missing"
                tent["roles"].add("revive_target")
                tent["filters"].append(schema["revive"].get("filter") or {})
                tent["zone"] = "MZONE"
                events.append(("EVENT_SPSUMMON_SUCCESS", tent["cid"], tent["eid"]))
                events.append(("EVENT_SPSUMMON", tent["cid"], tent["eid"]))
                ref["targets"] = [tent["eid"]]
            if schema.get("search"):
                sids = step.get("search") or step.get("targets") or []
                sent = _new(ents, sids[0], "DECK", "deck")
                sent["roles"].add("search_target")
                sent["filters"].append(schema["search"].get("filter") or {})
                sent["zone"] = "HAND"
                ref["search"] = [sent["eid"]]
            if (C.is_spell(cid) or C.is_trap(cid)) and \
                    src["zone"] in ("HAND", "SZONE"):
                src["zone"] = "GRAVE"
        elif op == "xyz_summon":
            used, mats = set(), []
            for mcid in step.get("materials") or []:
                ent = _find(ents, "MZONE", mcid, exclude=used)
                if ent is None:
                    return None, "material_missing"
                ent["roles"].add("material")
                ent["material_of"] = int(step["target"])
                ent["zone"] = "MATERIAL"
                used.add(ent["eid"])
                mats.append(ent)
            tgt = int(step["target"])
            tent = _new(ents, tgt, "EXTRA", "extra_target")
            tent["roles"].add("xyz_target")
            ref["materials"] = [e["eid"] for e in mats]
            ref["target"] = tent["eid"]
            xyz_steps.append((idx, tgt))
        else:
            return None, "unknown_op:" + str(op)
        refs.append(ref)
    return {"ents": ents, "locks": locks, "refs": refs,
            "xyz": xyz_steps}, None
