"""Core replay/window driving for R11 interference probing."""
from ..choice_filter import prompt_choices
from . import prefix_runner as PR, snapshot_r11 as S11
from .policies import (RESPONSE_PROMPTS, decline_choice, is_decline_label,
                       response_options)


def spec_from_record(rec):
    g = rec.get("generated_from") or {}
    return {
        "name": "r11_replay", "seed": g.get("seed", rec.get("seed", 7)),
        "hand": rec["initial_hand"], "deck": rec["initial_deck_order"],
        "extra": rec["initial_extra"],
        "opp_hand": rec["initial_opp_hand"],
        "opp_deck": rec["initial_opp_deck_order"],
        "opp_extra": rec["initial_opp_extra"],
        "opp_mzone": [], "opp_szone": [], "opp_grave": [],
        "opp_policy": {"mode": "passive"}, "forbidden": set(),
        "forbidden_action_only": False, "turn_limit": 2,
        "self_player": 0, "first_player": 0, "rules": {},
    }


def _pick_label(raw, label):
    for c in raw:
        if c.get("label") == label:
            return c
    for c in raw:
        if (c.get("label") or "").startswith(label):
            return c
    return None


def replay(rec, corpus=None, script_source="lua"):
    return PR.replay_prefix(spec_from_record(rec), rec["actions"],
                            corpus=corpus, script_source=script_source)


def drive_branch(rec, action_labels, window_decisions, corpus=None,
                 max_steps=120, script_source="lua"):
    rp = replay(rec, corpus=corpus, script_source=script_source)
    if not rp.get("ok"):
        return {"ok": False, "reason": rp.get("reason"),
                "windows": [], "decisions_hit": []}
    session = rp["session"]
    ev = rp["ev"]
    actions_left = list(action_labels)
    windows, hit = [], []
    status, failure = None, None
    steps, widx = 0, 0
    active_response = False
    try:
        while steps < max_steps:
            if ev.get("kind") == "end":
                status = "end"
                break
            p = ev["prompt"]
            raw, err = prompt_choices(p)
            if err or not raw:
                failure = err or "empty_choices"
                status = "protocol_error"
                break
            player = p.get("player")
            if player == 1:
                if p["name"] == "SELECT_IDLECMD":
                    if not actions_left:
                        status = "opponent_idle"
                        break
                    want = actions_left[0]
                    choice = _pick_label(raw, want)
                    if choice is None:
                        status = "action_unavailable"
                        failure = want
                        break
                    actions_left = actions_left[1:]
                    active_response = False
                else:
                    choice = decline_choice(raw)
            elif player == 0:
                if p["name"] == "SELECT_IDLECMD":
                    status = "our_turn"
                    break
                opts = response_options(p["name"], raw)
                if opts:
                    choice = None
                    if widx in window_decisions:
                        didx = int(window_decisions[widx])
                        if 0 <= didx < len(opts):
                            choice = opts[didx]
                            hit.append({"window": widx,
                                        "label": choice.get("label")})
                            active_response = True
                    windows.append({
                        "window": widx, "prompt": p["name"],
                        "options": [{"index": i, "label": c.get("label")}
                                    for i, c in enumerate(opts)]})
                    widx += 1
                    if choice is None:
                        choice = decline_choice(raw)
                elif active_response and p["name"] not in RESPONSE_PROMPTS:
                    choice = next((c for c in raw if not is_decline_label(
                        c.get("label"))), raw[0])
                else:
                    choice = decline_choice(raw)
            else:
                choice = decline_choice(raw)
            session.respond(choice)
            ev = session.advance()
            steps += 1
    finally:
        snap = session.snapshot2()
        session.close()
        if rp.get("owns_corpus") and hasattr(rp.get("corpus"), "close"):
            rp["corpus"].close()
    return {"ok": failure is None, "status": status, "failure": failure,
            "windows": windows, "decisions_hit": hit,
            "steps": steps, "final_snap": snap,
            "final_state": S11.full_state(snap),
            "actions_left": actions_left}


def baseline_action(rec, action_labels, corpus=None):
    return drive_branch(rec, action_labels, {}, corpus=corpus)


