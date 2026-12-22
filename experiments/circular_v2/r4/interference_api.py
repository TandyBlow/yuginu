"""Generic interference-window enumeration and replanning interface."""
from ..choice_filter import prompt_choices
from ..goaless_options import resolve_spec
from ..native_duel import DuelSession, find_root
from ..replay import entry_to_choice, prompt_hash


def visible_state(snap, viewer):
    """Public/known view: hides opponent hand identities and both deck orders."""
    if snap is None:
        return None
    zones = {}
    for p in ("0", "1"):
        src = snap["zones"][p]
        zones[p] = {name: [{"code": c["code"], "sequence": c["sequence"],
                            "position": c["position"], "disabled": c["disabled"],
                            "overlays": [o["code"] for o in c.get("overlays", ())]}
                           for c in src[name]]
                    for name in ("hand", "mzone", "szone", "grave", "removed", "extra")}
    zones[str(1 - int(viewer))]["hand"] = []
    return {
        "turn_player": snap["turn_player"], "turn_count": snap["turn_count"],
        "phase": snap["phase"], "lp": list(snap["lp"]),
        "deck_counts": list(snap["deck_counts"]), "zones": zones,
        "opponent_hand_count": len(snap["zones"][str(1 - int(viewer))]["hand"]),
        "normal_summon_activity": list(snap["normal_summon_activity"]),
        "chain": list(snap["chain"]),
    }


def _window(session, prompt, ev, work, snap_before=True):
    raw, err = prompt_choices(prompt)
    if err:
        return {"step": len(work), "prompt": prompt["name"],
                "error": err, "choices": [], "reject_labels": [],
                "snapshot_before": None}
    labels = [c["label"] for c in raw]
    rejects = [l for l in labels if l.startswith(
        ("no_chain", "cancel", "no:", "finish"))]
    before = session.snapshot2() if snap_before else None
    return {"step": len(work), "prompt": prompt["name"],
            "prompt_hash": prompt_hash(prompt), "player": prompt.get("player"),
            "choices": labels, "reject_labels": rejects,
            "snapshot_before": before}


def collect_windows(spec, prefix, cfg, root=None, corpus=None, max_windows=64):
    root = root or find_root()
    work_spec = resolve_spec(spec, cfg.pruning_mode, cfg.symmetry_prune())
    session = DuelSession(work_spec, mode=cfg.pruning_mode, corpus=corpus, root=root,
                          extended=True, script_source=cfg.script_source,
                          strict_scripts=cfg.strict_scripts)
    self_player = int(spec.get("self_player", 0))
    windows = []
    try:
        ev = session.advance()
        for idx, ent in enumerate(prefix):
            if ev["kind"] != "prompt":
                break
            p = ev["prompt"]
            if p.get("player") != self_player and len(windows) < max_windows:
                w = _window(session, p, ev, prefix[:idx])
                w["prefix_index"] = idx
                windows.append(w)
            if ent.get("pt") != p["name"] or ent.get("ph") != prompt_hash(p):
                raise RuntimeError(f"prompt mismatch at step {idx}")
            session.respond(entry_to_choice(ent))
            ev = session.advance()
        if ev["kind"] == "prompt" and ev["prompt"].get("player") != self_player:
            w = _window(session, ev["prompt"], ev, prefix)
            w["prefix_index"] = len(prefix)
            windows.append(w)
        return {"windows": windows, "prefix_len": len(prefix)}
    finally:
        session.close()


def probe_window(spec, prefix, window_index, choice_label, cfg, root=None, corpus=None):
    """Replay to a window, save before/after states, apply one interference action."""
    root = root or find_root()
    work_spec = resolve_spec(spec, cfg.pruning_mode, cfg.symmetry_prune())
    session = DuelSession(work_spec, mode=cfg.pruning_mode, corpus=corpus, root=root,
                          extended=True, script_source=cfg.script_source,
                          strict_scripts=cfg.strict_scripts)
    self_player = int(spec.get("self_player", 0))
    try:
        ev = session.advance()
        seen = 0
        for idx, ent in enumerate(prefix):
            if ev["kind"] != "prompt":
                return {"ok": False, "reason": "ended_before_window"}
            p = ev["prompt"]
            if p.get("player") != self_player:
                if seen == window_index:
                    break
                seen += 1
            if ent.get("pt") != p["name"] or ent.get("ph") != prompt_hash(p):
                return {"ok": False, "reason": "prompt_mismatch", "step": idx}
            session.respond(entry_to_choice(ent))
            ev = session.advance()
        if ev["kind"] != "prompt":
            return {"ok": False, "reason": "no_current_prompt"}
        p = ev["prompt"]
        if p.get("player") == self_player:
            return {"ok": False, "reason": "not_an_interference_window"}
        raw, err = prompt_choices(p)
        if err:
            return {"ok": False, "reason": "unsupported_prompt", "error": err}
        choice = next((c for c in raw if c["label"] == choice_label), None)
        if choice is None:
            return {"ok": False, "reason": "choice_not_legal",
                    "choices": [c["label"] for c in raw]}
        before = session.snapshot2()
        new_prefix = [dict(e) for e in prefix[:idx]]
        session.respond(choice)
        ev2 = session.advance()
        after = session.snapshot2() if ev2["kind"] != "end" else session.snapshot2()
        new_prefix.append({"kind": choice["kind"],
                           "value": choice["value"] if choice["kind"] == "i"
                           else choice["value"].hex(),
                           "label": choice["label"], "pt": p["name"],
                           "ph": prompt_hash(p)})
        return {"ok": True, "choice": choice_label, "step": idx,
                "snapshot_before": before, "snapshot_after": after,
                "next_kind": ev2["kind"],
                "next_prompt": (ev2.get("prompt") or {}).get("name"),
                "new_prefix": new_prefix,
                "remaining": len(raw) - 1}
    finally:
        session.close()


class InterferenceBudget:
    def __init__(self, limit):
        if limit < 0:
            raise ValueError("limit must be >= 0")
        self.limit = limit
        self.used = 0

    @property
    def remaining(self):
        return self.limit - self.used

    def use(self):
        if self.used >= self.limit:
            raise RuntimeError("interference limit reached")
        self.used += 1
        return self.remaining

    def allow(self):
        return self.remaining > 0
