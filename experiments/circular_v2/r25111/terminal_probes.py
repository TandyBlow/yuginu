"""R25.11.1 P2/P12: real-engine terminal capability probes."""
import json
import time

from experiments.circular_v2.r2510 import engine_bind as EB
from experiments.circular_v2.r25102 import engine_hand as EH
from experiments.circular_v2.r252 import engine_exec as EE
from experiments.circular_v2.r255.engine_verify import _zones
from experiments.circular_v2.r259 import engine_choose as EC
from experiments.circular_v2.r25111 import discover as D
from experiments.circular_v2.r25111 import paths as P

REBORN = 83764718
MST = 5318639
VEILER = 97268402
CAESAR = 79559912
DESIRAE = 11464648
EQUIP = 49867899
CHAI = 89631139


def _driver(deck, hand, opp_hand, seed=7):
    EB._patch_choose()
    sp = EE.make_controlled_spec(
        deck, list(hand), mzone=[], szone=[], grave=[],
        opp_hand=list(opp_hand), opp_mzone=[], opp_szone=[],
        opp_deck=[CHAI] * 30, opp_extra=[], seed=seed)
    sp["turn_limit"] = 20
    root = EE.root_path()
    corpus = EE.make_overlay_corpus(root=root)
    return EE.Driver(sp, root, corpus), corpus


def _choose(raw, needles, prefixes):
    for pref in prefixes:
        for c in raw or ():
            lab = str(c.get("label", ""))
            if lab.startswith(pref) and any(n in lab for n in needles):
                return c
    return None


def _has_card(raw, cid):
    return any(("c%d" % cid) in str(c.get("label", "")) for c in raw or ())


def _pass(raw):
    for pref in ("no_chain", "no:", "cancel", "finish", "no", "to_ep"):
        for c in raw or ():
            if str(c.get("label", "")).startswith(pref):
                return c
    return raw[0] if raw else None


def _replay_to_end(d, route, max_prompts=300):
    """Replay a route; stop at the post-route self IDLECMD prompt."""
    steps = [dict(s) for s in EH._route_steps(route)]
    self_st = {"steps": steps, "idx": 0, "started": False, "pending": []}
    opp_st = {"steps": [], "idx": 0, "started": False, "pending": []}
    trace = []
    for _ in range(max_prompts):
        if d.ev.get("kind") != "prompt":
            return {"ok": False, "reason": "duel_ended", "trace": trace}
        p = d.ev["prompt"]
        raw, err = d.raw()
        if err or not raw:
            return {"ok": False, "reason": "prompt_error", "error": err,
                    "prompt": p["name"], "trace": trace}
        is_self = p.get("player") == d.self_player
        done = (is_self and p["name"] == "SELECT_IDLECMD" and
                not self_st["started"] and
                self_st["idx"] >= len(self_st["steps"]))
        if done:
            return {"ok": True, "trace": trace, "prompt": p["name"]}
        ch, note = EC.choose(p["name"], raw,
                             self_st if is_self else opp_st, is_self,
                             self_st, opp_st)
        if ch is None:
            return {"ok": False, "reason": "plan_step_not_offered",
                    "prompt": p["name"], "player": p.get("player"),
                    "note": note, "available": [c["label"] for c in raw][:20],
                    "trace": trace}
        d.respond(ch, note or "")
        if len(trace) < 300:
            trace.append({"prompt": p["name"], "player": p.get("player"),
                          "label": ch["label"], "note": note})
    return {"ok": False, "reason": "max_prompts", "trace": trace}


def _zone_snap(d):
    z = (_zones(d).get("0") or {})
    return {"field": z.get("mzone"), "szone": z.get("szone"),
            "grave": z.get("grave"), "hand": z.get("hand")}


def _events(d, start):
    out = []
    for e in d.session.events[start:]:
        if e.get("kind") in ("chain_activate", "chain_negated",
                             "chain_disabled", "chain_solved",
                             "special_summon", "summon"):
            out.append({k: e.get(k) for k in
                        ("kind", "code", "desc_code", "controller")})
    return out


def probe_caesar():
    pool, fillers = D.ctx()
    deck = D.make_deck()
    hand_route = [60764609] + fillers[:4]
    res, _ = D.solve(deck, hand_route, goal=D.goal_field(CAESAR, 2),
                     label="probe_caesar")
    r = (res.get("goal_routes") or [None])[0]
    if r is None:
        return {"ok": False, "error": "no_route"}
    hand = [60764609, REBORN, REBORN, REBORN, CHAI]
    d, corpus = _driver(deck, hand, [CHAI] * 5)
    recs = []
    try:
        rp = _replay_to_end(d, r)
        if not rp["ok"]:
            return {"ok": False, "replay": rp}
        before = _zone_snap(d)
        mats0 = [o for e in (d.session.snapshot2()["zones"]["0"]["mzone"])
                 if int(e["code"]) == CAESAR for o in e.get("overlays", [])]
        for attempt in range(3):
            if d.ev.get("kind") != "prompt":
                break
            p = d.ev["prompt"]
            raw, _ = d.raw()
            if p.get("player") != d.self_player or p["name"] != "SELECT_IDLECMD":
                break
            ch = _choose(raw, ("c%d" % REBORN,), ("activate",))
            if ch is None:
                recs.append({"attempt": attempt + 1,
                             "reborn_offered": False,
                             "available": [c["label"] for c in raw][:12]})
                break
            rec = {"attempt": attempt + 1, "reborn_offered": True,
                   "caesar_offered": False, "negated": False,
                   "chain_offers": []}
            ev0 = len(d.session.events)
            d.respond(ch, "probe_reborn")
            # resolve chain and target prompts
            for _ in range(40):
                if d.ev.get("kind") != "prompt":
                    break
                p2 = d.ev["prompt"]
                raw2, _ = d.raw()
                is_self = p2.get("player") == d.self_player
                name = p2["name"]
                if name in ("SELECT_CHAIN", "SELECT_EFFECTYN"):
                    caesar = _has_card(raw2, CAESAR)
                    if is_self:
                        rec["chain_offers"].append(
                            {"prompt": name, "caesar_offered": caesar,
                             "labels": [c["label"] for c in raw2[:12]]})
                        if caesar:
                            rec["caesar_offered"] = True
                            ch2 = _choose(raw2, ("c%d" % CAESAR,),
                                          ("activate", "chain", "yes"))
                            if ch2 is None:
                                ch2 = _choose(raw2, ("c%d" % CAESAR,), ("",))
                            d.respond(ch2, "probe_caesar")
                        else:
                            d.respond(_pass(raw2), "probe_pass")
                    else:
                        d.respond(_pass(raw2), "probe_pass")
                    continue
                if name == "SELECT_IDLECMD" and is_self:
                    break
                ch2 = _choose(raw2, ("c",), ("card", "select")) or \
                    _pass(raw2)
                d.respond(ch2, "probe_resolve")
            rec["events"] = _events(d, ev0)
            rec["negated"] = any(e["kind"] in ("chain_negated",
                                               "chain_disabled")
                                 for e in rec["events"])
            snap = d.session.snapshot2()
            rec["overlays_after"] = [
                o["code"] for e in snap["zones"]["0"]["mzone"]
                if int(e["code"]) == CAESAR for o in e.get("overlays", [])]
            rec["zones"] = _zone_snap(d)
            recs.append(rec)
        return {"ok": True, "route_id": r.get("route_id"),
                "materials_before": [o["code"] for o in mats0],
                "before": before, "attempts": recs,
                "final": _zone_snap(d),
                "core_errors": list(d.session.core.errors),
                "trace": rp["trace"]}
    except Exception as exc:
        return {"ok": False, "error": type(exc).__name__ + ":" + str(exc),
                "attempts": recs}
    finally:
        try:
            d.close()
            corpus.close()
        except Exception:
            pass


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
                                                 "position", "option")) or                         raw2[0]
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


def run(args=None):
    P.utf8_stdio()
    P.ensure()
    t0 = time.time()
    out = {"caesar": probe_caesar(), "equip": probe_equip(),
           "seconds": round(time.time() - t0, 2)}
    P.write_json("terminal_probes.json", out)
    print(json.dumps({k: (v or {}).get("ok") for k, v in out.items()
                      if isinstance(v, dict)}, ensure_ascii=False))
    return out


if __name__ == "__main__":
    run()
