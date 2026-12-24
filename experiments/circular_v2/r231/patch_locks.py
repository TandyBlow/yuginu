"""Locks, static extra normal, text conditions and action filtering."""
from itertools import combinations

from experiments.circular_v2.r23 import demands as DM
from experiments.circular_v2.r23 import identity as ID
from experiments.circular_v2.r23 import state as ST
from experiments.circular_v2.r23 import v2_extra as V2X

from .patch_sem import _semantics


def _static_extra(state):
    ex, _ = DM.static_flags(state)
    grants = ex + int(state.flags.get("extra_normal_effects") or 0)
    used = int(state.flags.get("static_extra_normal_used") or 0)
    return max(0, grants - used)


def _normal_slots(state):
    return ST.normal_slots(state) + _static_extra(state)


def _lock_allows(state, ident, zone, special=False, normal=False):
    for lk in state.locks:
        kind = lk.get("kind")
        if special and kind == "cannot_special_summon":
            if lk.get("fn") is None:
                return False
            r = V2X.eval_lock_allowed(lk, ident, zone)
            if r is False:
                return False
        if normal and kind == "cannot_normal_summon":
            if lk.get("fn") is None:
                return False
            # 照魔师类上级召唤封锁只影响 tribute summon
            fn_name = lk.get("fn_name") or ""
            if "summon" in fn_name:
                continue
            if V2X.eval_lock_allowed(lk, ident, zone) is False:
                return False
    return True


def _is_special_action(act):
    if act.get("type") == "extra_summon":
        return True
    eff = act.get("eff") or {}
    if act.get("type") in ("activate", "trigger"):
        for s in eff.get("supplies") or ():
            if s.get("kind") in ("self_summon", "summon"):
                return True
    return False


def _opp_active(state):
    if state.flags.get("opponent_window"):
        return True
    opp = state.opp
    return any(opp.get(z) for z in ("mzone", "szone", "grave", "hand",
                                    "removed"))


_PROACTIVE = {"self_summon", "summon", "search", "to_hand",
              "send_to_grave", "tokens", "destroy", "banish", "steal",
              "place_field", "set", "equip"}


def _text_conditions_ok(state, desc):
    if not desc:
        return True
    om = len(state.opp.get("mzone") or ())
    sm = len(state.mzone) + len(state.emz)
    if "对方场上的怪兽数量比自己场上的怪兽多" in desc and not om > sm:
        return False
    if "只有对方场上才有怪兽存在" in desc and not (sm == 0 and om > 0):
        return False
    if "对方场上有怪兽存在" in desc and not om > 0:
        return False
    if "自己场上没有怪兽存在的场合" in desc and sm > 0:
        return False
    return True


def _filter_locks(state, acts):
    out = []
    for a in acts:
        t = a.get("type")
        if t == "activate":
            inst = ST.find_inst(state, a.get("inst_uid"))[1]
            eff = a.get("eff") or {}
            if inst is not None and a.get("zone") == "hand" and \
                    not _opp_active(state):
                fl = inst["ident"]["flags"]
                kinds = {s.get("kind") for s in eff.get("supplies") or ()}
                if fl.get("trap"):
                    continue
                if fl.get("monster") and not (kinds & _PROACTIVE):
                    continue
                if fl.get("spell") and eff.get("kind") == "quick":
                    continue
            if inst is not None and eff.get("kind") == "quick" and \
                    a.get("zone") not in ("hand",):
                d = (inst["ident"].get("desc") or "")
                if "对方回合" in d and "自己·对方回合" not in d and \
                        "自己・对方回合" not in d and \
                        "对方回合也能" not in d and \
                        not state.flags.get("opponent_window"):
                    continue
        if t in ("activate", "extra_summon", "normal_summon"):
            inst = ST.find_inst(state, a.get("inst_uid"))[1] if \
                a.get("inst_uid") is not None else None
            if inst is None and t == "extra_summon":
                cid = a.get("cid")
                ident = _semantics(cid).get("identity") or {}
                desc = ident.get("desc") or ""
            elif inst is not None:
                desc = inst["ident"].get("desc") or ""
            else:
                desc = ""
            if not _text_conditions_ok(state, desc):
                continue
        if t == "normal_summon":
            ident = ID.identity(a.get("cid"))
            if not _lock_allows(state, ident, "mzone", normal=True):
                continue
        elif _is_special_action(a):
            zone = "extra" if t == "extra_summon" else (
                a.get("zone") or "mzone")
            ident = ID.identity(a.get("cid"))
            if t == "extra_summon":
                cs = _semantics(a["cid"])
                ident = cs.get("identity") or ident
            if not _lock_allows(state, ident, zone, special=True):
                continue
        if t == "activate":
            inst = ST.find_inst(state, a.get("inst_uid"))[1]
            ident = inst["ident"] if inst is not None else ID.identity(
                a.get("cid"))
            zone = a.get("zone") or "hand"
            if any(lk.get("kind") == "cannot_activate" and
                   lk.get("resolved_on_action") and
                   V2X.eval_lock_allowed(lk, ident, zone) is False
                   for lk in state.locks):
                continue
        out.append(a)
    return out
