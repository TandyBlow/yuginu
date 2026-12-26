"""P1 real-engine probe: Caesar 79559912 mat detach / negate / non-SS effect."""
from experiments.circular_v2.r25112 import engine_probe_lib as EL

ROUTE_HAND = (1, 0, 0, 0)


def _caesar_overlays(d, pl="0"):
    for c in EL.card_list(d, pl, "mzone"):
        if int(c.get("code") or 0) == EL.CAESAR:
            return c.get("overlays") or []
    return None


def _run_negate_sequence(route, opp_hand):
    deck = EL.source_deck(ROUTE_HAND, "loose")
    hand = EL.hand_with_component(EL.ENGRAVER, [EL.CHAI] * 4)
    d, corpus = EL.make_driver(deck, hand, opp_hand=opp_hand)
    out = {"attempts": [], "trace": [], "overlay_counts": []}
    try:
        rp = EL.replay_route(d, route)
        out["replay_ok"] = rp.get("ok")
        if not rp.get("ok"):
            out["replay"] = rp
            return out
        out["overlays_after_summon"] = _caesar_overlays(d)
        out["overlay_counts"].append(len(out["overlays_after_summon"] or []))
        ended = False
        attempt = 0
        pending = None
        for _ in range(140):
            if d.ev.get("kind") != "prompt":
                out["stopped"] = d.ev.get("kind")
                break
            p = d.ev["prompt"]
            raw, _ = d.raw()
            labs = EL.labels(raw)
            is_self = p.get("player") == d.self_player
            name = p["name"]
            rec = {"prompt": name, "self": is_self, "labels": labs[:14]}
            if name == "SELECT_IDLECMD" and is_self and not ended:
                ch = EL.find(raw, "to_ep", ("",)) or EL.pass_choice(raw)
                d.respond(ch, "end_turn")
                out["trace"].append(dict(rec, choice=ch["label"]))
                ended = True
                continue
            if name == "SELECT_IDLECMD" and not is_self:
                if attempt >= 3:
                    out["stopped"] = "third_reborn_resolved"
                    break
                ch = EL.find(raw, "c%d" % EL.REBORN, ("activate",))
                if ch is None:
                    out["stopped"] = "reborn_not_offered"
                    break
                attempt += 1
                pending = {"attempt": attempt, "ev0": len(d.session.events),
                           "chain_offers": [], "caesar_used": False,
                           "detached": None}
                d.respond(ch, "opp_reborn_%d" % attempt)
                out["trace"].append(dict(rec, choice=ch["label"]))
                continue
            if pending is not None and name in ("SELECT_CHAIN",
                                                 "SELECT_EFFECTYN") and is_self:
                has_c = EL.CAESAR in [int(x) for x in
                                      [c.get("code") for x in raw or ()
                                       for c in x.get("cards") or ()
                                       if isinstance(c, dict)]] or \
                    any("c%d" % EL.CAESAR in l for l in labs)
                pending["chain_offers"].append(
                    {"prompt": name, "caesar_offered": has_c,
                     "labels": labs[:12]})
                if has_c and attempt <= 2 and not pending["caesar_used"]:
                    ch = EL.find(raw, "c%d" % EL.CAESAR,
                                 ("activate", "chain", "yes", "")) or \
                        EL.find(raw, "c%d" % EL.CAESAR)
                    pending["caesar_used"] = True
                    d.respond(ch, "caesar_negate")
                    out["trace"].append(dict(rec, choice=ch["label"]))
                else:
                    ch = EL.pass_choice(raw)
                    d.respond(ch, "pass_chain")
                    out["trace"].append(dict(rec, choice=ch["label"]))
                continue
            if pending is not None and name == "SELECT_CARD" and is_self \
                    and pending["caesar_used"] and pending["detached"] is None:
                pending["detached"] = labs[:10]
                ch = raw[0]
                d.respond(ch, "detach_material")
                out["trace"].append(dict(rec, choice=ch["label"]))
                continue
            if pending is not None and name == "SELECT_CARD" and \
                    not is_self:
                pick = next((c for c in raw if "@p0" in c["label"]), None) \
                    or raw[0]
                d.respond(pick, "reborn_target")
                out["trace"].append(dict(rec, choice=pick["label"]))
                continue
            if pending is not None and name == "SELECT_IDLECMD" and is_self \
                    and attempt >= 1 and pending.get("chain_offers") is not None \
                    and pending["caesar_used"] is not None:
                # after chain resolution, engine may return to self or opp
                pass
            ch = EL.pass_choice(raw)
            if ch is None:
                ch = raw[0] if raw else None
            d.respond(ch, "auto")
            out["trace"].append(dict(rec, choice=ch["label"] if ch else None))
            if pending is not None and name in ("SELECT_CHAIN",
                                                "SELECT_EFFECTYN") and \
                    not is_self:
                pass
            if pending is not None and pending.get("detached") is not None \
                    and name not in ("SELECT_CHAIN", "SELECT_EFFECTYN") and \
                    pending not in out["attempts"]:
                pass
            if pending is not None and name == "SELECT_IDLECMD" and \
                    attempt >= 1 and pending.get("caesar_used") is not None \
                    and pending.get("detached") is not None and \
                    (not is_self or attempt == 3):
                pass
            # finalize attempt once back at any IDLECMD after events
            if pending is not None and attempt <= 3 and \
                    pending not in out["attempts"]:
                evs = EL.events_since(d, pending["ev0"])
                if any(e.get("kind") in ("chain_solved", "chain_negated")
                       for e in evs) and (
                        pending["detached"] is not None or
                        not pending["caesar_used"]):
                    pending["events"] = evs
                    pending["negated"] = any(
                        e.get("kind") in ("chain_negated", "chain_disabled")
                        for e in evs)
                    out["attempts"].append(pending)
                    out["overlay_counts"].append(
                        len(_caesar_overlays(d) or []))
                    pending = None
            if len(out["trace"]) > 130:
                out["stopped"] = "trace_limit"
                break
        evs = EL.events_since(d, 0)
        out["final_overlays"] = _caesar_overlays(d)
        out["final_zones"] = EL.zone_snap(d)
        out["core_errors"] = list(d.session.core.errors)
        return out
    except Exception as exc:
        out["error"] = type(exc).__name__ + ":" + str(exc)
        return out
    finally:
        EL.close(d, corpus)


from experiments.circular_v2.r25112.probe_caesar_dh import _run_dark_hole


def run():
    route = EL.load_evidence("strict", ROUTE_HAND, "caesar_2mat")
    res = _run_negate_sequence(route, [EL.REBORN, EL.REBORN, EL.REBORN,
                                       EL.CHAI, EL.CHAI])
    dh = _run_dark_hole(route)
    out = {"route_id": route.get("route_id"), "negate_sequence": res,
           "dark_hole": dh,
           "summary": {
               "attempts": len(res.get("attempts") or []),
               "negated_flags": [a.get("negated")
                                 for a in res.get("attempts") or []],
               "offered_flags": [any(o.get("caesar_offered")
                                     for o in a.get("chain_offers") or [])
                                 for a in res.get("attempts") or []],
               "overlay_counts": res.get("overlay_counts"),
               "dark_hole_caesar_offered": any(
                   o.get("caesar_offered")
                   for o in (dh.get("hole") or {}).get("chain_offers") or []),
               "caesar_destroyed_by_dark_hole":
                   dh.get("caesar_after") is None}}
    return EL.write_probe("probe_caesar.json", out)


if __name__ == "__main__":
    import json
    print(json.dumps(run().get("summary"), ensure_ascii=False, indent=1))
