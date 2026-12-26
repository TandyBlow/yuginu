"""Shared real-engine driver helpers for R25.11.1 probes."""
import time

from experiments.circular_v2.r2510 import engine_bind as EB
from experiments.circular_v2.r25102 import engine_hand as EH
from experiments.circular_v2.r252 import engine_exec as EE
from experiments.circular_v2.r255.engine_verify import _zones
from experiments.circular_v2.r259 import engine_choose as EC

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
