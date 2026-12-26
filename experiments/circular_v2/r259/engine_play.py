"""Real-ocgcore plan replay driven by generic step records (R25.9)."""
from experiments.circular_v2.r252 import engine_exec as EE
from experiments.circular_v2.r255.engine_verify import (_brief_events,
                                                       _snapshot, _zones)
from . import engine_choose as EC
from .engine_checks import _move_log, check_outcome2, executed, final_zone_set  # noqa


def replay(deck, hand, steps, opp_steps=(), opp_hand=(), field=(), grave=(),
           szone=(), opp_mzone=(), opp_szone=(), opp_deck=None, opp_extra=(),
           seed=7, max_prompts=160, label="", stop_when_done=True):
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
    opp_st = {"steps": [dict(s) for s in opp_steps], "idx": 0, "started": False,
              "pending": []}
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
            if not raw:
                mismatch = {"reason": "empty_prompt", "prompt": name}
                break
            is_self = (pl == d.self_player)
            st = self_st if is_self else opp_st
            ch, note = EC.choose(name, raw, st, is_self, self_st, opp_st)
            if ch is None:
                step = st["steps"][st["idx"]] if st["idx"] < len(st["steps"]) else None
                mismatch = {"reason": "plan_step_not_offered", "prompt": name,
                            "player": pl, "note": note, "step": step,
                            "available": [c["label"] for c in raw][:20]}
                break
            trace.append({"prompt": name, "player": pl, "label": ch["label"],
                          "note": note, "step": st["idx"],
                          "started": st["started"]})
            d.respond(ch, note or "")
            if stop_when_done and name == "SELECT_IDLECMD" and is_self and \
                    note == "idle_pass" and \
                    self_st["idx"] >= len(self_st["steps"]) and \
                    opp_st["idx"] >= len(opp_st["steps"]):
                break
        final = _snapshot(d)
        raw_ev = d.session.events[ev0:]
        events = _brief_events(raw_ev)
        move_log = _move_log(raw_ev)
        zones = _zones(d)
        return {
            "label": label, "ok": mismatch is None, "mismatch": mismatch,
            "trace": trace, "warnings": warnings, "events": events,
            "move_log": move_log, "zones": zones, "final": final,
            "hand_sent": list(hand), "opp_hand_sent": list(opp_hand),
            "opp_mzone_sent": [dict(e) for e in opp_mzone],
            "core_errors": list(d.session.core.errors),
            "unclosed_steps": max(0, len(self_st["steps"]) - self_st["idx"]),
            "unclosed_opp": max(0, len(opp_st["steps"]) - opp_st["idx"]),
        }
    except Exception as exc:
        return {"label": label, "ok": False,
                "error": type(exc).__name__ + ":" + str(exc),
                "trace": trace, "warnings": warnings, "mismatch": None,
                "events": [], "zones": {}, "final": None,
                "hand_sent": list(hand), "opp_hand_sent": list(opp_hand),
                "core_errors": [], "unclosed_steps": len(self_st["steps"]),
                "unclosed_opp": len(opp_st["steps"])}
    finally:
        try:
            d.close()
            corpus.close()
        except Exception:
            pass


def verify_steps(deck, hand, steps, checks=(), opp_steps=(), opp_hand=(),
                 opp_mzone=(), opp_szone=(), opp_deck=None, seed=7, label=""):
    res = replay(deck, hand, steps, opp_steps=opp_steps, opp_hand=opp_hand,
                 opp_mzone=opp_mzone, opp_szone=opp_szone, opp_deck=opp_deck,
                 seed=seed, label=label)
    ck = check_outcome2(res, checks) if res is not None else {}
    executed_flag = executed(res)
    mismatch = res.get("mismatch")
    if mismatch is None and not executed_flag:
        mismatch = {"reason": "step_not_executed",
                    "unclosed_steps": res.get("unclosed_steps"),
                    "unclosed_opp": res.get("unclosed_opp"),
                    "core_errors": res.get("core_errors")}
    ok = bool(executed_flag and checks and all(ck.values()))
    return {"ok": ok, "executed": executed_flag, "checks": ck,
            "checks_all": bool(checks and all(ck.values())),
            "mismatch": mismatch, "error": res.get("error"),
            "core_errors": res.get("core_errors"),
            "events": res.get("events"), "trace": res.get("trace"),
            "zones": res.get("zones"), "final": res.get("final"),
            "unclosed_steps": res.get("unclosed_steps"),
            "unclosed_opp": res.get("unclosed_opp"),
            "raw": res}
