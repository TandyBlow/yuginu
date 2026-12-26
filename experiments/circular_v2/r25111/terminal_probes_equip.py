"""R25.11.1 P2: equip protection engine probe."""
from experiments.circular_v2.r25111 import discover as D
from experiments.circular_v2.r25111.probe_engine_lib import (
    CHAI, DESIRAE, EQUIP, MST, REBORN, VEILER, _choose, _driver, _events,
    _has_card, _pass, _replay_to_end, _zone_snap)


def probe_equip():
    pool, fillers = D.ctx()
    deck = D.make_deck()
    hand_route = [60764609] + fillers[:4]
    res, _ = D.solve(deck, hand_route, goal=D.goal_desirae_equip,
                     label="probe_equip")
    r = (res.get("goal_routes") or [None])[0]
    if r is None:
        return {"ok": False, "error": "no_route"}
    hand = [60764609, REBORN, MST, REBORN, CHAI]
    opp = [VEILER, VEILER, CHAI, CHAI, CHAI]
    d, corpus = _driver(deck, hand, opp)
    out = {"route_id": r.get("route_id"), "steps_out": []}
    try:
        rp = _replay_to_end(d, r)
        if not rp["ok"]:
            return {"ok": False, "replay": rp}
        out["before"] = _zone_snap(d)
        script = [
            ("reborn_with_equip", REBORN),
            ("mst_remove_equip", MST),
            ("reborn_without_equip", REBORN),
        ]
        for sidx, (label, card) in enumerate(script):
            if d.ev.get("kind") != "prompt":
                break
            p = d.ev["prompt"]
            raw, _ = d.raw()
            rec = {"step": label, "card": card, "prompts": [],
                   "veiler_offered": False, "veiler_targets": [],
                   "targets_desirae": None}
            ch = _choose(raw, ("c%d" % card,), ("activate",))
            if ch is None:
                rec["not_offered"] = [c["label"] for c in raw[:14]]
                out["steps_out"].append(rec)
                break
            ev0 = len(d.session.events)
            allow_veiler = sidx in (0, 2)
            used = {"veiler": False}
            d.respond(ch, "probe_" + label)
            for _ in range(80):
                if d.ev.get("kind") != "prompt":
                    break
                p2 = d.ev["prompt"]
                raw2, _ = d.raw()
                is_self = p2.get("player") == d.self_player
                name = p2["name"]
                if len(rec["prompts"]) < 30:
                    rec["prompts"].append(
                        {"prompt": name, "player": p2.get("player"),
                         "labels": [c["label"] for c in raw2[:10]]})
                if is_self and name == "SELECT_IDLECMD":
                    break
                if name in ("SELECT_CHAIN", "SELECT_EFFECTYN"):
                    if _has_card(raw2, VEILER):
                        rec["veiler_offered"] = True
                        vch = _choose(raw2, ("c%d" % VEILER,),
                                      ("activate", "chain", "yes"))
                        if allow_veiler and not used["veiler"] and vch:
                            used["veiler"] = True
                            d.respond(vch, "probe_veiler")
                        else:
                            d.respond(_pass(raw2), "probe_pass")
                        continue
                    if name == "SELECT_EFFECTYN":
                        no = _choose(raw2, ("",), ("no",))
                        d.respond(no or _pass(raw2), "probe_decline")
                        continue
                    d.respond(_pass(raw2), "probe_pass")
                    continue
                if not is_self and name == "SELECT_CARD":
                    cards = [c["label"] for c in raw2]
                    rec["veiler_targets"] = cards
                    rec["targets_desirae"] = any(
                        ("c%d" % DESIRAE) in l for l in cards)
                    pick = _choose(raw2, ("c%d" % DESIRAE,), ("",)) or raw2[0]
                    d.respond(pick, "probe_opp_target")
                    continue
                if not is_self:
                    d.respond(_pass(raw2), "probe_opp_pass")
                    continue
                if card == MST and name == "SELECT_CARD":
                    ch2 = _choose(raw2, ("c%d" % EQUIP,), ("",)) or raw2[0]
                elif name == "SELECT_CARD":
                    ch2 = (_choose(raw2, ("c60764609",), ("",)) or
                           _choose(raw2, ("c",), ("card", "select")) or
                           raw2[0])
                else:
                    ch2 = _choose(raw2, ("c",), ("select", "place",
                                                 "position", "option")) or \
                        raw2[0]
                d.respond(ch2, "probe_resolve")
            rec["events"] = _events(d, ev0)
            out["steps_out"].append(rec)
            out.setdefault("zone_after", {})[label] = _zone_snap(d)
        out["final"] = _zone_snap(d)
        out["ok"] = True
        out["core_errors"] = list(d.session.core.errors)
        return out
    except Exception as exc:
        return {"ok": False, "error": type(exc).__name__ + ":" + str(exc),
                "partial": out}
    finally:
        try:
            d.close()
            corpus.close()
        except Exception:
            pass

