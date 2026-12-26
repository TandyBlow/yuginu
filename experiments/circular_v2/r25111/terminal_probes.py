"""R25.11.1 P2: Caesar material/negate engine probe."""
import json
import time

from experiments.circular_v2.r25111 import discover as D
from experiments.circular_v2.r25111 import paths as P
from experiments.circular_v2.r25111.probe_engine_lib import (
    CAESAR, CHAI, REBORN, _choose, _driver, _events, _has_card, _pass,
    _replay_to_end, _zone_snap)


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

def run(args=None):
    from experiments.circular_v2.r25111.terminal_probes_equip import probe_equip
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
