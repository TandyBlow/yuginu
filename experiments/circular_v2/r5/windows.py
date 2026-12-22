"""Generic opponent interference window enumeration."""
from ..choice_filter import prompt_choices
from ..goaless_options import resolve_spec
from ..native_duel import DuelSession
from ..replay import entry_to_choice, prompt_hash

PASS_PREFIXES = ("no_chain", "cancel", "no:", "finish", "to_ep", "to_bp",
                 "place:none")


def _is_pass(label):
    return label in PASS_PREFIXES or label.startswith(PASS_PREFIXES)


def _is_active(prompt, choice):
    prefix = choice["label"].split(":", 1)[0]
    if prompt.get("name") == "SELECT_CHAIN" and prefix == "chain":
        return True
    if prompt.get("name") == "SELECT_EFFECTYN" and prefix == "yes":
        return True
    return False


def strip_snap(snap):
    if snap is None:
        return None
    return {k: v for k, v in snap.items() if k != "raw"}


def enumerate_windows(spec, prefix, cfg, root, corpus=None, include_snap=True,
                      max_windows=None):
    """Enumerate voluntary opponent activation windows along a route prefix.

    Only windows during our turn or inside a chain with our activation count
    as interference opportunities; forced chains are counted separately.
    """
    work_spec = resolve_spec(spec, cfg.pruning_mode, cfg.symmetry_prune())
    session = DuelSession(work_spec, mode=cfg.pruning_mode, corpus=corpus,
                          root=root, extended=True, script_source=cfg.script_source,
                          strict_scripts=cfg.strict_scripts,
                          allow_missing_scripts=cfg.allow_missing_scripts)
    self_player = int(spec.get("self_player", 0))
    windows, forced = [], 0
    turn_player = self_player
    chain, ev_ptr = [], 0
    total_opp = blocked_at = 0
    final = {"kind": None, "prompt": None}
    try:
        ev = session.advance()
        for idx in range(len(prefix) + 1):
            if ev["kind"] != "prompt":
                final = {"kind": ev["kind"], "prompt": None}
                break
            p = ev["prompt"]
            for e in session.events[ev_ptr:]:
                if e["kind"] == "new_turn":
                    turn_player = e["player"]
                    chain = []
                elif e["kind"] == "chain_activate":
                    chain.append((e["code"], e["controller"]))
                elif e["kind"] == "chain_end":
                    chain = []
            ev_ptr = len(session.events)
            raw, err = prompt_choices(p)
            if err:
                blocked_at = idx
                final = {"kind": "blocked", "prompt": p.get("name"), "error": err}
                break
            if p.get("player") != self_player:
                total_opp += 1
                active = [c for c in raw if _is_active(p, c)]
                pass_labels = [c["label"] for c in raw if _is_pass(c["label"])]
                context = (turn_player == self_player or
                           any(ctrl == self_player for _, ctrl in chain))
                if active and context:
                    if pass_labels:
                        if max_windows is None or len(windows) < max_windows:
                            windows.append({
                                "step": idx, "prompt": p["name"],
                                "prompt_hash": prompt_hash(p), "type": p.get("type"),
                                "player": p.get("player"), "turn_player": turn_player,
                                "chain": [list(x) for x in chain],
                                "active_choices": [c["label"] for c in active],
                                "pass_label": pass_labels[0],
                                "all_choices": [c["label"] for c in raw],
                                "snapshot_before": session.snapshot2()
                                if include_snap else None,
                            })
                    else:
                        forced += 1
            if idx == len(prefix):
                final = {"kind": "prompt", "prompt": p.get("name"),
                         "player": p.get("player")}
                break
            ent = prefix[idx]
            if ent.get("pt") != p["name"] or ent.get("ph") != prompt_hash(p):
                return {"ok": False, "reason": "prompt_mismatch", "step": idx,
                        "windows": windows, "forced_windows": forced,
                        "prefix_len": len(prefix)}
            try:
                session.respond(entry_to_choice(ent))
                ev = session.advance()
            except Exception as exc:
                return {"ok": False, "reason": f"replay_error: {exc}",
                        "step": idx, "windows": windows,
                        "forced_windows": forced, "prefix_len": len(prefix)}
        return {"ok": True, "windows": windows, "forced_windows": forced,
                "opponent_prompts": total_opp, "prefix_len": len(prefix),
                "blocked_at": blocked_at, "final": final}
    finally:
        session.close()
