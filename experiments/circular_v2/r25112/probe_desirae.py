"""P1 real-engine probe: Desirae 82135803 link-rating negate, equips, once/turn."""
import json

from experiments.circular_v2.r25112 import engine_probe_lib as EL
from experiments.circular_v2.r25112 import runtime as RT

HAND = (1, 0, 0, 0)
OPP_MZONE = [{"code": EL.ASH, "position": 1, "sequence": 0},
             {"code": EL.MAXXC, "position": 1, "sequence": 1}]


from experiments.circular_v2.r25112.probe_desirae_setup import (
    _basic_route, requiem_equip_setup)


def _activate_desirae(d, opp_codes, choose_combined=True):
    raw, _ = d.raw()
    labs0 = EL.labels(raw)
    ch = EL.find(raw, "activate:c%d" % EL.DESIRAE)
    out = {"offered": ch is not None, "labels_before": labs0[:14],
           "trace": [], "selection_labels": None, "selected": None,
           "combined_two_offered": None, "second_offered": None,
           "targets": list(opp_codes)}
    if ch is None:
        return out
    ev0 = len(d.session.events)
    d.respond(ch, "activate_desirae")
    for _ in range(30):
        if d.ev.get("kind") != "prompt":
            break
        p = d.ev["prompt"]
        raw2, _ = d.raw()
        labs = EL.labels(raw2)
        name = p["name"]
        if name == "SELECT_IDLECMD":
            break
        if name == "SELECT_CARD":
            out["selection_labels"] = labs[:20]
            combined = next((c for c in raw2 if all(
                ("c%d" % oc) in c["label"] for oc in opp_codes)), None)
            out["combined_two_offered"] = combined is not None
            if choose_combined and combined is not None:
                pick = combined
            else:
                pick = next((c for c in raw2 if any(
                    ("c%d" % oc) in c["label"] for oc in opp_codes)), None) \
                    or raw2[0]
            out["selected"] = pick["label"]
            d.respond(pick, "select_faceup")
            out["trace"].append({"prompt": name, "choice": pick["label"]})
            continue
        ch2 = EL.pass_choice(raw2) if name in (
            "SELECT_CHAIN", "SELECT_EFFECTYN") else (raw2[0] if raw2 else None)
        if ch2 is not None:
            d.respond(ch2, "auto")
            out["trace"].append({"prompt": name, "choice": ch2["label"]})
    out["events"] = EL.events_since(d, ev0)
    out["opp_after"] = EL.card_list(d, "1", "mzone")
    out["self_after"] = EL.card_list(d, "0", "mzone")
    raw3, _ = d.raw() if d.ev.get("kind") == "prompt" else ([], None)
    out["second_offered"] = any(
        l.startswith("activate:c%d" % EL.DESIRAE) for l in EL.labels(raw3))
    out["second_labels"] = EL.labels(raw3)[:14]
    return out


def scenario_sequence():
    route, deck, hand = _basic_route("desirae_equip_seq")
    d, corpus = EL.make_driver(deck, hand, opp_hand=[EL.CHAI] * 5,
                               opp_mzone=OPP_MZONE)
    try:
        rp = EL.replay_route(d, route)
        out = {"route_id": route.get("route_id"), "replay_ok": rp.get("ok"),
               "replay_reason": rp.get("reason")}
        if not rp.get("ok"):
            return out
        out.update(_activate_desirae(d, [EL.ASH, EL.MAXXC], True))
        out["equips_before"] = route.get("equips")
        out["core_errors"] = list(d.session.core.errors)
        return out
    finally:
        EL.close(d, corpus)


def scenario_requiem():
    hvec = (0, 1, 0, 2)
    route = EL.load_evidence("strict", hvec, "desirae_field")
    deck = EL.source_deck(hvec, "loose")
    hand = [98567237, 28803166, 28803166, EL.REBORN, 32864]
    d, corpus = EL.make_driver(deck, hand, opp_hand=[EL.CHAI] * 5,
                               opp_mzone=OPP_MZONE)
    try:
        rp = EL.replay_route(d, route)
        out = {"route_id": route.get("route_id"), "replay_ok": rp.get("ok"),
               "replay_reason": rp.get("reason")}
        if not rp.get("ok"):
            return out
        out["setup"] = requiem_equip_setup(d)
        if out["setup"].get("step") != "done":
            out["available"] = EL.labels(d.raw()[0])
            return out
        out.update(_activate_desirae(d, [EL.ASH, EL.MAXXC], False))
        out["core_errors"] = list(d.session.core.errors)
        return out
    finally:
        EL.close(d, corpus)


from experiments.circular_v2.r25112.probe_desirae_extra import (
    scenario_no_equip, scenario_equip_removed)


def run():
    out = {"sequence_link2": scenario_sequence(),
           "requiem_link1": scenario_requiem(),
           "no_equip": scenario_no_equip(),
           "equip_removed_by_mst": scenario_equip_removed()}
    seq = out["sequence_link2"]
    req = out["requiem_link1"]
    out["summary"] = {
        "sequence_offered": seq.get("offered"),
        "sequence_combined_two_offered": seq.get("combined_two_offered"),
        "sequence_selected": seq.get("selected"),
        "sequence_opp_disabled": [c.get("disabled")
                                  for c in seq.get("opp_after") or []],
        "sequence_second_offered": seq.get("second_offered"),
        "requiem_replay_ok": req.get("replay_ok"),
        "requiem_offered": req.get("offered"),
        "requiem_combined_two_offered": req.get("combined_two_offered"),
        "requiem_selected": req.get("selected"),
        "requiem_opp_disabled": [c.get("disabled")
                                 for c in req.get("opp_after") or []],
        "no_equip_offered": out["no_equip"].get("offered"),
        "offered_after_equip_removed":
            out["equip_removed_by_mst"].get("offered_after_removal")}
    return EL.write_probe("probe_desirae.json", out)


if __name__ == "__main__":
    print(json.dumps(run().get("summary"), ensure_ascii=False, indent=1))
