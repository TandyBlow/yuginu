"""Deterministic scripted duel runner with CA snapshots at every prompt."""
from ..native_duel import DuelSession
from ..choice_filter import prompt_choices
from ..card_data import FILLERS
from .card_advantage import visible_ca, ca_delta, is_stable, time_rank, rank_label


def base_spec(**kw):
    spec = {
        "name": "r3_scripted", "seed": 7, "turn_limit": 2,
        "hand": [], "deck": (FILLERS * 4)[:35], "extra": [],
        "opp_deck": (FILLERS * 4)[:35], "opp_hand": [],
        "opp_mzone": [], "opp_szone": [],
        "opp_policy": {"mode": "passive"}, "forbidden": set(),
        "symmetry_prune": {"unselect": True, "position": False, "place": False},
    }
    spec.update(kw)
    return spec


def choose_by_prefix(raw, prefs):
    for pref in prefs:
        for c in raw:
            if c["label"].startswith(pref):
                return c
    for key in ("no_chain", "to_ep", "finish", "cancel", "no:", "place:none", "position:1"):
        for c in raw:
            if c["label"].startswith(key):
                return c
    return raw[0] if raw else None


def run_scripted(spec, chooser, mode="lua", max_steps=80, stop_fn=None):
    """Drive a duel. chooser(prompt, raw, session, step, snap) -> choice."""
    session = DuelSession(spec, mode=mode, extended=True)
    try:
        ev = session.advance()
        initial = session.snapshot2()
        snap = initial
        steps = []
        limit = spec.get("turn_limit", 2)
        for step in range(max_steps):
            if ev["kind"] != "prompt":
                break
            p = ev["prompt"]
            snap = session.snapshot2()
            if session.turn_count() > limit:
                break
            raw, err = prompt_choices(p)
            if err:
                steps.append({"step": step, "prompt": p["name"], "blocked": err,
                              "ca": visible_ca(snap)["value"]})
                break
            ch = chooser(p, raw, session, step, snap)
            if ch is None:
                break
            rec = {
                "step": step, "prompt": p["name"], "player": p.get("player"),
                "choice": ch["label"], "stable": is_stable(p, session.chain_active),
                "rank": time_rank(snap), "rank_name": rank_label(time_rank(snap)),
                "ca": visible_ca(snap), "delta": ca_delta(initial, snap),
                "lp": list(snap.get("lp", ())),
                "blocked_effects": list(snap.get("blocked_effects", ())),
            }
            steps.append(rec)
            if stop_fn is not None and stop_fn(rec, session, snap):
                session.respond(ch)
                ev = session.advance()
                break
            session.respond(ch)
            ev = session.advance()
        final = session.snapshot2()
        return {
            "initial_ca": visible_ca(initial), "final_ca": visible_ca(final),
            "delta": ca_delta(initial, final), "steps": steps,
            "final_prompt": ev.get("prompt", {}).get("name") if ev["kind"] == "prompt" else ev["kind"],
            "final_snapshot": final,
            "blocked_effects": list(final.get("blocked_effects", ())),
        }
    finally:
        session.close()
