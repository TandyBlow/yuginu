"""P1 real-engine probe: Lacrima fusion 46640168 revive/hand, ATK debuff, burn."""
import copy

from experiments.circular_v2.r25112 import engine_probe_lib as EL

HAND = (1, 0, 0, 0)


def _revive_or_hand(mode):
    route = copy.deepcopy(
        EL.load_evidence("strict", HAND, "lacrima_revive_or_hand_used"))
    route["steps"][-1]["or_op"] = mode
    deck = EL.source_deck(HAND, "loose")
    hand = [60764609] + [EL.CHAI] * 4
    d, corpus = EL.make_driver(deck, hand, opp_hand=[EL.CHAI] * 5)
    try:
        rp = EL.replay_route(d, route)
        z = EL.zone_snap(d)
        return {"mode": mode, "route_id": route.get("route_id"),
                "replay_ok": rp.get("ok"), "reason": rp.get("reason"),
                "engraver_in_hand": 60764609 in (z.get("hand") or []),
                "engraver_on_field": any(
                    c.get("code") == 60764609 for c in
                    EL.card_list(d, "0", "mzone")),
                "lacrima_on_field": any(
                    c.get("code") == EL.LACRIMA_F for c in
                    EL.card_list(d, "0", "mzone")),
                "final_self": z,
                "core_errors": list(d.session.core.errors)}
    finally:
        EL.close(d, corpus)


def _static_atk():
    route = EL.load_evidence("strict", HAND, "lacrima_fusion_field")
    deck = EL.source_deck(HAND, "loose")
    hand = [60764609] + [EL.CHAI] * 4
    opp = [{"code": EL.CHAI, "position": 1, "sequence": 0}]
    d, corpus = EL.make_driver(deck, hand, opp_hand=[EL.CHAI] * 5,
                               opp_mzone=opp)
    try:
        s0 = d.session.snapshot2()
        a0 = (s0.get("atkdef") or {}).get("1") or []
        rp = EL.replay_route(d, route)
        s1 = d.session.snapshot2()
        a1 = (s1.get("atkdef") or {}).get("1") or []
        own = (s1.get("atkdef") or {}).get("0") or []
        return {"route_id": route.get("route_id"), "replay_ok": rp.get("ok"),
                "opp_atk_before": a0[0].get("atk") if a0 else None,
                "opp_atk_after": a1[0].get("atk") if a1 else None,
                "own_atk_after": own[0].get("atk") if own else None,
                "delta": (a1[0].get("atk") - a0[0].get("atk"))
                if a0 and a1 else None,
                "core_errors": list(d.session.core.errors)}
    finally:
        EL.close(d, corpus)


def _burn_recycle():
    route = EL.load_evidence("strict", HAND, "lacrima_fusion_field")
    deck = EL.source_deck(HAND, "loose")
    hand = [60764609, EL.DARK_HOLE, EL.CHAI, EL.CHAI, EL.CHAI]
    d, corpus = EL.make_driver(
        deck, hand, opp_hand=[EL.CHAI] * 5,
        opp_mzone=[{"code": EL.CHAI, "position": 1, "sequence": 0}])
    out = {"route_id": route.get("route_id"), "trace": []}
    try:
        rp = EL.replay_route(d, route)
        out["replay_ok"] = rp.get("ok")
        out["lp_before"] = d.session.snapshot2().get("lp")
        out["grave_before"] = EL.zone_snap(d)["grave"]
        raw, _ = d.raw()
        ch = EL.find(raw, "c%d" % EL.DARK_HOLE, ("activate",))
        if ch is None:
            out["dark_hole_offered"] = False
            out["labels"] = EL.labels(raw)[:12]
            return out
        out["dark_hole_offered"] = True
        d.respond(ch, "dark_hole")
        chosen_return = None
        for _ in range(40):
            if d.ev.get("kind") != "prompt":
                break
            p = d.ev["prompt"]
            raw, _ = d.raw()
            labs = EL.labels(raw)
            name = p["name"]
            if name == "SELECT_IDLECMD":
                break
            if name in ("SELECT_CHAIN", "SELECT_EFFECTYN"):
                hit = next((c for c in raw
                            if "c%d" % EL.LACRIMA_F in c["label"]), None)
                if hit is not None:
                    out["trigger_offered"] = True
                    d.respond(hit, "accept_lacrima_grave")
                    out["trace"].append({"prompt": name,
                                         "choice": hit["label"]})
                    continue
                ch2 = EL.pass_choice(raw)
            elif name == "SELECT_CARD":
                pick = next((c for c in raw
                             if "@p0:16" in c["label"] and
                             "c%d" % EL.LACRIMA_F not in c["label"]), None)
                if pick is not None and chosen_return is None:
                    chosen_return = pick["label"]
                    out["return_target_labels"] = labs[:10]
                ch2 = pick or raw[0]
            elif name == "SELECT_PLACE":
                ch2 = raw[0]
            else:
                ch2 = EL.pass_choice(raw) or raw[0]
            if ch2 is None:
                break
            d.respond(ch2, "step")
            out["trace"].append({"prompt": name,
                                 "choice": ch2["label"], "labels": labs[:8]})
        out["return_target"] = chosen_return
        out["lp_after"] = d.session.snapshot2().get("lp")
        out["final_self"] = EL.zone_snap(d, "0")
        out["final_opp"] = EL.zone_snap(d, "1")
        out["core_errors"] = list(d.session.core.errors)
        return out
    finally:
        EL.close(d, corpus)


def run():
    out = {
        "trigger_revive": _revive_or_hand("revive"),
        "trigger_to_hand": _revive_or_hand("to_hand"),
        "static_opp_atk_minus_600": _static_atk(),
        "grave_burn_recycle": _burn_recycle(),
    }
    lp0 = out["grave_burn_recycle"].get("lp_before") or [0, 0]
    lp1 = out["grave_burn_recycle"].get("lp_after") or [0, 0]
    out["summary"] = {
        "revive_field": out["trigger_revive"].get("engraver_on_field"),
        "to_hand": out["trigger_to_hand"].get("engraver_in_hand"),
        "opp_atk_before": out["static_opp_atk_minus_600"].get("opp_atk_before"),
        "opp_atk_after": out["static_opp_atk_minus_600"].get("opp_atk_after"),
        "atk_delta": out["static_opp_atk_minus_600"].get("delta"),
        "burn_delta": lp1[1] - lp0[1],
        "recycle_target": out["grave_burn_recycle"].get("return_target"),
        "lacrima_in_grave_after":
            EL.LACRIMA_F in (out["grave_burn_recycle"].get("final_self") or {})
            .get("grave", [])}
    return EL.write_probe("probe_lacrima.json", out)


if __name__ == "__main__":
    import json
    print(json.dumps(run().get("summary"), ensure_ascii=False, indent=1))
