"""Effective-expansion capability predicate and resource accounting."""
from experiments.circular_v2.r23 import actions as AC

from . import patches
from .cap_common import (EFFECTIVE_SUPPLY, TERMINAL_SUPPLY, ZONES_FIELD,
                         _has_kind, _sem, _usable_effect)
from .cap_extra import _extra_effectful, terminal_resources


def _effective_action_supply(eff):
    for s in eff.get("supplies") or ():
        k = s.get("kind")
        if k in TERMINAL_SUPPLY:
            return True
        if k in EFFECTIVE_SUPPLY:
            if k == "send_to_grave" and not any(
                    z in ("deck", "extra") for z in (s.get("zones") or [])):
                continue
            return True
    return False


def capability(state):
    acts = AC.enumerate_actions(state)
    action_ev = []
    for a in acts or ():
        t = a.get("type")
        if t == "activate":
            eff = a.get("eff") or {}
            if _effective_action_supply(eff):
                action_ev.append({"type": t, "cid": a.get("cid"),
                                  "eid": a.get("eid")})
        elif t == "extra_summon":
            info = _extra_effectful(state, a["cid"])
            if info is not None:
                action_ev.append({"type": "extra_summon", "cid": a["cid"],
                                  "materials": a.get("uids")})
    extra = []
    for cid, n in sorted(state.extra.items()):
        if n <= 0:
            continue
        info = _extra_effectful(state, cid)
        if info is not None:
            extra.append(info)
    term = terminal_resources(state)
    field_power = []
    for z in ("mzone", "emz"):
        for inst in getattr(state, z):
            if inst.get("token") or not inst.get("faceup"):
                continue
            ident = inst["ident"]
            special = inst.get("prov") in (
                "self_summoned", "summoned", "extra_summoned") or \
                inst.get("origin_extra")
            if special and ident["flags"].get("effect"):
                field_power.append({"cid": inst["cid"], "zone": z,
                                    "reason": "special_summoned_value"})
            elif int(ident.get("atk") or 0) >= 2500 and (
                    ident["flags"].get("effect") or
                    ident["flags"].get("extra_deck")):
                field_power.append({"cid": inst["cid"], "zone": z,
                                    "reason": "field_value"})
    extra_normal = False
    if state.extra_normal > 0 or patches._static_extra(state) > 0:
        for inst in state.hand:
            f = inst["ident"]["flags"]
            lv = inst["ident"].get("level") or 0
            if f.get("monster") and not f.get("extra_deck") and 1 <= lv <= 4:
                extra_normal = True
                break
    eff = bool(term or extra or action_ev or extra_normal or field_power)
    return {
        "effective": eff,
        "terminal": term,
        "extra": extra,
        "field_power": field_power,
        "actions": action_ev,
        "extra_normal": extra_normal,
        "pending": len(state.pending or ()),
        "cap_count": len(term) + len(extra) + len(action_ev) +
        len(field_power) + (1 if extra_normal else 0),
    }


def is_effective(state):
    return capability(state)["effective"]
