"""Real-ocgcore plan replay with optional scripted opponent actions."""
from collections import Counter

from experiments.circular_v2.r252 import engine_exec as EE
from experiments.circular_v2.r252 import prompt_match as PM
from .engine_prompts import (ZONE, _advance, _auto_idle, _choose, _consume,
                             _pass, _pending, _start, _step_done)

def replay(deck, hand, steps, opp_actions=(), opp_hand=(), field=(),
           grave=(), szone=(), opp_mzone=(), opp_szone=(), opp_deck=None,
           opp_extra=(), seed=7, max_prompts=120, label=""):
    sp = EE.make_controlled_spec(
        deck, list(hand), mzone=list(field), szone=list(szone),
        grave=list(grave), opp_hand=list(opp_hand),
        opp_mzone=[dict(e, position=e.get("position", 1)) for e in opp_mzone],
        opp_szone=[dict(e, position=e.get("position", 1)) for e in opp_szone],
        opp_deck=list(opp_deck) if opp_deck is not None else None,
        opp_extra=list(opp_extra), seed=seed)
    root = EE.root_path()
    corpus = EE.make_overlay_corpus(root=root)
    d = EE.Driver(sp, root, corpus)
    self_st = {"steps": [dict(s) for s in steps], "idx": 0, "started": False,
               "pending": []}
    opp_st = {"steps": [dict(s) for s in opp_actions], "idx": 0,
              "started": False, "pending": []}
    trace, warnings = [], []
    mismatch = None
    ev0 = len(d.session.events)
    try:
        for _ in range(max_prompts):
            ev = d.ev
            if ev.get("kind") != "prompt":
                mismatch = {"reason": "duel_ended", "ev": ev.get("kind")}
                break
            p = ev["prompt"]
            name, pl = p["name"], p.get("player")
            raw, err = d.raw()
            if err:
                mismatch = {"reason": "unsupported_prompt", "prompt": name,
                            "error": err}
                break
            if raw is None or not raw:
                mismatch = {"reason": "empty_prompt", "prompt": name}
                break
            is_self = (pl == d.self_player)
            st = self_st if is_self else opp_st
            ch, note = _choose(name, raw, st, is_self, self_st, opp_st)
            if ch is None:
                mismatch = {"reason": "plan_step_not_offered",
                            "prompt": name, "player": pl, "note": note,
                            "available": [c["label"] for c in raw][:20],
                            "step": st["steps"][st["idx"]]
                            if st["idx"] < len(st["steps"]) else None}
                break
            trace.append({"prompt": name, "player": pl, "label": ch["label"],
                          "note": note, "step": st["idx"]})
            d.respond(ch, note or "")
            if name == "SELECT_IDLECMD" and is_self and note == "idle_pass" and \
                    self_st["idx"] >= len(self_st["steps"]) and \
                    opp_st["idx"] >= len(opp_st["steps"]):
                break
        final = _snapshot(d)
        events = _brief_events(d.session.events[ev0:])
        zones = _zones(d)
        return {
            "label": label, "ok": mismatch is None, "mismatch": mismatch,
            "trace": trace, "warnings": warnings, "events": events,
            "zones": zones, "final": final,
            "hand_sent": list(hand), "opp_hand_sent": list(opp_hand),
            "opp_mzone_sent": [dict(e) for e in opp_mzone],
            "core_errors": list(d.session.core.errors),
            "unclosed_steps": len(self_st["steps"]) - self_st["idx"],
            "unclosed_opp": len(opp_st["steps"]) - opp_st["idx"],
        }
    except Exception as exc:
        return {"label": label, "ok": False,
                "error": type(exc).__name__ + ":" + str(exc),
                "trace": trace, "warnings": warnings, "mismatch": None,
                "events": [], "zones": {}, "final": None,
                "hand_sent": list(hand), "opp_hand_sent": list(opp_hand)}
    finally:
        try:
            d.close()
            corpus.close()
        except Exception:
            pass


def _snapshot(d):
    snap = d.session.snapshot2()
    out = {}
    for pl in ("0", "1"):
        zp = (snap.get("zones") or {}).get(pl) or {}
        out[pl] = {k: [int(e.get("code")) if isinstance(e, dict) else int(e)
                       for e in (zp.get(k) or ())]
                   for k in ("hand", "mzone", "szone", "grave", "extra",
                             "removed")}
    out["turn"] = snap.get("turn_count")
    out["phase"] = snap.get("phase")
    return out


def _brief_events(events):
    out = []
    for e in events or ():
        if not isinstance(e, dict):
            continue
        k = e.get("kind")
        if k in ("chain_activate", "chain_solved", "chain_negated",
                 "chain_disabled", "special_summon", "summon", "draw", "move",
                 "destroy", "damage", "sset", "discard"):
            out.append({x: e.get(x) for x in
                        ("kind", "code", "controller", "desc_code", "player",
                         "count", "reason") if x in e})
    return out


def _zones(d):
    return _snapshot(d)


def check_outcome(res, checks):
    z = res.get("zones") or {}
    z0, z1 = z.get("0") or {}, z.get("1") or {}
    evs = res.get("events") or []
    acts = {int(e.get("code")) for e in evs
            if e.get("kind") == "chain_activate" and e.get("code")}
    act_counts = Counter(int(e.get("code")) for e in evs
                         if e.get("kind") == "chain_activate" and
                         e.get("code"))
    need_chain = Counter(int(ck["cid"]) for ck in (checks or ())
                         if ck.get("kind") == "chain_activated")
    out = {}
    for ck in checks or ():
        k = ck.get("kind")
        cid = int(ck["cid"]) if ck.get("cid") is not None else None
        if k == "in_hand":
            out[ck["id"]] = cid in (z0.get("hand") or [])
        elif k == "not_in_initial_hand":
            out[ck["id"]] = cid not in (res.get("hand_sent") or [])
        elif k == "in_grave":
            out[ck["id"]] = cid in (z0.get("grave") or [])
        elif k == "in_field":
            out[ck["id"]] = cid in (z0.get("mzone") or [])
        elif k == "in_removed":
            out[ck["id"]] = cid in (z0.get("removed") or [])
        elif k == "in_szone":
            out[ck["id"]] = cid in (z0.get("szone") or [])
        elif k == "opp_removed":
            out[ck["id"]] = cid in (z1.get("grave") or []) or \
                cid in (z1.get("removed") or [])
        elif k == "chain_activated":
            out[ck["id"]] = cid in acts and \
                act_counts.get(cid, 0) >= need_chain.get(cid, 1)
        elif k == "draw_at_least":
            out[ck["id"]] = sum(int(e.get("count") or 0) for e in evs
                                if e.get("kind") == "draw") >= int(ck.get("n", 1))
        elif k == "hand_count":
            out[ck["id"]] = len(z0.get("hand") or []) == int(ck["n"])
        elif k == "hand_size_at_least":
            out[ck["id"]] = len(z0.get("hand") or []) >= int(ck["n"])
        else:
            out[ck["id"]] = False
    return out
