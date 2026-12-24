"""Tribute/normal summon, fusion gate and enumerate/apply wrappers."""
from itertools import combinations

from experiments.circular_v2.r23 import actions as AC
from experiments.circular_v2.r23 import identity as ID
from experiments.circular_v2.r23 import matching as M
from experiments.circular_v2.r23 import state as ST

from .patch_locks import _filter_locks, _lock_allows, _normal_slots
from .patch_state import _ORIG


def _tribute_actions(state, acts):
    if _normal_slots(state) <= 0 or len(state.mzone) >= 5:
        return acts
    existing = {a["inst_uid"] for a in acts
                if a.get("type") in ("normal_summon", "tribute_summon")}
    if len(state.mzone) < 1:
        return acts
    for inst in state.hand:
        f = inst["ident"]["flags"]
        if not f.get("monster") or f.get("extra_deck") or f.get("ritual"):
            continue
        lv = inst["ident"].get("level") or 0
        if lv < 5:
            continue
        if inst["uid"] in existing:
            continue
        need = 1 if lv <= 6 else 2
        if len(state.mzone) < need:
            continue
        if not _lock_allows(state, inst["ident"], "mzone", normal=True):
            continue
        pool = state.mzone[:4]
        for comb in combinations(pool, need):
            acts.append({"type": "tribute_summon", "inst_uid": inst["uid"],
                         "cid": inst["cid"],
                         "uids": [x["uid"] for x in comb]})
            break
    return acts


def _apply_tribute(state, act):
    s2 = state.clone()
    uid = act["inst_uid"]
    z, inst = ST.find_inst(s2, uid)
    if inst is None or z != "hand" or len(s2.mzone) >= 5:
        return []
    for tu in act.get("uids") or ():
        tz, ti = ST.find_inst(s2, tu)
        if ti is None or tz not in ("mzone", "emz"):
            return []
        setattr(s2, tz, [x for x in getattr(s2, tz)
                         if x["uid"] != tu])
        ti["prov"] = "tribute"
        ti["faceup"] = True
        s2.grave.append(ti)
        s2.events.append(M.event(ti, "RELEASE", cause="tribute"))
        s2.events.append(M.event(ti, "TO_GRAVE", cause="tribute"))
    s2.hand = [x for x in s2.hand if x["uid"] != uid]
    inst["faceup"] = True
    inst["enter_turn"] = s2.turn
    inst["prov"] = "tribute_summoned"
    s2.mzone.append(inst)
    if s2.normal_used == 0:
        s2.normal_used = 1
    elif s2.extra_normal > 0:
        s2.extra_normal -= 1
    else:
        s2.flags["static_extra_normal_used"] = \
            int(s2.flags.get("static_extra_normal_used") or 0) + 1
    s2.flags["tribute_summons"] = int(s2.flags.get("tribute_summons") or 0) + 1
    s2.events.append(M.event(inst, "SUMMON_SUCCESS", cause="tribute"))
    return [AC._finalize(s2)]


def _apply_normal(state, act):
    out = _ORIG["apply_action"](state, act, cap=3)
    for s2 in out:
        if state.normal_used >= 1 and state.extra_normal <= 0:
            s2.flags["static_extra_normal_used"] = \
                int(s2.flags.get("static_extra_normal_used") or 0) + 1
    return out


def _fusion_allowed(state, cid):
    ident = ID.identity(cid)
    if not ident["flags"].get("fusion"):
        return True
    for z in ("hand", "mzone", "emz", "szone", "fzone", "grave"):
        for inst in getattr(state, z):
            if inst.get("cid", 0) <= 0 or int(inst["cid"]) == int(cid):
                continue
            fl = inst["ident"]["flags"]
            if fl.get("extra_deck"):
                continue
            if not (fl.get("spell") or fl.get("trap") or fl.get("monster")):
                continue
            desc = inst["ident"].get("desc") or ""
            if "融合召唤" in desc or "融合怪兽" in desc:
                return True
    return False


def _enumerate(state, ctx=None):
    acts = _ORIG["enumerate_actions"](state, ctx)
    # normal slot availability incl. static extra normal
    if _normal_slots(state) <= 0:
        acts = [a for a in acts if a.get("type") not in
                ("normal_summon", "tribute_summon")]
    acts = _filter_locks(state, acts)
    acts = _tribute_actions(state, acts)
    acts = [a for a in acts if not (
        a.get("type") == "extra_summon" and
        not _fusion_allowed(state, a["cid"]))]
    return acts


def _apply(state, act, cap=3):
    t = act.get("type")
    if t == "tribute_summon":
        return _apply_tribute(state, act)
    if t == "normal_summon":
        return _apply_normal(state, act)
    out = _ORIG["apply_action"](state, act, cap=cap)
    # strip locks that our lock predicate rejects? keep state consistent
    return out
