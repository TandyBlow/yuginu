"""P1 real-engine probe: Rextremende 11464648 equip immunity vs targeting/removal."""
from experiments.circular_v2.r25112 import engine_probe_lib as EL
from experiments.circular_v2.r25112 import probe_rex_util as RU
from experiments.circular_v2.r25112 import probe_rex_extra as RX

HAND = (1, 0, 0, 0)
OPP = [{"code": EL.CHAI, "position": 1, "sequence": 0}]


def _veiler_case(remove_equip):
    route = EL.load_evidence("strict", HAND, "rextremende_immune")
    deck = EL.source_deck(HAND, "loose")
    hand = [60764609, EL.MST, EL.REBORN, EL.CHAI, EL.CHAI] if remove_equip \
        else [60764609, EL.REBORN, EL.CHAI, EL.CHAI, EL.CHAI]
    opp = [EL.VEILER, EL.VEILER, EL.CHAI, EL.CHAI, EL.CHAI]
    d, corpus = EL.make_driver(deck, hand, opp_hand=opp, opp_mzone=OPP)
    st = {"trace": [], "veiler_offered": False, "veiler_used": False}
    try:
        rp = EL.replay_route(d, route)
        st["replay_ok"] = rp.get("ok")
        if not rp.get("ok"):
            return st
        if remove_equip:
            _, err = RU.start_action(d, EL.MST)
            if err:
                st["mst_labels"] = err
                return st
            RU.drain(d, st, on_card=lambda p, raw, labs, s: next(
                (c for c in raw if "c%d" % EL.SEQ in c["label"]), None))
            st["szone_after_mst"] = EL.zone_snap(d)["szone"]
        _, err = RU.start_action(d, EL.REBORN)
        if err:
            st["reborn_labels"] = err
            return st

        def on_chain(p, raw, labs, is_self):
            st.setdefault("chain_offers", []).append(
                {"self": is_self, "prompt": p["name"], "labels": labs[:10]})

        def on_card(p, raw, labs, s):
            if p.get("player") != d.self_player:
                if "veiler_targets" not in s:
                    s["veiler_targets"] = labs[:10]
                    s["targets_rextremende"] = any(
                        "c%d" % EL.REX in l for l in labs)
                pick = next((c for c in raw if "c%d" % EL.REX in c["label"]),
                            None)
                return pick or raw[0]
            return None
        RU.drain(d, st, choose_veiler=True, on_chain=on_chain,
                 on_card=on_card)
        st["final_rex"] = [c for c in EL.card_list(d, "0", "mzone")
                           if c.get("code") == EL.REX]
        st["final_szone"] = EL.zone_snap(d)["szone"]
        st["core_errors"] = list(d.session.core.errors)
        return st
    finally:
        EL.close(d, corpus)


def _dark_hole_case(remove_equip):
    route = EL.load_evidence("strict", HAND, "rextremende_immune")
    deck = EL.source_deck(HAND, "loose")
    hand = [60764609, EL.MST, EL.DARK_HOLE, EL.CHAI, EL.CHAI] if remove_equip \
        else [60764609, EL.DARK_HOLE, EL.CHAI, EL.CHAI, EL.CHAI]
    d, corpus = EL.make_driver(deck, hand, opp_hand=[EL.CHAI] * 5,
                               opp_mzone=OPP)
    st = {"trace": [], "veiler_offered": False, "veiler_used": False}
    try:
        rp = EL.replay_route(d, route)
        st["replay_ok"] = rp.get("ok")
        if not rp.get("ok"):
            return st
        if remove_equip:
            _, err = RU.start_action(d, EL.MST)
            if err:
                st["mst_labels"] = err
                return st
            RU.drain(d, st, on_card=lambda p, raw, labs, s: next(
                (c for c in raw if "c%d" % EL.SEQ in c["label"]), None))
            st["szone_after_mst"] = EL.zone_snap(d)["szone"]
        ev0 = len(d.session.events)

        def on_chain(p, raw, labs, is_self):
            st.setdefault("chain_offers", []).append(
                {"self": is_self, "prompt": p["name"], "labels": labs[:10]})
            if any("c%d" % EL.REX in l for l in labs):
                st["rex_trigger_offered"] = True

        def on_card(p, raw, labs, s):
            if "return_target" not in s and any(
                    ("@p0:16" in l or "@p0:32" in l) and
                    "c%d" % EL.REX not in l for l in labs):
                s["return_target_labels"] = labs[:10]
                pick = next((c for c in raw if
                             ("@p0:16" in c["label"] or "@p0:32" in c["label"])
                             and "c%d" % EL.REX not in c["label"]), None)
                if pick is not None:
                    s["return_target"] = pick["label"]
                    return pick
            return None
        _, err = RU.start_action(d, EL.DARK_HOLE)
        if err:
            st["dark_hole_labels"] = err
            return st
        RU.drain(d, st, on_chain=on_chain, on_card=on_card,
                 accept_trigger=EL.REX)
        st["events"] = EL.events_since(d, ev0)
        st["final_self"] = EL.zone_snap(d, "0")
        st["final_opp"] = EL.zone_snap(d, "1")
        st["final_rex"] = [c for c in EL.card_list(d, "0", "mzone")
                           if c.get("code") == EL.REX]
        st["core_errors"] = list(d.session.core.errors)
        return st
    finally:
        EL.close(d, corpus)


def run():
    out = {
        "targeting_equipped": _veiler_case(False),
        "targeting_equip_removed": _veiler_case(True),
        "non_targeting_equipped": _dark_hole_case(False),
        "non_targeting_equip_removed_and_grave_recycle":
            _dark_hole_case(True),
        "fiendsmith_card_uses_rextremende":
            RX.renka_case(),
        "fusion_discard_and_mill": RX.mill_case(),
    }
    out["summary"] = {
        "equipped_veiler_offered": out["targeting_equipped"].get(
            "veiler_offered"),
        "equipped_targets_rex": out["targeting_equipped"].get(
            "targets_rextremende"),
        "removed_targets_rex": out["targeting_equip_removed"].get(
            "targets_rextremende"),
        "dark_hole_equipped_rex_alive":
            bool(out["non_targeting_equipped"].get("final_rex")),
        "dark_hole_no_equip_rex_alive":
            bool(out["non_targeting_equip_removed_and_grave_recycle"]
                 .get("final_rex")),
        "recycle_target": out["non_targeting_equip_removed_and_grave_recycle"]
            .get("return_target"),
        "recycle_trigger_offered":
            out["non_targeting_equip_removed_and_grave_recycle"]
            .get("rex_trigger_offered"),
        "fiendsmith_uses_rex": out["fiendsmith_card_uses_rextremende"]
            .get("used_rex_as_material"),
        "mill_discard": out["fusion_discard_and_mill"].get("summary")}
    return EL.write_probe("probe_rex.json", out)


if __name__ == "__main__":
    import json
    print(json.dumps(run().get("summary"), ensure_ascii=False, indent=1))
