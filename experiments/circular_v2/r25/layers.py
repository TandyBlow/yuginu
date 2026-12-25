"""Layer a R24 state/record with V2 capabilities and resource evidence."""
from collections import Counter

from . import cap_cache as CC
from . import impedance as IM

_FIELD = ("LOCATION_MZONE", "LOCATION_SZONE", "LOCATION_ONFIELD",
          "LOCATION_EMZONE")
_INTERFERE = ("negate", "removal", "erase", "grave_banish", "discard",
              "lock", "protection")


def _cids(zone):
    return [int(x.get("cid")) for x in (zone or ())
            if isinstance(x, dict) and x.get("cid")]


def _ranges(c):
    return c.extra.get("ranges") or []


def _hand_interference_cap(c):
    if c.kind not in _INTERFERE:
        return False
    rs = _ranges(c)
    if any("LOCATION_HAND" in r for r in rs):
        return True
    if not rs and c.state in ("conditional_on_event", "activatable_now") \
            and any("CHAINING" in e for e in (c.response_events or ())):
        return True
    return False


def card_caps_field(cid):
    out = []
    for c in CC.caps_for(cid):
        rs = _ranges(c)
        if not rs or any(any(f in r for f in _FIELD) for r in rs):
            out.append(c)
    return out


def card_caps_grave(cid):
    return [c for c in CC.caps_for(cid)
            if any("LOCATION_GRAVE" in r for r in _ranges(c))]


def card_caps_hand(cid):
    out = []
    for c in CC.caps_for(cid):
        if _hand_interference_cap(c):
            out.append(c)
        elif any("LOCATION_HAND" in r for r in _ranges(c)) \
                and c.kind in ("recovery", "resource"):
            out.append(c)
    return out


def _vec(caps):
    return IM.count_terminal(caps)


def eval_record(rec, init_hand, roles=None):
    st = rec.get("state")
    if st is None:
        return {}
    mzone = _cids(st.mzone) + _cids(st.emz)
    szone = _cids(st.szone) + _cids(st.fzone)
    grave = _cids(st.grave)
    hand = _cids(st.hand)
    field_caps = [c for cid in mzone for c in card_caps_field(cid)]
    back_caps = [c for cid in szone for c in card_caps_field(cid)]
    grave_caps = [c for cid in grave for c in card_caps_grave(cid)]
    hand_caps = [c for cid in hand for c in card_caps_hand(cid)]
    fv = _vec(field_caps)
    bv = _vec(back_caps)
    gv = _vec(grave_caps)
    hv = _vec(hand_caps)
    acts = [a.get("type") for a in (rec.get("actions") or ())]
    init = Counter(int(x) for x in init_hand)
    final_hand = Counter(hand)
    consumed = init - final_hand
    retained = final_hand
    generated = Counter(mzone + szone + grave) - init
    starters = (roles or {}).get("starter", [])
    ext = (roles or {}).get("extender", [])
    follow_cards = set(starters) | set(ext)
    follow_up = any(cid in follow_cards for cid in hand) \
        or (hv["impedance_units"] + hv["discard_effect_units"]
            + hv["lock_units"] + hv["protection_units"]) > 0 \
        or (fv["recovery_units"] + bv["recovery_units"]
            + gv["recovery_units"] + hv["recovery_units"]) > 0
    effect_activation = any(t in ("activate", "trigger") for t in acts)
    resource_conversion = bool(acts)
    concrete_imp = (fv["impedance_units"] + bv["impedance_units"]
                    + gv["impedance_units"])
    concrete_any = concrete_imp + sum(
        x.get(k, 0) for x in (fv, bv, gv)
        for k in ("direct_win_units", "lock_units", "protection_units",
                  "recovery_units"))
    hand_interference = (hv["impedance_units"] + hv["discard_effect_units"]
                         + hv["lock_units"] + hv["protection_units"])
    return {
        "initial_hand_count": len(init_hand),
        "initial_hand": [int(x) for x in init_hand],
        "retained_hand": sorted(retained.elements()),
        "retained_hand_count": len(hand),
        "consumed": sorted(consumed.elements()),
        "consumed_count": sum(consumed.values()),
        "newly_generated": sorted(generated.elements()),
        "newly_generated_count": sum(generated.values()),
        "field_cids": mzone, "backrow_cids": szone, "grave_cids": grave,
        "field_impedance_units": fv["impedance_units"],
        "backrow_impedance_units": bv["impedance_units"],
        "grave_impedance_units": gv["impedance_units"],
        "field_discard_units": fv["discard_effect_units"],
        "field_erase_units": fv["erase_units"] + bv["erase_units"],
        "field_protection_units": fv["protection_units"] + bv["protection_units"],
        "field_lock_units": fv["lock_units"] + bv["lock_units"],
        "field_recovery_units": fv["recovery_units"] + bv["recovery_units"],
        "grave_recovery_units": gv["recovery_units"],
        "hand_interference_units": hand_interference,
        "hand_impedance_units": hv["impedance_units"],
        "hand_recovery_units": hv["recovery_units"],
        "concrete_terminal_impedance": concrete_imp,
        "concrete_terminal_any": concrete_any,
        "direct_win_units": fv["direct_win_units"] + bv["direct_win_units"]
        + gv["direct_win_units"] + hv["direct_win_units"],
        "effect_activation": effect_activation,
        "resource_conversion": resource_conversion,
        "follow_up": bool(follow_up),
        "action_types": acts,
        "depth": rec.get("depth"),
    }


def eval_hand_records(records, init_hand, roles=None):
    rows = [eval_record(r, init_hand, roles) for r in records
            if not r.get("path_stochastic")]
    rows = [r for r in rows if r]
    if not rows:
        return {"records": 0, "max_concrete_impedance": 0,
                "max_hand_interference": 0, "max_concrete_any": 0,
                "effect_activation": False, "resource_conversion": False,
                "follow_up": False, "concrete_terminal_capability": False,
                "hand_interference": False, "direct_win": False}
    return {
        "records": len(rows),
        "max_concrete_impedance": max(r["concrete_terminal_impedance"]
                                      for r in rows),
        "max_hand_interference": max(r["hand_interference_units"]
                                     for r in rows),
        "max_concrete_any": max(r["concrete_terminal_any"] for r in rows),
        "max_retained_hand": max(r["retained_hand_count"] for r in rows),
        "max_newly_generated": max(r["newly_generated_count"] for r in rows),
        "effect_activation": any(r["effect_activation"] for r in rows),
        "resource_conversion": any(r["resource_conversion"] for r in rows),
        "follow_up": any(r["follow_up"] for r in rows),
        "concrete_terminal_capability": any(
            r["concrete_terminal_impedance"] > 0 or r["concrete_terminal_any"] > 0
            for r in rows),
        "hand_interference": any(r["hand_interference_units"] > 0
                                 for r in rows),
        "direct_win": any(r["direct_win_units"] > 0 for r in rows),
        "best_record": max(rows, key=lambda r: (
            r["concrete_terminal_impedance"], r["hand_interference_units"],
            r["concrete_terminal_any"], r["retained_hand_count"])),
    }
