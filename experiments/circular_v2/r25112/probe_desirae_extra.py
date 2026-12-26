"""Desirae no-equip and equip-removed MST probes."""
from experiments.circular_v2.r25112 import engine_probe_lib as EL
from experiments.circular_v2.r25112.probe_desirae_setup import _basic_route

OPP_MZONE = [{"code": EL.ASH, "position": 1, "sequence": 0},
             {"code": EL.MAXXC, "position": 1, "sequence": 1}]


def scenario_no_equip():
    route, deck, hand = _basic_route("desirae_field")
    d, corpus = EL.make_driver(deck, hand, opp_hand=[EL.CHAI] * 5,
                               opp_mzone=OPP_MZONE)
    try:
        rp = EL.replay_route(d, route)
        raw, _ = d.raw()
        labs = EL.labels(raw)
        return {"route_id": route.get("route_id"), "replay_ok": rp.get("ok"),
                "offered": any(l.startswith("activate:c%d" % EL.DESIRAE)
                               for l in labs),
                "labels": labs[:16], "equips_before": route.get("equips")}
    finally:
        EL.close(d, corpus)


def scenario_equip_removed():
    route, deck, hand = _basic_route("desirae_equip_seq", extra_hand=[EL.MST])
    d, corpus = EL.make_driver(deck, hand, opp_hand=[EL.CHAI] * 5,
                               opp_mzone=OPP_MZONE)
    out = {"route_id": route.get("route_id"), "trace": []}
    try:
        rp = EL.replay_route(d, route)
        out["replay_ok"] = rp.get("ok")
        if not rp.get("ok"):
            return out
        raw, _ = d.raw()
        ch = EL.find(raw, "c%d" % EL.MST, ("activate",))
        if ch is None:
            out["mst_offered"] = False
            out["labels"] = EL.labels(raw)[:16]
            return out
        ev0 = len(d.session.events)
        d.respond(ch, "activate_mst")
        for _ in range(30):
            if d.ev.get("kind") != "prompt":
                break
            p = d.ev["prompt"]
            raw2, _ = d.raw()
            labs = EL.labels(raw2)
            if p["name"] == "SELECT_IDLECMD":
                break
            if p["name"] == "SELECT_CARD":
                pick = next((c for c in raw2 if "c%d" % EL.SEQ in c["label"]),
                            None) or raw2[0]
                d.respond(pick, "mst_target")
                out["trace"].append({"prompt": p["name"], "choice": pick["label"]})
                continue
            ch2 = EL.pass_choice(raw2)
            d.respond(ch2, "pass")
            out["trace"].append({"prompt": p["name"], "choice": ch2["label"]})
        out["events"] = EL.events_since(d, ev0)
        out["desirae_after"] = [c for c in EL.card_list(d, "0", "mzone")
                                if c.get("code") == EL.DESIRAE]
        raw3, _ = d.raw() if d.ev.get("kind") == "prompt" else ([], None)
        out["after_labels"] = EL.labels(raw3)[:16]
        out["offered_after_removal"] = any(
            l.startswith("activate:c%d" % EL.DESIRAE)
            for l in EL.labels(raw3))
        return out
    finally:
        EL.close(d, corpus)


