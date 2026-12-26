"""Real-ocgcore verification of concrete-hand routes and turn advancement."""
import time
from collections import Counter

from experiments.circular_v2.r2510 import engine_bind as EB
from experiments.circular_v2.r2510 import engine_verify as EV
from experiments.circular_v2.r252 import engine_exec as EE
from experiments.circular_v2.r255.engine_verify import _snapshot, _zones
from experiments.circular_v2.r259 import engine_choose as EC
from experiments.circular_v2.r252 import prompt_match as PM


def _route_steps(route):
    binding = {"slot_map": {}}
    return EV.steps_to_engine(route, binding)


def _zone_lists(zones, player="0"):
    zp = (zones or {}).get(player) or {}
    return {k: [int(x) for x in (zp.get(k) or ())]
            for k in ("hand", "mzone", "szone", "grave", "removed", "extra")}


def _zone_cmp(route_zones, eng_zones):
    model = {
        "hand": Counter({int(k): int(v) for k, v in
                         (route_zones.get("hand") or {}).items()}),
        "mzone": Counter({int(k): int(v) for k, v in
                          (route_zones.get("field") or {}).items()}),
        "szone": Counter({int(k): int(v) for k, v in
                          (route_zones.get("szone") or {}).items()}),
        "grave": Counter({int(k): int(v) for k, v in
                          (route_zones.get("grave") or {}).items()}),
        "removed": Counter({int(k): int(v) for k, v in
                            (route_zones.get("banished") or {}).items()}),
    }
    eng = {k: Counter(eng_zones.get(k) or []) for k in model}
    diffs = {}
    for k in model:
        if model[k] != eng[k]:
            diffs[k] = {"model": dict(model[k]), "engine": dict(eng[k])}
    return {"equal": not diffs, "diffs": diffs}


def verify_route(deck, hand, route, seed=7, option_modes=("first", "last"),
                 max_prompts=400):
    EB._patch_choose()
    esteps = _route_steps(route)
    checks = EV.final_checks(route)
    out = {"route_id": route.get("route_id"), "ok": False,
           "checks": checks, "engine_steps": esteps, "attempts": []}
    for mode in option_modes:
        t0 = time.time()
        r = EV.run_once(deck, hand, esteps, checks, seed=seed,
                        option_mode=mode, max_prompts=max_prompts)
        zc = None
        if r.get("zones"):
            zl = _zone_lists(r["zones"], "0")
            zc = _zone_cmp(route.get("final_zones") or {}, zl)
        rec = {"option_mode": mode, "executed": r["executed"],
               "run_ok": r["ok"], "checks_all": r["checks_all"],
               "mismatch": r["mismatch"], "error": r["error"],
               "core_errors": r["core_errors"],
               "unclosed_steps": r["unclosed_steps"],
               "zones_engine": _zone_lists(r["zones"], "0")
               if r.get("zones") else None,
               "zones_match_model": zc["equal"] if zc else False,
               "zone_diffs": zc["diffs"] if zc else None,
               "engine_extra_zone": (r.get("zones") or {}).get("0", {})
               .get("extra") if r.get("zones") else None,
               "model_extra_used": route.get("extra_used"),
               "seconds": round(time.time() - t0, 3),
               "trace": r.get("trace"), "move_log": r.get("move_log")}
        out["attempts"].append(rec)
        if rec["executed"] and rec["checks_all"] and \
                rec["zones_match_model"] and not rec["mismatch"]:
            out["ok"] = True
            out["chosen"] = rec
            break
    if "chosen" not in out and out["attempts"]:
        out["chosen"] = out["attempts"][0]
    return out


def _pick_to_ep(raw):
    for c in raw or ():
        if str(c.get("label", "")).startswith("to_ep"):
            return c
    return PM.choose_pass(raw)


def _respond_pass(raw):
    ch = PM.choose_pass(raw)
    if ch is not None:
        return ch
    for pref in ("no_chain", "no:", "cancel", "finish", "no"):
        for c in raw or ():
            if str(c.get("label", "")).startswith(pref):
                return c
    return raw[0] if raw else None


def advance_turns(deck, hand, route, seed=7, max_prompts=500,
                  option_mode="first"):
    """Replay route, then advance real engine through T1, T2 and T3."""
    EB._patch_choose()
    orig_choose = EC.choose

    def choose(name, raw, st, is_self, self_st, opp_st):
        if name == "SELECT_IDLECMD" and st.get("started"):
            st["idx"] += 1
            st["started"] = False
            st["pending"] = []
        if name == "SELECT_OPTION" and option_mode == "last":
            return raw[-1], "option_last"
        return orig_choose(name, raw, st, is_self, self_st, opp_st)
    EC.choose = choose
    sp = EE.make_controlled_spec(
        deck, list(hand), mzone=[], szone=[], grave=[],
        opp_hand=[89631139] * 5, opp_mzone=[], opp_szone=[],
        opp_deck=[89631139] * 30, opp_extra=[], seed=seed)
    sp["turn_limit"] = max(int(sp.get("turn_limit") or 2), 12)
    sp["draw_count"] = 1
    sp["opp_draw_count"] = 1
    root = EE.root_path()
    corpus = EE.make_overlay_corpus(root=root)
    d = EE.Driver(sp, root, corpus)
    self_st = {"steps": [dict(s) for s in _route_steps(route)], "idx": 0,
               "started": False, "pending": []}
    opp_st = {"steps": [], "idx": 0, "started": False, "pending": []}
    trace, marks = [], {}
    mismatch = None
    route_done = False
    ended_main = False
    try:
        for _ in range(max_prompts):
            ev = d.ev
            if ev.get("kind") != "prompt":
                mismatch = {"reason": "duel_ended", "ev": ev.get("kind")}
                break
            p = ev["prompt"]
            name, pl = p["name"], p.get("player")
            raw, err = d.raw()
            if err or not raw:
                mismatch = {"reason": "prompt_error", "prompt": name,
                            "error": err}
                break
            is_self = (pl == d.self_player)
            snap = _zones(d)
            turn = snap.get("turn")
            if not route_done and is_self and \
                    self_st["idx"] >= len(self_st["steps"]) and \
                    not self_st["started"]:
                route_done = True
                if "T0" not in marks:
                    marks["T0"] = {"turn": turn, "phase": snap.get("phase"),
                                   "zones": snap}
            if route_done and name == "SELECT_IDLECMD":
                if is_self and not ended_main:
                    ch = _pick_to_ep(raw)
                    note = "advance_to_end_phase"
                    ended_main = True
                    d.respond(ch, note)
                    trace.append({"prompt": name, "player": pl,
                                  "label": ch["label"], "note": note})
                    snap2 = _zones(d)
                    marks["T1"] = {"turn": snap2.get("turn"),
                                   "phase": snap2.get("phase"),
                                   "zones": snap2}
                    continue
                if not is_self and "T2" not in marks:
                    marks["T2"] = {"turn": turn, "phase": snap.get("phase"),
                                   "zones": snap}
                    ch = _pick_to_ep(raw) or _respond_pass(raw)
                    d.respond(ch, "opp_end_turn")
                    trace.append({"prompt": name, "player": pl,
                                  "label": ch["label"],
                                  "note": "opp_end_turn"})
                    continue
                if is_self and "T2" in marks and "T3" not in marks:
                    marks["T3"] = {"turn": turn, "phase": snap.get("phase"),
                                   "zones": snap}
                    break
            if not route_done:
                st = self_st if is_self else opp_st
                ch, note = EC.choose(name, raw, st, is_self, self_st, opp_st)
                if ch is None:
                    mismatch = {"reason": "plan_step_not_offered",
                                "prompt": name, "player": pl, "note": note,
                                "available": [c["label"] for c in raw][:20]}
                    break
                trace.append({"prompt": name, "player": pl,
                              "label": ch["label"], "note": note,
                              "step": st["idx"]})
                d.respond(ch, note or "")
                continue
            ch = _respond_pass(raw)
            d.respond(ch, "advance_pass")
            trace.append({"prompt": name, "player": pl,
                          "label": ch["label"] if ch else None,
                          "note": "advance_pass"})
        return {"ok": mismatch is None and "T0" in marks,
                "mismatch": mismatch, "milestones": marks,
                "trace": trace, "core_errors": list(d.session.core.errors)}
    except Exception as exc:
        return {"ok": False, "error": type(exc).__name__ + ":" + str(exc),
                "mismatch": mismatch, "milestones": marks, "trace": trace,
                "core_errors": list(d.session.core.errors)}
    finally:
        EC.choose = orig_choose
        try:
            d.close()
            corpus.close()
        except Exception:
            pass
