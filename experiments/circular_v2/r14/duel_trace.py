"""Concrete greedy-vs-greedy MiniDuel trace with action log."""
import random

from .duel_actions import legal_decisions
from .duel_solver import greedy_choice, visible_ca
from .duel_state import make_state
from .vgame_state import count, thaw, total


def _snapshot(st):
    return {
        "active": st.active, "ply": st.ply, "phase": st.phase,
        "lp": list(st.lp), "hand0": thaw(st.hand[0]),
        "hand1": thaw(st.hand[1]), "field0": thaw(st.field[0]),
        "field1": thaw(st.field[1]), "winner": st.winner,
    }


def trace_game(deck0, deck1, hand0, hand1, *, deck_full0, deck_full1,
               horizon=4, seed=0, max_steps=80):
    st = make_state(deck_full0, deck_full1, hand0=hand0, hand1=hand1,
                    horizon=horizon)
    rng = random.Random(seed)
    log = []
    start = _snapshot(st)
    while st.winner is None and len(log) < max_steps:
        actions = legal_decisions(st)
        if not actions:
            break
        dm = 1 - st.active if st.phase == "respond" else st.active
        idx = greedy_choice(st, actions, dm)
        label, outcomes = actions[idx]
        roll = rng.random()
        acc = 0.0
        chosen = outcomes[-1]
        for nxt, p in outcomes:
            acc += p
            if roll <= acc + 1e-12:
                chosen = (nxt, p)
                break
        nxt, p = chosen
        log.append({
            "step": len(log), "player": dm, "label": label,
            "outcome_probability": round(p, 6),
            "lp_after": list(nxt.lp), "winner_after": nxt.winner,
            "visible_ca": visible_ca(nxt),
        })
        st = nxt
    return {
        "seed": int(seed), "horizon": horizon,
        "initial": start, "actions": log,
        "final": _snapshot(st),
        "terminal": {
            "winner": st.winner,
            "winner_label": {0: "self_win", 1: "opp_win", 2: "draw",
                             None: "unfinished"}.get(st.winner),
            "lp": list(st.lp),
            "self_field": thaw(st.field[0]), "opp_field": thaw(st.field[1]),
            "visible_ca": visible_ca(st),
        },
        "steps": len(log),
    }
