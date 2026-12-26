"""Scenario A opponent expansion routes and real legal response windows."""
import hashlib
import time

from experiments.circular_v2.r258 import engine as E, events_ext as EV
from experiments.circular_v2.r258 import state_ext as SE
from experiments.circular_v2.r18 import info as INFO, ordering as O

PASS_PREF = ("no_chain", "no:", "cancel", "no", "finish")


def pass_choice(legal):
    for pref in PASS_PREF:
        for c in legal:
            lab = str(c.get("label"))
            if lab == pref or lab.startswith(pref + ":"):
                return c
    return legal[0] if legal else None


def _public_state(snap, self_player):
    st = SE.from_snapshot(snap)
    ps = st["players"][str(self_player)]
    op = st["players"][str(self_player ^ 1)]
    return {
        "turn": snap.get("turn_count"), "phase": snap.get("phase"),
        "turn_player": snap.get("turn_player"), "lp": list(snap.get("lp") or ()),
        "deck_counts": list(snap.get("deck_counts") or ()),
        "our_hand": [e["code"] for e in ps["hand"]],
        "our_mzone": [e["code"] for e in ps["mzone"]],
        "our_szone": [e["code"] for e in ps["szone"]],
        "our_grave": [e["code"] for e in ps["grave"]],
        "our_removed": [e["code"] for e in ps["banished"]],
        "opp_mzone": [e["code"] for e in op["mzone"]],
        "opp_szone": [e["code"] for e in op["szone"]],
        "opp_grave": [e["code"] for e in op["grave"]],
        "opp_removed": [e["code"] for e in op["banished"]],
        "opp_extra_faceup": [e["code"] for e in op["extra_faceup"]],
        "opp_hand_count": len(op["hand"]),
        "opp_deck_count": op["deck_count"],
        "chain": snap.get("chain") or [],
        "normal_summon_activity": snap.get("normal_summon_activity"),
        "restrictions": snap.get("restrictions"),
        "activity": snap.get("activity"),
    }


def _window_context(snap, events, since, self_player):
    recent = [dict(e) for e in events[since:]]
    paid = []
    for e in recent:
        if e.get("kind") != "move":
            continue
        frm, to = e.get("from") or {}, e.get("to") or {}
        if int(frm.get("location") or 0) in (2, 4, 8) and \
                int(to.get("location") or 0) in (16, 32):
            paid.append({"code": e.get("code"), "from": frm, "to": to,
                         "reason": e.get("reason")})
    return {
        "recent_event_kinds": [e.get("kind") for e in recent][-16:],
        "last_chain_activate": next(
            (e for e in reversed(recent) if e.get("kind") == "chain_activate"),
            None),
        "last_chain_solved": next(
            (e for e in reversed(recent) if e.get("kind") == "chain_solved"),
            None),
        "recent_paid_costs": paid[-8:],
        "opponent_normal_summon_activity": (
            snap.get("normal_summon_activity") or [0, 0]),
    }


def drive_route(spec, watch_cids=(), max_steps=350, record_all_windows=True,
                stop_on_self_turn=True, collect_actions=False):
    t0 = time.perf_counter()
    r = E.open_arena(spec)
    self_player = int(spec.get("self_player", 0))
    windows, steps, reason = [], 0, "max_steps"
    actions = []
    since_events = 0
    action_sig = hashlib.sha1()
    try:
        while r.at_prompt() and steps < max_steps:
            snap = r.snapshot2()
            if stop_on_self_turn and snap.get("turn_player") == self_player:
                reason = "turn_switched"
                break
            p = r.prompt()
            legal, meta = E.choices(r)
            pl = p.get("player")
            if pl == self_player:
                hit = [c for c in legal
                       if any(f"c{int(cid)}" in str(c.get("label"))
                              for cid in (watch_cids or ()))]
                active = [c for c in legal
                          if c not in [pass_choice(legal)]]
                if hit or (record_all_windows and active):
                    windows.append({
                        "step": steps, "prompt": p.get("name"),
                        "player": pl, "prefix_len": len(r.actions),
                        "legal_labels": [c.get("label") for c in legal],
                        "watch_hit_labels": [c.get("label") for c in hit]
                        if watch_cids else [],
                        "active_labels": [c.get("label") for c in active],
                        "public": _public_state(snap, self_player),
                        "context": _window_context(
                            snap, r.session.events, since_events, self_player),
                        "events_seen": len(r.session.events),
                        "window_idx": len(windows),
                    })
                ch = pass_choice(legal)
            else:
                obs = INFO.public_observation(snap, pl)
                ordered = O.order_choices(p, legal, obs, pl)
                ch = ordered[0] if ordered else (legal[0] if legal else None)
            if ch is None:
                reason = "no_legal_choice"
                break
            action_sig.update(str(ch.get("label")).encode("utf-8"))
            E.respond(r, ch)
            actions = list(r.actions)
            since_events = len(r.session.events)
            steps += 1
        events = [dict(e) for e in r.session.events]
        final_snap = r.snapshot2()
        final_state = SE.from_snapshot(final_snap)
    finally:
        r.close()
    ev = EV.classify(events)
    return {
        "spec_hash": hashlib.sha1(
            str((spec.get("seed"), spec.get("self_player"),
                 spec.get("hand"), spec.get("opp_hand"),
                 spec.get("opp_deck"))).encode()).hexdigest()[:16],
        "steps": steps, "stop_reason": reason,
        "truncated": reason == "max_steps",
        "windows": windows, "window_count": len(windows),
        "actions": actions if collect_actions else None,
        "action_sig": action_sig.hexdigest()[:16],
        "opponent_hand": list(spec.get("opp_hand") or ()),
        "our_hand": list(spec.get("hand") or ()),
        "final_public": _public_state(final_snap, self_player),
        "final_state": final_state,
        "events_summary": {"counts": ev["counts"],
                           "summons": ev["summons"],
                           "chain_activates": [
                               {"code": e.get("code"),
                                "controller": e.get("controller"),
                                "location": e.get("location"),
                                "sequence": e.get("sequence")}
                               for e in events
                               if e.get("kind") == "chain_activate"],
                           "negations": {k: v for k, v in
                                         ev["negations"].items()
                                         if k != "links"},
                           "draws": [e for e in events
                                     if e.get("kind") == "draw"]},
        "elapsed_s": round(time.perf_counter() - t0, 3),
    }


def window_summary(route):
    return {"windows": route["window_count"], "steps": route["steps"],
            "stop_reason": route["stop_reason"],
            "truncated": route["truncated"],
            "final_field": route["final_public"]["opp_mzone"],
            "final_szone": route["final_public"]["opp_szone"],
            "final_hand_count": route["final_public"]["opp_hand_count"],
            "final_lp": route["final_public"]["lp"]}
