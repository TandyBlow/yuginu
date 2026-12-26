"""Caesar non-special-summon effect control probe."""
from experiments.circular_v2.r25112 import engine_probe_lib as EL
from experiments.circular_v2.r25112.probe_caesar import ROUTE_HAND


def _run_dark_hole(route):
    deck = EL.source_deck(ROUTE_HAND, "loose")
    hand = EL.hand_with_component(EL.ENGRAVER, [EL.CHAI] * 4)
    opp_hand = [EL.DARK_HOLE, EL.REBORN, EL.CHAI, EL.CHAI, EL.CHAI]
    d, corpus = EL.make_driver(deck, hand, opp_hand=opp_hand)
    out = {"trace": []}
    try:
        rp = EL.replay_route(d, route)
        out["replay_ok"] = rp.get("ok")
        if not rp.get("ok"):
            return out
        ended = False
        hole = None
        for _ in range(100):
            if d.ev.get("kind") != "prompt":
                break
            p = d.ev["prompt"]
            raw, _ = d.raw()
            labs = EL.labels(raw)
            is_self = p.get("player") == d.self_player
            name = p["name"]
            if name == "SELECT_IDLECMD" and is_self and not ended:
                ch = EL.find(raw, "to_ep", ("",)) or EL.pass_choice(raw)
                d.respond(ch, "end_turn")
                out["trace"].append({"prompt": name, "choice": ch["label"]})
                ended = True
                continue
            if name == "SELECT_IDLECMD" and not is_self:
                if hole is None:
                    ch = EL.find(raw, "c%d" % EL.DARK_HOLE, ("activate",))
                    if ch is None:
                        out["stopped"] = "dark_hole_not_offered"
                        break
                    hole = {"ev0": len(d.session.events),
                            "chain_offers": []}
                    d.respond(ch, "opp_dark_hole")
                    out["trace"].append({"prompt": name, "choice": ch["label"]})
                else:
                    out["stopped"] = "hole_resolved"
                    break
                continue
            if hole is not None and name in ("SELECT_CHAIN",
                                             "SELECT_EFFECTYN"):
                has_c = any("c%d" % EL.CAESAR in l for l in labs)
                hole["chain_offers"].append(
                    {"self": is_self, "prompt": name,
                     "caesar_offered": has_c, "labels": labs[:12]})
                if is_self:
                    ch = EL.pass_choice(raw)
                else:
                    ch = EL.pass_choice(raw)
                d.respond(ch, "pass")
                out["trace"].append({"prompt": name, "self": is_self,
                                     "choice": ch["label"]})
                continue
            ch = EL.pass_choice(raw) or raw[0]
            d.respond(ch, "auto")
            out["trace"].append({"prompt": name, "self": is_self,
                                 "choice": ch["label"], "labels": labs[:8]})
        if hole is not None:
            hole["events"] = EL.events_since(d, hole["ev0"])
            out["hole"] = hole
        out["caesar_after"] = _caesar_overlays(d)
        out["final_zones"] = EL.zone_snap(d)
        out["core_errors"] = list(d.session.core.errors)
        return out
    except Exception as exc:
        out["error"] = type(exc).__name__ + ":" + str(exc)
        return out
    finally:
        EL.close(d, corpus)


