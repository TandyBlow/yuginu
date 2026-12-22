"""Apply one opponent interference choice and settle follow-through."""
from pathlib import Path

from ..choice_filter import prompt_choices, p0_legal_choices
from ..goaless_options import resolve_spec
from ..native_duel import DuelSession
from ..replay import entry_to_choice, make_entry, prompt_hash
from ..resource_model import CardMeta, realized_features, compact_features
from .windows import _is_pass, strip_snap


def _replay_to(spec, prefix, window, cfg, root, corpus):
    work_spec = resolve_spec(spec, cfg.pruning_mode, cfg.symmetry_prune())
    session = DuelSession(work_spec, mode=cfg.pruning_mode, corpus=corpus,
                          root=root, extended=True, script_source=cfg.script_source,
                          strict_scripts=cfg.strict_scripts,
                          allow_missing_scripts=cfg.allow_missing_scripts)
    ev = session.advance()
    initial = session.snapshot2()
    for idx, ent in enumerate(prefix[:window["step"]]):
        p = ev["prompt"]
        if ent.get("pt") != p["name"] or ent.get("ph") != prompt_hash(p):
            session.close()
            raise RuntimeError(f"prompt mismatch at {idx}")
        session.respond(entry_to_choice(ent))
        ev = session.advance()
    p = ev["prompt"]
    if p["name"] != window["prompt"] or prompt_hash(p) != window["prompt_hash"]:
        session.close()
        raise RuntimeError(f"window mismatch at {window['step']}")
    return session, ev, initial, work_spec


def _outcome(session, ev, work, initial, meta, self_player, extra=None):
    snap = session.snapshot2()
    feats = compact_features(realized_features(
        initial, snap, list(session.events), meta, self_player=self_player))
    out = {"ok": True, "kind": "prompt" if ev["kind"] == "prompt" else ev["kind"],
           "prefix": list(work), "step": len(work),
           "snapshot": strip_snap(snap), "features": feats}
    if ev["kind"] == "prompt":
        out["prompt"] = ev["prompt"]["name"]
        out["player"] = ev["prompt"].get("player")
    if extra:
        out.update(extra)
    return out


def _settle_branch(work_spec, spec, session, ev, work, initial, meta,
                   self_player, path):
    follow = []
    branch_index = len(path)
    while True:
        if ev["kind"] == "end":
            return _outcome(session, ev, work, initial, meta, self_player,
                            {"kind": "terminal", "termination": "duel_end",
                             "followthrough": follow})
        p = ev["prompt"]
        if session.turn_count() > spec.get("turn_limit", 2):
            return _outcome(session, ev, work, initial, meta, self_player,
                            {"kind": "terminal", "termination": "turn_limit",
                             "followthrough": follow})
        if p.get("player") == self_player:
            legal, m = p0_legal_choices(p, work_spec)
            if m.get("blocked"):
                return _outcome(session, ev, work, initial, meta, self_player,
                                {"kind": "blocked", "reason": m["blocked"],
                                 "followthrough": follow})
            if not legal:
                return _outcome(session, ev, work, initial, meta, self_player,
                                {"kind": "dead", "reason": "no_legal_choice",
                                 "followthrough": follow})
            if len(legal) == 1:
                ch = legal[0]
                work.append(make_entry(ch, p))
                session.respond(ch)
                ev = session.advance()
                continue
            return _outcome(session, ev, work, initial, meta, self_player,
                            {"kind": "our_decision",
                             "choices": [c["label"] for c in legal],
                             "followthrough": follow})
        raw, err = prompt_choices(p)
        if err:
            return _outcome(session, ev, work, initial, meta, self_player,
                            {"kind": "blocked", "reason": err,
                             "followthrough": follow})
        name = p.get("name")
        if name in ("SELECT_CHAIN", "SELECT_EFFECTYN", "SELECT_YESNO"):
            decline = next((c for c in raw if _is_pass(c["label"])), None)
            ch = decline or raw[0]
            if decline is None and name == "SELECT_CHAIN":
                follow.append("forced:" + ch["label"])
            elif decline is not None:
                follow.append("suppress:" + ch["label"])
            work.append(make_entry(ch, p))
            session.respond(ch)
            ev = session.advance()
            continue
        if len(raw) == 1:
            ch = raw[0]
            follow.append(ch["label"])
            work.append(make_entry(ch, p))
            session.respond(ch)
            ev = session.advance()
            continue
        if branch_index < len(path):
            label = path[branch_index]
            ch = next((c for c in raw if c["label"] == label), None)
            if ch is None:
                return _outcome(session, ev, work, initial, meta, self_player,
                                {"kind": "invalid_followup", "followthrough": follow})
            branch_index += 1
            follow.append(ch["label"])
            work.append(make_entry(ch, p))
            session.respond(ch)
            ev = session.advance()
            continue
        return {"branch": True, "prompt": p, "choices": raw,
                "followthrough": follow, "work": list(work),
                "session": session, "ev": ev, "initial": initial}


def apply_window(spec, prefix, window, choice_label, cfg, root, corpus=None,
                 max_outcomes=8, max_branch_depth=2):
    """Apply one opponent interference choice and enumerate post-resolution outcomes."""
    meta = CardMeta(str(Path(root) / "cards.cdb"))
    self_player = int(spec.get("self_player", 0))
    initial = None
    outcomes, dropped_branch = [], False
    try:
        paths = [[]]
        while paths and len(outcomes) < max_outcomes:
            path = paths.pop(0)
            session, ev, initial, work_spec = _replay_to(spec, prefix, window, cfg,
                                                         root, corpus)
            try:
                p = ev["prompt"]
                raw, err = prompt_choices(p)
                if err:
                    outcomes.append({"ok": False, "reason": "unsupported_window",
                                     "error": err})
                    continue
                ch = next((c for c in raw if c["label"] == choice_label), None)
                if ch is None:
                    outcomes.append({"ok": False, "reason": "choice_not_legal",
                                     "choices": [c["label"] for c in raw]})
                    continue
                work = [dict(e) for e in prefix[:window["step"]]]
                work.append(make_entry(ch, p))
                session.respond(ch)
                ev = session.advance()
                result = _settle_branch(work_spec, spec, session, ev, work,
                                        initial, meta, self_player, path)
                if result.get("branch"):
                    result["session"].close()
                    if len(path) < max_branch_depth:
                        for c in result["choices"][:max_outcomes]:
                            paths.append(path + [c["label"]])
                    else:
                        dropped_branch = True
                else:
                    result["ok"] = True
                    result["interference_choice"] = choice_label
                    result["followthrough"] = result.get("followthrough", [])
                    outcomes.append(result)
            except Exception as exc:
                outcomes.append({"ok": False, "reason": f"{type(exc).__name__}: {exc}"})
            finally:
                try:
                    session.close()
                except Exception:
                    pass
        truncated = len(outcomes) >= max_outcomes or dropped_branch
        return {"ok": bool(outcomes), "outcomes": outcomes,
                "initial_snapshot": strip_snap(initial), "truncated": truncated}
    finally:
        meta.close()
