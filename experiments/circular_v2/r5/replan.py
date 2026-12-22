"""Post-interference replanning and fixed-route continuation."""
from pathlib import Path

from ..choice_filter import prompt_choices, p0_legal_choices
from ..goaless_options import resolve_spec
from ..goaless_search import explore_goaless
from ..native_duel import DuelSession
from ..replay import make_entry, entry_to_choice, prompt_hash
from ..resource_model import CardMeta, realized_features, compact_features
from ..r4.reuse import semantic_signature
from .criteria import criteria_of, classify_search, summarize_search, terminal_summary
from .windows import strip_snap, PASS_PREFIXES


def root_initial(spec, cfg, root, corpus=None):
    ws = resolve_spec(spec, cfg.pruning_mode, cfg.symmetry_prune())
    session = DuelSession(ws, mode=cfg.pruning_mode, corpus=corpus, root=root,
                          extended=True, script_source=cfg.script_source,
                          strict_scripts=cfg.strict_scripts,
                          allow_missing_scripts=cfg.allow_missing_scripts)
    try:
        session.advance()
        return strip_snap(session.snapshot2())
    finally:
        session.close()


def replan_after(outcome, spec, cfg, node_budget=12, time_budget=10.0, root=None,
                 corpus=None, initial_snap=None, criterion="extension",
                 keep_terminals=False):
    if not outcome.get("ok") or outcome.get("kind") != "our_decision":
        feats = outcome.get("features") or {}
        return {"ran": False, "kind": outcome.get("kind"),
                "criteria": criteria_of(feats),
                "features": feats,
                "termination": outcome.get("termination")}
    res = explore_goaless(
        spec, mode=cfg.pruning_mode, max_nodes=node_budget,
        timeout=time_budget, max_depth=cfg.max_depth, root=root, corpus=corpus,
        collect_snapshots=True, measure_memory=False,
        dedup_states=cfg.effective_dedup(), symmetry_prune=cfg.symmetry_prune(),
        start_prefix=outcome["prefix"], initial_snap=initial_snap,
        script_source=cfg.script_source, strict_scripts=cfg.strict_scripts,
        allow_missing_scripts=cfg.allow_missing_scripts,
        collect_features=True)
    summary = summarize_search(res, criterion)
    return {"ran": True, "status": summary["status"],
            "nodes": summary["nodes"], "decisions": summary["decisions"],
            "elapsed_sec": summary["elapsed_sec"],
            "terminals": summary["terminals"],
            "criteria_counts": summary["criteria_counts"],
            "best": summary["best"],
            "terminals_raw": res["terminals"] if keep_terminals else None}


def _settle_after_suffix(spec, work_spec, session, ev, work,
                         self_player, steps, ptr):
    matched, skipped = 0, 0
    while True:
        if ev["kind"] == "end":
            return {"status": "terminal", "termination": "duel_end",
                    "matched": matched, "skipped": skipped}
        p = ev["prompt"]
        if session.turn_count() > spec.get("turn_limit", 2):
            return {"status": "terminal", "termination": "turn_limit",
                    "matched": matched, "skipped": skipped}
        if p.get("player") == self_player:
            legal, m = p0_legal_choices(p, work_spec)
            if m.get("blocked"):
                return {"status": "blocked", "reason": m["blocked"],
                        "matched": matched, "skipped": skipped}
            if not legal:
                return {"status": "dead", "reason": "no_legal_choice",
                        "matched": matched, "skipped": skipped}
            if len(legal) == 1:
                ch = legal[0]
                if ch["label"] in PASS_PREFIXES and not session.chain_active:
                    return {"status": "terminal", "termination": "voluntary_stop",
                            "matched": matched, "skipped": skipped}
                work.append(make_entry(ch, p))
                session.respond(ch)
                ev = session.advance()
                continue
            found = None
            for j in range(ptr, len(steps)):
                step = steps[j]
                if step["pt"] != p["name"]:
                    continue
                for c in legal:
                    if semantic_signature(c["label"]) == step["sig"]:
                        found = (j, c)
                        break
                if found:
                    break
            if found is None:
                return {"status": "fixed_route_failed",
                        "reason": "no_matching_planned_action",
                        "prompt": p["name"],
                        "available": [c["label"] for c in legal][:12],
                        "remaining_planned": [s["label"] for s in steps[ptr:ptr + 4]],
                        "matched": matched, "skipped": skipped}
            j, ch = found
            skipped += j - ptr
            ptr = j + 1
            matched += 1
            work.append(make_entry(ch, p))
            session.respond(ch)
            ev = session.advance()
        else:
            raw, err = prompt_choices(p)
            if err:
                return {"status": "blocked", "reason": err,
                        "matched": matched, "skipped": skipped}
            ch = next((c for c in raw if c["label"].startswith("no_chain")),
                      next((c for c in raw if c["label"].startswith(("no:", "cancel"))),
                           raw[0]))
            work.append(make_entry(ch, p))
            session.respond(ch)
            ev = session.advance()


def fixed_route_continue(spec, outcome, suffix_entries, cfg, root, corpus=None,
                         criterion="extension"):
    """Mode B: keep executing the original planned route after interference."""
    if not outcome.get("ok"):
        return {"ok": False, "reason": outcome.get("reason")}
    if outcome.get("kind") != "our_decision":
        return {"ok": True, "status": "terminal_after_interference",
                "termination": outcome.get("termination"),
                "criteria": criteria_of(outcome.get("features")),
                "features": outcome.get("features")}
    steps = [{"pt": e.get("pt"), "label": e.get("label"),
              "sig": semantic_signature(e.get("label", ""))}
             for e in suffix_entries]
    work_spec = resolve_spec(spec, cfg.pruning_mode, cfg.symmetry_prune())
    meta = CardMeta(str(Path(root) / "cards.cdb"))
    session = DuelSession(work_spec, mode=cfg.pruning_mode, corpus=corpus,
                          root=root, extended=True, script_source=cfg.script_source,
                          strict_scripts=cfg.strict_scripts,
                          allow_missing_scripts=cfg.allow_missing_scripts)
    try:
        ev = session.advance()
        initial = session.snapshot2()
        work = [dict(e) for e in outcome["prefix"]]
        for idx, ent in enumerate(work):
            p = ev["prompt"]
            if ent.get("pt") != p["name"] or ent.get("ph") != prompt_hash(p):
                return {"ok": False, "reason": f"post_prefix_mismatch:{idx}"}
            session.respond(entry_to_choice(ent))
            ev = session.advance()
        res = _settle_after_suffix(spec, work_spec, session, ev, work,
                                   int(spec.get("self_player", 0)), steps, 0)
        snap = session.snapshot2()
        feats = compact_features(realized_features(
            initial, snap, list(session.events), meta,
            self_player=int(spec.get("self_player", 0))))
        res.update({"ok": True, "prefix": work, "snapshot": strip_snap(snap),
                    "features": feats, "criteria": criteria_of(feats)})
        return res
    finally:
        meta.close()
        session.close()
