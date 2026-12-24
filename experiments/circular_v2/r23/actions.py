"""Enumerate and apply local actions (summons, effects, triggers, extra)."""
from . import effect_parse as EP
from . import extra as EX
from . import matching as M
from . import demands as DM
from . import supplies as SUP
from . import triggers as TRG
from .state import find_inst, free_mzone, normal_slots, put_in_zone

_ACTIVE = {"activate", "ignition", "quick"}
_SRC_ZONES = ("hand", "mzone", "emz", "szone", "fzone", "pzone", "grave",
              "removed")



from .actions_common import (_finalize, _can_self_summon_action, _mark_hopt,
                             _post_place, _relocate, _trap_ok, _zone_of)
from .actions_apply import apply_action


def enumerate_actions(state, ctx=None):
    if state.pending:
        out = []
        for p in state.pending:
            act = TRG.trigger_action(state, p)
            if act is None:
                continue
            eff = act["eff"]
            hk = eff.get("hopt_key")
            if hk and hk in state.hopt:
                continue
            if not DM.conditions_ok(state, eff):
                continue
            if not DM.demands_feasible(state, eff, act):
                continue
            if not DM.supplies_feasible(state, eff, act):
                continue
            out.append(act)
        out.append({"type": "skip_pending"})
        return out
    acts = []
    # normal summon
    if normal_slots_with_static(state) > 0 and len(state.mzone) < 5:
        for inst in state.hand:
            f = inst["ident"]["flags"]
            if not f.get("monster") or f.get("extra_deck"):
                continue
            if f.get("ritual"):
                continue
            lv = inst["ident"].get("level") or 0
            if lv < 1 or lv > 4:
                continue
            if not DM.summon_allowed(state, inst["ident"], "mzone"):
                continue
            acts.append({"type": "normal_summon", "inst_uid": inst["uid"],
                         "cid": inst["cid"]})
    # trap setting from hand
    if len(state.szone) < 5:
        for inst in state.hand:
            if inst["ident"]["flags"].get("trap"):
                acts.append({"type": "set_trap", "inst_uid": inst["uid"],
                             "cid": inst["cid"]})
    # continuous/field spell activation from hand
    for inst in state.hand:
        fl = inst["ident"]["flags"]
        if not fl.get("spell"):
            continue
        if not (fl.get("field_spell") or fl.get("continuous")):
            continue
        cs = EP.card_semantics(inst["cid"])
        ok = False
        for eff in cs["effects"]:
            if eff.get("trigger_like"):
                continue
            if eff.get("kind") not in ("field", "continuous", "activate"):
                continue
            if "hand" in (eff.get("zones") or []):
                ok = True
                break
        if ok:
            acts.append({"type": "activate_place", "inst_uid": inst["uid"],
                         "cid": inst["cid"]})
    # card effect activation
    for z in _SRC_ZONES:
        for inst in getattr(state, z):
            if inst.get("token") or inst.get("cid", 0) <= 0:
                continue
            cs = EP.card_semantics(inst["cid"])
            for eff in cs["effects"]:
                hk = eff.get("hopt_key")
                if _can_self_summon_action(state, inst, eff, z, hk):
                    acts.append({"type": "activate", "inst_uid": inst["uid"],
                                 "cid": inst["cid"], "eid": eff.get("eid"),
                                 "eff": eff, "zone": z})
    # extra deck summons
    for cid, n in sorted(state.extra.items()):
        if n <= 0:
            continue
        cs = EP.card_semantics(cid)
        if not DM.summon_allowed(state, cs["identity"], "extra"):
            continue
        sets = EX.material_sets(state, cid, cs.get("materials"), limit=3)
        for combo in sets:
            uids = [x["uid"] for x in combo]
            if len(state.emz) < 1:
                to_zone = "emz"
            elif len(state.mzone) < 5:
                to_zone = "mzone"
            else:
                continue
            acts.append({"type": "extra_summon", "cid": int(cid),
                         "uids": uids, "to_zone": to_zone})
    return acts


def normal_slots_with_static(state):
    ex, _ = DM.static_flags(state)
    return normal_slots(state) + ex
