"""P1 real-engine probe: Desirae 82135803 grave effect 2 resource cases."""
from experiments.circular_v2.r25112 import engine_probe_lib as EL

ENEMY = 98045062
HAND = (1, 0, 0, 0)
OPP = [{"code": EL.ASH, "position": 1, "sequence": 0}]


def _run_grave_case(cap, extra_hand, accept):
    route = EL.load_evidence("strict", HAND, cap)
    deck = EL.source_deck(HAND, "loose")
    comps = [c for c in (route.get("hand") or [])
             if int(c) in (60764609, 98567237, 97651498, 28803166)]
    hand = comps + list(extra_hand)
    d, corpus = EL.make_driver(deck, hand, opp_hand=[EL.CHAI] * 5,
                               opp_mzone=OPP)
    out = {"route_id": route.get("route_id"), "trace": [],
           "grave_trigger_offered": False, "grave_trigger_used": False}
    try:
        rp = EL.replay_route(d, route)
        out["replay_ok"] = rp.get("ok")
        if not rp.get("ok"):
            return out
        raw, _ = d.raw()
        ch = EL.find(raw, "activate:c%d" % ENEMY)
        if ch is None:
            out["enemy_controller_offered"] = False
            out["labels"] = EL.labels(raw)[:14]
            return out
        ev0 = len(d.session.events)
        out["enemy_controller_offered"] = True
        d.respond(ch, "activate_enemy_controller")
        seen_tribute = False
        for _ in range(70):
            if d.ev.get("kind") != "prompt":
                break
            p = d.ev["prompt"]
            raw, _ = d.raw()
            labs = EL.labels(raw)
            name = p["name"]
            if name == "SELECT_IDLECMD":
                break
            if name == "SELECT_EFFECTYN" and any(
                    "c%d" % EL.DESIRAE in l for l in labs):
                out["grave_trigger_offered"] = True
                if accept:
                    pick = next((c for c in raw if l_yes_des(c)), None)
                    if pick is not None:
                        out["grave_trigger_used"] = True
                        d.respond(pick, "yes_desirae_grave")
                        out["trace"].append({"prompt": name,
                                             "choice": pick["label"]})
                        continue
                no = next((c for c in raw if str(c.get("label", ""))
                           .startswith("no")), raw[0])
                d.respond(no, "no_desirae_grave")
                out["trace"].append({"prompt": name, "choice": no["label"]})
                continue
            if name == "SELECT_OPTION":
                pick = raw[-1]
            elif name == "SELECT_PLACE":
                pick = raw[0]
            elif name == "SELECT_CARD":
                if not seen_tribute and any(
                        "c%d" % EL.DESIRAE in l for l in labs):
                    pick = next(c for c in raw
                                if "c%d" % EL.DESIRAE in c["label"])
                    seen_tribute = True
                elif any("c%d" % EL.ASH in l for l in labs) and \
                        not out["grave_trigger_used"]:
                    pick = next(c for c in raw
                                if "c%d" % EL.ASH in c["label"])
                elif any("c%d" % EL.SEQ in l for l in labs):
                    pick = next(c for c in raw
                                if "c%d" % EL.SEQ in c["label"])
                elif any("c%d" % EL.ASH in l for l in labs):
                    pick = next(c for c in raw
                                if "c%d" % EL.ASH in c["label"])
                else:
                    pick = raw[0]
            else:
                pick = EL.pass_choice(raw) or raw[0]
            if pick is not None:
                d.respond(pick, "step")
                out["trace"].append({"prompt": name,
                                     "labels": labs[:8],
                                     "choice": pick["label"]})
        out["events"] = EL.events_since(d, ev0)
        out["self_mzone"] = EL.card_list(d, "0", "mzone")
        out["opp_mzone"] = EL.card_list(d, "1", "mzone")
        out["self_zone"] = EL.zone_snap(d, "0")
        out["opp_zone"] = EL.zone_snap(d, "1")
        out["core_errors"] = list(d.session.core.errors)
        return out
    finally:
        EL.close(d, corpus)


def l_yes_des(c):
    lab = str(c.get("label", ""))
    return lab.startswith("yes") and ("c%d" % EL.DESIRAE) in lab


def run():
    out = {
        "insufficient_grave_resource": _run_grave_case(
            "desirae_field", [ENEMY, EL.CHAI, EL.CHAI, EL.CHAI], True),
        "sufficient_grave_resource": _run_grave_case(
            "desirae_equip_seq", [ENEMY, EL.CHAI, EL.CHAI, EL.CHAI], True),
    }
    out["summary"] = {
        "insufficient_offered":
            out["insufficient_grave_resource"].get("grave_trigger_offered"),
        "insufficient_used":
            out["insufficient_grave_resource"].get("grave_trigger_used"),
        "sufficient_offered":
            out["sufficient_grave_resource"].get("grave_trigger_used"),
        "sufficient_used":
            out["sufficient_grave_resource"].get("grave_trigger_used"),
        "sufficient_events": [e.get("kind") for e in
                              out["sufficient_grave_resource"].get("events") or []],
        "sufficient_self_szone_after":
            out["sufficient_grave_resource"].get("self_zone", {}).get("szone"),
        "sufficient_opp_mzone_after":
            out["sufficient_grave_resource"].get("opp_mzone")}
    return EL.write_probe("probe_desirae_grave.json", out)


if __name__ == "__main__":
    import json
    print(json.dumps(run().get("summary"), ensure_ascii=False, indent=1))
