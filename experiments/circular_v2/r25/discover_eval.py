"""Evaluate an abstract discovery state with V2 terminal capabilities."""
from . import impedance as IM
from . import layers as LY


def evaluate(s, providers=None, roles_for=None):
    field = [cid for cid in s["field"] if s["field"][cid] > 0]
    back = [cid for cid in s["backrow"] if s["backrow"][cid] > 0]
    grave = [cid for cid in s["grave"] if s["grave"][cid] > 0]
    hand = [cid for cid in s["hand"] if s["hand"][cid] > 0]
    fc = [c for cid in field for c in LY.card_caps_field(cid)]
    bc = [c for cid in back for c in LY.card_caps_field(cid)]
    gc = [c for cid in grave for c in LY.card_caps_grave(cid)]
    hc = [c for cid in hand for c in LY.card_caps_hand(cid)]
    allc = fc + bc
    fv = IM.count_terminal(allc)
    gv = IM.count_terminal(gc)
    hv = IM.count_terminal(hc)
    ready = [c for c in allc if c.state in (
        "activatable_now", "conditional_on_event", "realized")]
    rv = IM.count_terminal(ready)
    win = sum(1 for c in allc + gc + hc if c.kind == "direct_win")
    prot = sum(1 for c in allc if c.kind == "protection")
    lock = sum(1 for c in allc + gc + hc if c.kind == "lock")
    rec = sum(1 for c in allc + gc + hc if c.kind == "recovery")
    cov = 0
    if providers:
        have = set(field) | set(back) | set(grave)
        cov = sum(1 for x in providers if x in have)
    return {
        "field_cids": field, "backrow_cids": back, "grave_cids": grave,
        "hand_cids": hand,
        "field_impedance": fv["impedance_units"],
        "field_negate": fv["negate_units"],
        "field_removal": fv["removal_units"],
        "field_erase": fv["erase_units"],
        "field_grave_banish": fv["grave_banish_units"],
        "ready_impedance": rv["impedance_units"],
        "grave_impedance": gv["impedance_units"],
        "hand_interference": hv["impedance_units"]
        + hv["discard_effect_units"],
        "discard_units": fv["discard_effect_units"]
        + gv["discard_effect_units"],
        "discard_cards": fv["discard_cards_known"]
        + gv["discard_cards_known"],
        "protection_units": prot, "lock_units": lock,
        "recovery_units": rec, "direct_win_units": win,
        "provider_coverage": cov, "providers_total": len(providers or ()),
        "pending_events_required": sum(
            1 for c in ready if c.state == "conditional_on_event"),
        "assumptions": list(s["assumptions"]),
        "steps": list(s["steps"]), "depth": len(s["steps"]),
    }
