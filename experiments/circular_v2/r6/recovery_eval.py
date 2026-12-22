"""Per-row recovery evaluation with snapshots before/after interference."""
from pathlib import Path

from ..goaless_options import resolve_spec
from ..native_duel import DuelSession
from ..replay import entry_to_choice, prompt_hash
from ..resource_model import CardMeta, compact_features, realized_features
from ..r5 import replan, window_apply
from ..r5.criteria import best_terminal, criteria_of
from ..r5.interference_core import dedupe_options, label_code
from ..r5.windows import enumerate_windows
from .core import sha256_obj
from .incremental import incremental_summary, snapshot_state


def replay_window_states(spec, prefix, windows, cfg, root, corpus):
    work_spec = resolve_spec(spec, cfg.pruning_mode, cfg.symmetry_prune())
    meta = CardMeta(str(Path(root) / "cards.cdb"))
    session = DuelSession(work_spec, mode=cfg.pruning_mode, corpus=corpus,
                          root=root, extended=True,
                          script_source=cfg.script_source,
                          strict_scripts=cfg.strict_scripts,
                          allow_missing_scripts=cfg.allow_missing_scripts)
    want = {w["step"]: w for w in windows}
    out = {}
    try:
        ev = session.advance()
        root_snap = session.snapshot2()
        for idx in range(len(prefix) + 1):
            if ev["kind"] != "prompt":
                break
            p = ev["prompt"]
            if idx in want:
                snap = session.snapshot2()
                feats = compact_features(realized_features(
                    root_snap, snap, list(session.events), meta))
                out[idx] = {"snapshot": snap, "features": feats,
                            "criteria": criteria_of(feats),
                            "state": snapshot_state(snap)}
            if idx == len(prefix):
                break
            ent = prefix[idx]
            if ent.get("pt") != p["name"] or ent.get("ph") != prompt_hash(p):
                break
            session.respond(entry_to_choice(ent))
            ev = session.advance()
        return out
    finally:
        meta.close()
        session.close()


def _inc(pre_snap, post_snap, pre_feats, post_feats):
    if pre_snap is None or post_snap is None:
        return None
    inc = incremental_summary(
        pre_snap, post_snap, (pre_feats or {}).get("activated") or (),
        (post_feats or {}).get("activated") or ())
    inc["new_activated_codes"] = [x[0] if x else None for x in inc["new_actions"]]
    return inc


def _best_terminal(rp):
    raw = rp.get("terminals_raw") or ()
    return best_terminal(raw, criterion="extension") if raw else None


def _best_incremental(rp, post_snap, post_feats):
    """Pick the replan terminal with the most post-interference activity."""
    raw = rp.get("terminals_raw") or ()
    best, best_key, best_inc = None, None, None
    for t in raw:
        snap = t.get("snapshot")
        if snap is None:
            continue
        inc = _inc(post_snap, snap, post_feats, t.get("features") or {})
        key = (inc.get("new_action_count", 0) + inc.get("new_resource_gain", 0),
               inc.get("new_action_count", 0), inc.get("new_resource_gain", 0),
               -(t.get("prefix_len") or 10**9))
        if best_key is None or key > best_key:
            best, best_key, best_inc = t, key, inc
    return best, best_inc


def evaluate_route(spec, prefix, cfg, root, corpus=None, max_windows=6,
                   max_options=2, max_outcomes=4, replan_nodes=8,
                   replan_time=8.0):
    win_info = enumerate_windows(spec, prefix, cfg, root, corpus=corpus,
                                 include_snap=False)
    windows = win_info.get("windows", [])
    picks = windows
    if len(windows) > max_windows:
        idxs = sorted({round(i * (len(windows) - 1) / (max_windows - 1))
                       for i in range(max_windows)})
        picks = [windows[i] for i in idxs]
    pre_map = replay_window_states(spec, prefix, picks, cfg, root, corpus)
    initial = replan.root_initial(spec, cfg, root, corpus)
    rows = []
    for w in picks:
        pre = pre_map.get(w["step"]) or {}
        pre_snap, pre_feats = pre.get("snapshot"), pre.get("features")
        labels = dedupe_options(w["active_choices"], max_options)
        for label in labels:
            ap = window_apply.apply_window(
                spec, prefix, w, label, cfg, root, corpus=corpus,
                max_outcomes=max_outcomes)
            suffix = prefix[w["step"] + 1:]
            for oi, out in enumerate(ap.get("outcomes", ())):
                post_snap = out.get("snapshot")
                post_feats = out.get("features") or {}
                row = {
                    "window_step": w["step"], "window_prompt": w["prompt"],
                    "window_chain": w["chain"], "turn_player": w.get("turn_player"),
                    "choice": label, "choice_code": label_code(label),
                    "outcome_index": oi, "ok": out.get("ok"),
                    "reason": out.get("reason"), "kind": out.get("kind"),
                    "termination": out.get("termination"),
                    "prefix_len": len(out.get("prefix", ())),
                    "apply_truncated": ap.get("truncated"),
                    "pre_state": pre.get("state"),
                    "pre_criteria": pre.get("criteria"),
                    "pre_state_sha": sha256_obj(pre_snap) if pre_snap else None,
                    "post_state": snapshot_state(post_snap),
                    "post_state_sha": sha256_obj(post_snap) if post_snap else None,
                    "resolution_delta": _inc(
                        pre_snap, post_snap, pre_feats, post_feats),
                    "immediate_criteria_cumulative": criteria_of(post_feats),
                    "post_available_actions": out.get("choices"),
                    "fixed": None, "replan": None,
                }
                if out.get("ok") and out.get("kind") == "our_decision":
                    fx = replan.fixed_route_continue(
                        spec, out, suffix, cfg, root, corpus)
                    fx_feats = fx.get("features") or {}
                    fx_snap = fx.get("snapshot")
                    row["fixed"] = {
                        "ok": fx.get("ok"), "status": fx.get("status"),
                        "reason": fx.get("reason"),
                        "termination": fx.get("termination"),
                        "matched": fx.get("matched"), "skipped": fx.get("skipped"),
                        "criteria_cumulative": fx.get("criteria") or
                        criteria_of(fx_feats),
                        "incremental": _inc(post_snap, fx_snap, post_feats,
                                            fx_feats) if fx_snap else None,
                        "state": snapshot_state(fx_snap),
                    }
                    rp = replan.replan_after(
                        out, spec, cfg, node_budget=replan_nodes,
                        time_budget=replan_time, root=root, corpus=corpus,
                        initial_snap=initial, keep_terminals=True)
                    best, best_inc = (_best_incremental(rp, post_snap, post_feats)
                                      if rp.get("ran") else (None, None))
                    rp_snap = (best or {}).get("snapshot")
                    rp_feats = (best or {}).get("features") or {}
                    row["replan"] = {
                        "ran": rp.get("ran"), "status": rp.get("status"),
                        "nodes": rp.get("nodes"), "decisions": rp.get("decisions"),
                        "elapsed_sec": rp.get("elapsed_sec"),
                        "terminals": rp.get("terminals"),
                        "criteria_cumulative": (rp.get("best") or {}).get("criteria"),
                        "criteria_counts": rp.get("criteria_counts"),
                        "best_prefix_len": (best or {}).get("prefix_len"),
                        "incremental": best_inc,
                        "state": snapshot_state(rp_snap),
                    }
                row["old_r5_class"] = old_r5_class(row)
                row["r6_class"] = r6_class(row)
                rows.append(row)
    meta = {k: win_info.get(k) for k in
            ("ok", "reason", "forced_windows", "opponent_prompts",
             "prefix_len", "blocked_at", "final")}
    meta.update({"windows_total": len(windows), "windows_sampled": len(picks),
                 "options_total": sum(len(w["active_choices"]) for w in windows),
                 "rows": len(rows)})
    return {"meta": meta, "rows": rows}


def old_r5_class(row):
    if (row.get("immediate_criteria_cumulative") or {}).get("extension"):
        return "immediate_old"
    fx = row.get("fixed") or {}
    if (fx.get("criteria_cumulative") or {}).get("extension"):
        return "fixed_old"
    rp = row.get("replan") or {}
    if (rp.get("criteria_cumulative") or {}).get("extension"):
        return "replan_old"
    st = rp.get("status")
    st = st.get("primary") if isinstance(st, dict) else st
    if st == "budget_exhausted":
        return "budget_old"
    return "other_old_" + str(st or row.get("kind") or "terminal")


def r6_class(row):
    fx = (row.get("fixed") or {}).get("incremental") or {}
    if fx.get("new_action_count", 0) > 0 or fx.get("new_resource_gain", 0) > 0:
        return "fixed_route_new"
    rp = (row.get("replan") or {}).get("incremental") or {}
    if rp.get("new_action_count", 0) > 0 or rp.get("new_resource_gain", 0) > 0:
        return "replan_new"
    return "no_new_after_interference"
