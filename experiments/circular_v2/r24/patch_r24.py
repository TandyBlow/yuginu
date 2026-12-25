"""R24 runtime overlay over the R23.1 simulator.

Fixes: supply-granted extra normal summons (flags.extra_normal_effects) were
visible to capability accounting but not enumerated as normal_summon actions.
"""
from experiments.circular_v2.r23 import actions as AC
from experiments.circular_v2.r23 import demands as DM
from experiments.circular_v2.r231 import patches
from experiments.circular_v2.r231.patch_locks import _lock_allows, _normal_slots

_WRAPPED = False


def _augment(state, acts):
    if state.pending:
        return acts
    if _normal_slots(state) <= 0 or len(state.mzone) >= 5:
        return acts
    if any(a.get("type") in ("normal_summon", "tribute_summon")
           for a in acts):
        return acts
    for inst in state.hand:
        f = inst["ident"]["flags"]
        if not f.get("monster") or f.get("extra_deck") or f.get("ritual"):
            continue
        lv = inst["ident"].get("level") or 0
        if not (1 <= lv <= 4):
            continue
        if not DM.summon_allowed(state, inst["ident"], "mzone"):
            continue
        if not _lock_allows(state, inst["ident"], "mzone", normal=True):
            continue
        acts.append({"type": "normal_summon", "inst_uid": inst["uid"],
                     "cid": inst["cid"]})
    return acts


def terminal_resources_emz(state):
    """terminal_resources that also accepts mzone effects on emz monsters."""
    from experiments.circular_v2.r231 import cap_common as CC
    from experiments.circular_v2.r231 import capability as CAP
    out = []
    for z in ("mzone", "emz", "szone", "fzone"):
        for inst in getattr(state, z):
            if inst.get("token") or inst.get("cid", 0) <= 0:
                continue
            if not inst.get("faceup") and z in ("mzone", "emz"):
                continue
            cs = patches._semantics(inst["cid"])
            cdesc = (cs.get("identity") or {}).get("desc") or ""
            for e in cs.get("effects") or ():
                kind = e.get("kind")
                ezs = e.get("zones") or []
                if ezs and z not in ezs and not (
                        z == "emz" and "mzone" in ezs):
                    continue
                if kind == "trigger_like":
                    continue
                if ("不能作为" in cdesc or "不能攻击" in cdesc) and all(
                        s.get("kind") == "interaction"
                        for s in e.get("supplies") or ()):
                    continue
                kinds = {s.get("kind") for s in e.get("supplies") or ()}
                if kind in ("field", "continuous", "single", "passive"):
                    if kinds & CC.TERMINAL_SUPPLY:
                        out.append({"cid": inst["cid"], "zone": z,
                                    "eid": e.get("eid"),
                                    "reason": "passive"})
                elif e.get("active") and kinds & CC.TERMINAL_SUPPLY:
                    from experiments.circular_v2.r23 import demands as DM
                    if DM.conditions_ok(state, e) and \
                            DM.demands_feasible(state, e, inst) and \
                            DM.supplies_feasible(state, e, inst):
                        out.append({"cid": inst["cid"], "zone": z,
                                    "eid": e.get("eid"),
                                    "reason": "active"})
    return out


def install():
    global _WRAPPED
    patches.install()
    if _WRAPPED:
        return
    orig = AC.enumerate_actions

    def _enum(state, ctx=None):
        return _augment(state, orig(state, ctx))
    AC.enumerate_actions = _enum
    from experiments.circular_v2.r231 import capability as CAP
    CAP.terminal_resources = terminal_resources_emz
    _WRAPPED = True
