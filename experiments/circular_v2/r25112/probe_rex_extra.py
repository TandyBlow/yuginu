"""Rextremende extra probes: Fiendsmith grave fusion and summon discard+mill."""
from experiments.circular_v2.r25112 import engine_probe_lib as EL
from experiments.circular_v2.r25112 import probe_rex_util as RU

HAND = (1, 0, 0, 0)
TWIN = 43898403
RENKA = 26434972


def _loc(mv):
    return mv.get("location") if isinstance(mv, dict) else None


def renka_case():
    route = EL.load_evidence("strict", HAND, "rextremende_immune")
    deck = EL.source_deck(HAND, "loose")
    hand = [60764609, TWIN, RENKA, EL.CHAI, EL.CHAI]
    d, corpus = EL.make_driver(
        deck, hand, opp_hand=[EL.CHAI] * 5,
        opp_szone=[{"code": EL.DARK_HOLE, "position": 0x0A, "sequence": 0}])
    st = {"trace": [], "veiler_offered": False, "veiler_used": False}
    try:
        rp = EL.replay_route(d, route)
        st["replay_ok"] = rp.get("ok")
        if not rp.get("ok"):
            return st
        _, err = RU.start_action(d, TWIN)
        if err:
            st["twin_labels"] = err
            return st

        def on_card(p, raw, labs, s):
            if any("c%d" % RENKA in l for l in labs):
                s["discard_choice"] = next(
                    c["label"] for c in raw if "c%d" % RENKA in c["label"])
                return next(c for c in raw if "c%d" % RENKA in c["label"])
            if any("@p1" in l for l in labs):
                pick = next((c for c in raw if "@p1" in c["label"] and
                             "," not in c["label"]), raw[0])
                s["twin_target"] = pick["label"]
                return pick
            return None
        RU.drain(d, st, on_card=on_card)
        st["after_twin_szone"] = EL.zone_snap(d)["szone"]
        st["renka_in_grave"] = RENKA in EL.zone_snap(d)["grave"]
        raw, _ = d.raw()
        ch = EL.find(raw, "c%d" % RENKA, ("activate",))
        if ch is None:
            st["renka_activated"] = False
            st["idle_labels"] = EL.labels(raw)[:12]
            return st
        st["renka_activated"] = True
        d.respond(ch, "renka_grave_effect")
        ev0 = len(d.session.events)
        pre = len(st["trace"])

        def on_card2(p, raw, labs, s):
            if any("@p0:64" in l for l in labs):
                pick = next((c for c in raw
                             if "c%d" % EL.REX in c["label"] and
                             "@p0:64" in c["label"]), raw[0])
                s["fusion_target"] = pick["label"]
                return pick
            return None
        RU.drain(d, st, on_card=on_card2)
        st["fusion_prompts"] = st["trace"][pre:]
        st["events"] = EL.events_since(d, ev0)
        st["final_self"] = EL.zone_snap(d, "0")
        st["used_rex_as_material"] = (
            EL.REX in (EL.zone_snap(d)["grave"] or []) and
            any(c.get("code") == EL.REX for c in EL.card_list(d, "0", "mzone")))
        st["sequence_in_grave"] = EL.SEQ in EL.zone_snap(d)["grave"]
        st["core_errors"] = list(d.session.core.errors)
        return st
    finally:
        EL.close(d, corpus)


def mill_case():
    route = EL.load_evidence("strict", HAND, "rextremende_summon_mill_used")
    deck = EL.source_deck(HAND, "loose")
    hand = [60764609, EL.CHAI, EL.CHAI, EL.CHAI, EL.CHAI]
    d, corpus = EL.make_driver(deck, hand, opp_hand=[EL.CHAI] * 5)
    try:
        rp = EL.replay_route(d, route)
        out = {"route_id": route.get("route_id"), "replay_ok": rp.get("ok")}
        if not rp.get("ok"):
            out["replay"] = rp
            return out
        evs = d.session.events
        idx = None
        for i, e in enumerate(evs):
            if e.get("kind") == "chain_activate" and \
                    int(e.get("code") or 0) == EL.REX:
                idx = i
        out["rex_trigger_chain_events"] = []
        discarded, milled = [], []
        if idx is not None:
            for e in evs[idx:]:
                if e.get("kind") == "chain_solved":
                    break
                if e.get("kind") == "move":
                    fr, to = _loc(e.get("from")), _loc(e.get("to"))
                    out["rex_trigger_chain_events"].append(
                        {"code": e.get("code"), "from": fr, "to": to})
                    if to == 16 and fr == 2:
                        discarded.append(int(e.get("code") or 0))
                    if to == 16 and fr == 1:
                        milled.append(int(e.get("code") or 0))
        out["discarded_from_hand"] = discarded
        out["milled_from_deck"] = milled
        out["final_self"] = EL.zone_snap(d, "0")
        out["rex_on_field"] = any(
            c.get("code") == EL.REX for c in EL.card_list(d, "0", "mzone"))
        out["summary"] = {
            "discarded_from_hand": discarded,
            "milled_from_deck": milled,
            "discard_ok": bool(discarded), "mill_ok": bool(milled),
            "rex_on_field": out["rex_on_field"]}
        out["core_errors"] = list(d.session.core.errors)
        return out
    finally:
        EL.close(d, corpus)


def run():
    out = {"renka": renka_case(), "mill": mill_case()}
    return EL.write_probe("probe_rex_extra.json", out)


if __name__ == "__main__":
    import json
    print(json.dumps(run(), ensure_ascii=False, indent=1)[:1500])
