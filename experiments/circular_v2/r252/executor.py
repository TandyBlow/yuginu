"""Apply concrete R25.2 plan steps to an entity-aware World."""
from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r251 import materials as MT
from experiments.circular_v2.r251 import procedures as PR

from . import grant_rule as GR
from . import schema as S
from .executor_effect import (apply_schema, _entity, _exists,
                               _mzone_space, _pay_cost, _trigger_ok)

def apply_normal(world, step):
    cid = int(step["card"])
    if world.normal_used:
        return None, "normal_used"
    ent = _entity(world, cid, ["HAND"])
    if ent is None:
        return None, "card_not_in_hand"
    if not C.is_monster(cid) or C.is_extra(cid) or C.level(cid) > 4:
        return None, "not_normal_summonable"
    if world.emz_count() >= 5 or len(world.zones["MZONE"]) >= 5:
        return None, "mzone_full"
    ns = world.clone()
    e = ns.ents[ent["eid"]]
    ns.move(e["eid"], "MZONE", normal=True, summoned=True)
    ns.normal_used = True
    ns.last_events = []
    ns.emit("EVENT_SUMMON_SUCCESS", cid, e["eid"])
    ns.emit("EVENT_NORMAL_SUMMON", cid, e["eid"])
    ns.emit("EVENT_SUMMON", cid, e["eid"])
    ns.steps.append({"op": "normal_summon", "card": cid,
                     "eid": e["eid"]})
    return ns, None

def _add_grants(ns, target_eid, material_eids):
    target_cid = ns.ents[target_eid]["cid"]
    for meid in material_eids:
        mcid = ns.ents[meid]["cid"]
        if not S.grant_source(mcid) or not GR.grant_target_ok(mcid, target_cid):
            continue
        for c in GR.grant_sources(mcid):
            ns.granted.append({"target": target_cid, "target_eid": target_eid,
                               "source": mcid, "source_eid": meid,
                               "cap": c.kind, "mode": c.negate_mode,
                               "scope": c.negate_scope,
                               "hardness": c.hardness})

def apply_xyz(world, step):
    target = int(step["target"])
    mats = [int(x) for x in step.get("materials") or ()]
    if len(mats) != len(set(mats)):
        return None, "duplicate_material"
    tent = _entity(world, target, ["EXTRA"])
    if tent is None:
        return None, "target_not_in_extra"
    spec = PR.procedure(target)
    if spec.get("kind") != "xyz":
        return None, "not_xyz_procedure"
    chosen = []
    for cid in mats:
        ent = next((world.ents[e] for e in world.zones["MZONE"]
                    if world.ents[e]["cid"] == cid
                    and e not in [x["eid"] for x in chosen]), None)
        if ent is None:
            return None, "material_absent:%s" % cid
        chosen.append(ent)
    res = MT.check(target, [{"cid": e["cid"]} for e in chosen], limit=8, spec=spec)
    if not res.get("legal"):
        return None, "materials_illegal"
    if spec.get("level") and any(C.level(e["cid"]) != spec["level"] for e in chosen):
        return None, "material_level"
    if spec.get("count") and len(chosen) != spec["count"]:
        return None, "material_count"
    if len(world.zones["MZONE"]) - len(chosen) + 1 > 6:
        return None, "mzone_full"
    ns = world.clone()
    ns.last_events = []
    meids = [e["eid"] for e in chosen]
    for eid in meids:
        ns.zones["MZONE"].remove(eid)
        ns.emit("EVENT_BE_MATERIAL", ns.ents[eid]["cid"], eid)
    ns.zones["EXTRA"].remove(tent["eid"])
    ns.ents[tent["eid"]].update({"zone": "MZONE", "mats": meids,
                                 "mats_cids": mats, "summon_type": "xyz"})
    ns.zones["MZONE"].append(tent["eid"])
    ns.emit("EVENT_SPSUMMON", target, tent["eid"])
    ns.emit("EVENT_SPSUMMON_SUCCESS", target, tent["eid"])
    ns.emit("EVENT_XYZ_SUMMON", target, tent["eid"])
    _add_grants(ns, tent["eid"], meids)
    ns.steps.append({"op": "xyz_summon", "target": target,
                     "materials": mats, "target_eid": tent["eid"]})
    return ns, None

def run_step(world, step):
    op = step.get("op")
    if op == "normal_summon":
        return apply_normal(world, step)
    if op == "xyz_summon":
        return apply_xyz(world, step)
    if op in ("activate", "trigger"):
        schema = S.schema_for(step["card"], step["effect"])
        if schema is None:
            return None, "schema_missing"
        return apply_schema(world, schema, step)
    return None, "unknown_op:" + str(op)

def check_goal(world, goal):
    target = int(goal["target"])
    ent = next((e for e in world.zone("MZONE") if e["cid"] == target), None)
    if ent is None:
        return False, "target_not_on_field"
    level = goal.get("goal_level") or "G3"
    if level in ("G2", "G3"):
        mat_codes = [world.ents[e]["cid"] for e in ent.get("mats") or ()]
        cond = goal.get("material_card")
        if cond is not None and int(cond) not in mat_codes:
            return False, "required_material_absent"
        gf = goal.get("material_filter")
        if gf and not any(S.matches_filter(c, gf) for c in mat_codes):
            return False, "material_filter_failed"
    if level == "G3":
        gb = int(goal.get("granted_by"))
        ok = any(g["target"] == target and g["source"] == gb and
                 g.get("cap") == "negate" for g in world.granted)
        if not ok:
            return False, "granted_negate_absent"
    return True, "ok"
