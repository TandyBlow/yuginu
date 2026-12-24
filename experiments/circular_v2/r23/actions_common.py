"""Shared action helpers for R23 enumerate/apply."""
from . import demands as DM
from . import triggers as TRG
from .state import find_inst, put_in_zone

_ACTIVE = {"activate", "ignition", "quick"}
def _zone_of(state, uid):
    z, inst = find_inst(state, uid)
    return z, inst


def _trap_ok(state, inst, eff, zone):
    flags = inst["ident"]["flags"]
    if not flags.get("trap"):
        return True
    if zone == "szone":
        return DM.trap_ready(state, inst)
    if zone == "hand":
        return ("hand" in (eff.get("zones") or [])) and \
            not eff.get("needs_prior_set")
    return False


def _can_self_summon_action(state, inst, eff, zone, hopt):
    if not eff.get("active"):
        return False
    if eff.get("kind") not in _ACTIVE and not any(
            s.get("kind") == "self_summon" for s in eff.get("supplies") or ()):
        return False
    if not eff.get("supplies"):
        return False
    if eff.get("zones") and zone not in eff["zones"] and not (
            zone == "emz" and "mzone" in eff["zones"]):
        return False
    if hopt and hopt in state.hopt:
        return False
    if not DM.conditions_ok(state, eff):
        return False
    if not _trap_ok(state, inst, eff, zone):
        return False
    if not DM.demands_feasible(state, eff, inst):
        return False
    if not DM.supplies_feasible(state, eff, inst):
        return False
    return True


def _mark_hopt(state, eff):
    hk = eff.get("hopt_key")
    if hk:
        state.hopt.add(hk)


def _finalize(st):
    evs = st.events
    st.events = []
    st.pending = TRG.collect(st, evs)
    if not st.pending:
        st.events = []
    return st


def _post_place(st, uid, eff):
    z, inst = find_inst(st, uid)
    if inst is None:
        return
    flags = inst["ident"]["flags"]
    kind = eff.get("kind")
    if flags.get("spell"):
        if flags.get("field_spell") or kind == "field":
            if z != "fzone":
                _relocate(st, z, inst, "fzone")
        elif flags.get("continuous") or flags.get("equip"):
            if z not in ("szone", "fzone"):
                inst["faceup"] = True
                _relocate(st, z, inst, "szone")
        else:
            if z in ("hand", "szone", "fzone"):
                _relocate(st, z, inst, "grave")
    elif flags.get("trap"):
        if flags.get("continuous") or kind == "continuous":
            if z == "hand":
                inst["faceup"] = True
                _relocate(st, z, inst, "szone")
        else:
            if z in ("hand", "szone"):
                _relocate(st, z, inst, "grave")


def _relocate(st, z, inst, to_zone):
    if z.startswith("opp_"):
        st.opp[z[4:]] = [x for x in st.opp[z[4:]]
                         if x["uid"] != inst["uid"]]
    elif z in ("hand", "mzone", "emz", "szone", "fzone", "pzone", "grave",
               "removed"):
        setattr(st, z, [x for x in getattr(st, z)
                        if x["uid"] != inst["uid"]])
    put_in_zone(st, inst, to_zone)
