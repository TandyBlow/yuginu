"""Counterfactual interference execution from a real window checkpoint."""
from experiments.circular_v2.r258 import branch_util as BU
from experiments.circular_v2.r258 import capability_pred as CP
from experiments.circular_v2.r258 import engine as E, events_ext as EV
from experiments.circular_v2.r258 import routes as RT
from experiments.circular_v2.r18 import info as INFO, ordering as O

TARGET_PROMPTS = BU.TARGET_PROMPTS


def execute_branch(spec, actions, prefix_len, card_cid=None, choice_label=None,
                   second_cid=None, target_label=None, max_steps=300,
                   collect_events=True, starter_codes=None, search=False,
                   max_nodes=24, time_limit=0.8):
    """Run one legal choice (or pass) and continue fixed-route/replan."""
    r = BU.open_at_window(spec, actions, prefix_len)
    self_player = int(spec.get("self_player", 0))
    prior_chain = r.snapshot2().get("chain") or []
    suffix = list(actions[int(prefix_len):])
    event_start = len(r.session.events)
    chosen = None
    second_used = False
    second_chosen = None
    target_choices = []
    fixed_status = "not_applicable"
    replan_status = "not_needed"
    interrupted_at = None
    steps = 0
    try:
        if card_cid is not None:
            legal, hits = BU.offered_choices(r, card_cid)
            if choice_label is not None:
                hits = [c for c in hits if str(c.get("label")) ==
                        str(choice_label)] or hits
            if not hits:
                return {"ok": False, "reason": "not_offered", "cid": card_cid,
                        "prompt": r.prompt().get("name") if r.at_prompt() else None,
                        "legal_labels": [c.get("label") for c in legal]}
            chosen = hits[0]
            E.respond(r, chosen)
            steps += 1
            ptr = 0
            pending_second = second_cid
            while r.at_prompt() and steps < max_steps:
                snap = r.snapshot2()
                if snap.get("turn_player") == self_player:
                    break
                p = r.prompt()
                legal, _ = E.choices(r)
                pl = p.get("player")
                if pl == self_player:
                    if p.get("name") in TARGET_PROMPTS:
                        target_choices = [c.get("label") for c in legal]
                        tc = BU.choose_target(r, legal, target_label)
                        if tc is not None:
                            E.respond(r, tc)
                            steps += 1
                            continue
                    ch2 = None
                    if pending_second is not None:
                        _, hits2 = BU.offered_choices(r, pending_second)
                        if hits2:
                            ch2 = hits2[0]
                            second_used = True
                            second_chosen = ch2.get("label")
                            pending_second = None
                    ch = ch2 if ch2 is not None else RT.pass_choice(legal)
                else:
                    if fixed_status in ("not_applicable", "running"):
                        ch, ptr, st = BU.match_suffix(
                            p.get("name"), legal, suffix, ptr, pl)
                        if st == "matched":
                            fixed_status = "running"
                        elif st == "pass_extra":
                            if fixed_status == "not_applicable":
                                fixed_status = "running"
                        elif st == "exhausted":
                            fixed_status = "completed"
                            ch = None
                        else:
                            fixed_status = "interrupted"
                            interrupted_at = steps
                            ch = None
                    else:
                        ch = None
                    if ch is None:
                        if fixed_status == "interrupted" and \
                                replan_status == "not_needed":
                            replan_status = "greedy"
                        obs = INFO.public_observation(snap, pl)
                        ordered = O.order_choices(p, legal, obs, pl)
                        ch = ordered[0] if ordered else (legal[0] if legal
                                                        else None)
                if ch is None:
                    break
                E.respond(r, ch)
                steps += 1
            if fixed_status == "running":
                fixed_status = "completed"
            elif fixed_status == "not_applicable":
                fixed_status = "interrupted"
            if fixed_status == "interrupted" and replan_status == "not_needed":
                replan_status = "greedy"
            if replan_status == "greedy" and (
                    not r.at_prompt() or
                    r.snapshot2().get("turn_player") == self_player):
                replan_status = "completed"
        else:
            ptr = 0
            fixed_status = "running"
            while r.at_prompt() and steps < max_steps:
                snap = r.snapshot2()
                if snap.get("turn_player") == self_player:
                    break
                p = r.prompt()
                legal, _ = E.choices(r)
                pl = p.get("player")
                if pl == self_player:
                    ch = RT.pass_choice(legal)
                else:
                    ch, ptr, st = BU.match_suffix(
                        p.get("name"), legal, suffix, ptr, pl)
                    if st == "exhausted":
                        fixed_status = "completed"
                        ch = None
                    elif ch is None:
                        fixed_status = "interrupted"
                        if replan_status == "not_needed":
                            replan_status = "greedy"
                    if ch is None:
                        obs = INFO.public_observation(snap, pl)
                        ordered = O.order_choices(p, legal, obs, pl)
                        ch = ordered[0] if ordered else (legal[0] if legal
                                                        else None)
                if ch is None:
                    break
                E.respond(r, ch)
                steps += 1
            if fixed_status == "running":
                fixed_status = "completed"
            if replan_status == "greedy":
                replan_status = "completed"
        final_state, _ = E.snapshot(r)
        events = [dict(e) for e in r.session.events[event_start:]]
        ctx = [{"kind": "chain_activate", "code": int(l.get("code") or 0),
                "controller": l.get("controller"),
                "desc_code": l.get("desc_code"),
                "desc_index": l.get("desc_index")} for l in prior_chain]
        ev = EV.classify(ctx + events)
        links = [{"code": l.get("code"), "controller": l.get("controller"),
                  "classification": l.get("classification"),
                  "negated_activation_by": l.get("negated_activation_by"),
                  "negated_effect_by": l.get("negated_effect_by")}
                 for l in ev.get("links") or ()]
        caps = CP.capability_set(final_state, self_player ^ 1,
                                 starter_codes=starter_codes)
        raw_events = events if collect_events else []
    finally:
        r.close()
    return {
        "ok": True, "cid": card_cid, "chosen": chosen.get("label") if chosen
        else None, "second": second_cid, "second_used": second_used,
        "second_chosen": second_chosen, "target_label": target_label,
        "target_choices": target_choices, "steps": steps,
        "fixed_route_status": fixed_status, "replan_status": replan_status,
        "interrupted_at_step": interrupted_at,
        "final_state": final_state, "final_snapshot_public": {
            "turn": final_state.get("turn"), "phase": final_state.get("phase"),
            "lp": [final_state["players"]["0"]["lp"],
                   final_state["players"]["1"]["lp"]],
        },
        "capabilities": caps,
        "events_summary": {"counts": ev["counts"], "summons": ev["summons"],
                           "negations": {k: v for k, v in
                                         ev["negations"].items()
                                         if k != "links"},
                           "links": links, "prior_chain_len": len(prior_chain),
                           "draws": [e for e in events
                                     if e.get("kind") == "draw"],
                           "moves": [e for e in events
                                     if e.get("kind") == "move"]},
        "events": raw_events,
    }
