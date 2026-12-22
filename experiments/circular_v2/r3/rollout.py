"""Pass-oriented continuation from a stored prefix to horizon checkpoints."""
from ..native_duel import DuelSession
from ..replay import entry_to_choice, prompt_hash
from ..choice_filter import prompt_choices, p0_legal_choices
from ..opponent import select as opp_select
from .card_advantage import visible_ca, ca_delta, is_stable, time_rank, rank_label, PHASE_END


def _pass_choice(legal, prompt):
    labels = [c["label"] for c in legal]
    if prompt.get("player") == 0 and prompt.get("name") == "SELECT_IDLECMD":
        for c in legal:
            if c["label"] == "to_ep":
                return c
    for pref in ("no_chain", "no:", "finish", "cancel", "place:none", "position:1"):
        for c in legal:
            if c["label"].startswith(pref):
                return c
    return legal[0] if legal else None


def _checkpoints(states):
    out = {}

    def pick(name, fn):
        rows = [s for s in states if fn(s)]
        if rows:
            out[name] = rows[-1] if name.endswith("mp_end") else rows[0]

    pick("own_mp_end", lambda s: s["turn"] == 1 and s["player"] == 0
         and s["phase"] != PHASE_END and s["to_ep"])
    pick("own_end", lambda s: s["turn"] == 1 and s["player"] == 0 and s["phase"] == PHASE_END)
    if "own_end" not in out:
        rows = [s for s in states if s["turn_started"] and s["turn"] == 2]
        if rows:
            out["own_end"] = rows[0]
    pick("opp_mp_end", lambda s: s["turn"] == 2 and s["player"] == 1
         and s["phase"] != PHASE_END and s["to_ep"])
    pick("opp_end", lambda s: s["turn"] == 2 and s["player"] == 1 and s["phase"] == PHASE_END)
    if "opp_end" not in out:
        rows = [s for s in states if s["turn_started"] and s["turn"] == 3]
        if rows:
            out["opp_end"] = rows[0]
    rows = [s for s in states if s["turn"] == 3 and s["player"] == 0]
    if rows:
        out["next_own_turn"] = rows[0]
    return out


def rollout_prefix(spec, prefix, mode="v2", root=None, corpus=None,
                   max_turns=2, max_steps=200, track_unstable=False):
    session = DuelSession(spec, mode=mode, root=root, corpus=corpus, extended=True)
    try:
        ev = session.advance()
        initial = session.snapshot2()
        for i, ent in enumerate(prefix):
            if ev["kind"] != "prompt":
                raise RuntimeError(f"prefix ended before step {i}")
            p = ev["prompt"]
            if ent.get("pt") != p["name"] or ent.get("ph") != prompt_hash(p):
                raise RuntimeError(f"prompt mismatch at step {i}")
            session.respond(entry_to_choice(ent))
            ev = session.advance()
        states, steps = [], []
        prev_turn = session.snapshot2()["turn_count"] if ev["kind"] == "prompt" else None
        for step in range(max_steps):
            if ev["kind"] != "prompt":
                break
            p = ev["prompt"]
            snap = session.snapshot2()
            if session.turn_count() > max_turns and not (
                    prev_turn is not None and prev_turn <= max_turns):
                break
            chain = tuple(session.chain_active)
            stable = is_stable(p, chain)
            ca = visible_ca(snap)
            rec = {
                "step": step, "prompt": p["name"], "player": p.get("player"),
                "stable": stable, "chain_active": list(chain),
                "turn": snap["turn_count"], "player_turn": snap["turn_player"],
                "phase": snap["phase"], "turn_started": prev_turn not in (None, snap["turn_count"]),
                "rank": time_rank(snap), "rank_name": rank_label(time_rank(snap)),
                "ca": ca, "delta": ca_delta(initial, snap),
                "to_ep": bool(p.get("to_ep")) if p.get("name") == "SELECT_IDLECMD" else False,
            }
            prev_turn = snap["turn_count"]
            steps.append(rec)
            if stable or track_unstable:
                states.append(rec)
            if session.turn_count() > max_turns:
                break
            if p.get("player") == 1:
                raw, err = prompt_choices(p)
                ch = opp_select(p, raw, session, spec) if not err else None
            else:
                legal, meta = p0_legal_choices(p, spec)
                if meta.get("blocked"):
                    break
                ch = _pass_choice(legal, p)
            if ch is None:
                break
            session.respond(ch)
            ev = session.advance()
        stable_states = [s for s in states if s["stable"]]
        cp = _checkpoints(stable_states)
        return {
            "initial_ca": visible_ca(initial), "final_ca": visible_ca(session.snapshot2()),
            "final_delta": ca_delta(initial, session.snapshot2()),
            "checkpoints": cp, "states": stable_states, "steps": steps,
            "final_prompt": ev.get("prompt", {}).get("name") if ev["kind"] == "prompt" else ev["kind"],
            "stable_peak": max((s["ca"]["value"] for s in stable_states), default=None),
            "stable_all": stable_states,
            "blocked_effects": list(session.snapshot2().get("blocked_effects", ())),
        }
    finally:
        session.close()
