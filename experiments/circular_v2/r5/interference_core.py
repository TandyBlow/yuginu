"""Generic one-interference evaluation: apply, fixed route, replan, D policies."""
from .criteria import criteria_of, visible_counts
from .interference_public import run_public
from .replan import replan_after, fixed_route_continue, root_initial
from .window_apply import apply_window
from .windows import enumerate_windows

NORM_KEYS = (
    "activation_count", "field_monsters", "szone_count", "hand_count",
    "field_codes", "szone_codes", "grave_codes", "removed_codes", "overlay_codes",
    "hand_codes", "extra_codes", "search_count", "extra_summon_count",
    "revive_count", "draw_count", "normal_summon_available", "distinct_cards_accessed",
    "opponent_activation_count", "lp", "activated", "visible", "hand_summon_count")


def label_code(label):
    for p in label.split(":")[1:]:
        if p.startswith("c") and p[1:].isdigit():
            return int(p[1:])
    return None

def label_desc(label):
    for p in label.split(":")[1:]:
        if p.startswith("d") and p[1:].isdigit():
            return int(p[1:])
    return None

def option_key(label):
    return (label.split(":", 1)[0], label_code(label), label_desc(label))


def dedupe_options(labels, max_options=2):
    seen, out = set(), []
    for label in labels:
        k = option_key(label)
        if k in seen:
            continue
        seen.add(k)
        out.append(label)
        if max_options and len(out) >= max_options:
            break
    return out


def _feature_norm(features, snap=None, prefix_len=None):
    f = features or {}
    out = {k: f.get(k) for k in NORM_KEYS if k in f}
    out["criteria"] = criteria_of(f)
    out["visible"] = visible_counts(snap) if snap is not None else None
    if prefix_len is not None:
        out["prefix_len"] = prefix_len
    return out


def _summary_norm(summary):
    if not summary:
        return None
    out = {k: summary.get(k) for k in NORM_KEYS if k in summary}
    out["criteria"] = summary.get("criteria") or criteria_of(summary)
    out["visible"] = summary.get("visible")
    out["prefix_len"] = summary.get("prefix_len")
    return out


def result_key(norm):
    """Lower is worse for us (better for the opponent)."""
    if not norm:
        return (-1, -1, -1, -1, -1, -1)
    c = norm.get("criteria") or {}
    vis = norm.get("visible") or {}
    return (int(bool(c.get("extension"))), int(bool(c.get("board"))),
            norm.get("field_monsters") or 0, norm.get("activation_count") or 0,
            norm.get("distinct_cards_accessed") or 0,
            vis.get("value") if vis.get("value") is not None else 0)


def _evaluate_outcome(spec, outcome, suffix, cfg, root, corpus, initial_snap,
                      replan_nodes, replan_time):
    immediate = _feature_norm(outcome.get("features"), outcome.get("snapshot"))
    row = {"ok": outcome.get("ok"), "reason": outcome.get("reason"),
           "kind": outcome.get("kind"), "termination": outcome.get("termination"),
           "prompt": outcome.get("prompt"), "player": outcome.get("player"),
           "followthrough": outcome.get("followthrough"),
           "immediate": immediate}
    if not outcome.get("ok"):
        return row
    if outcome.get("kind") == "our_decision":
        fx = fixed_route_continue(spec, outcome, suffix, cfg, root, corpus)
        if fx.get("ok") and "features" in fx:
            fn = _feature_norm(fx["features"], fx.get("snapshot"))
            fn["fixed_status"] = fx.get("status") or "fixed_after"
            fn["matched"] = fx.get("matched")
            fn["skipped"] = fx.get("skipped")
        else:
            fn = {"fixed_status": fx.get("status") or "failed",
                  "reason": fx.get("reason"), "matched": fx.get("matched")}
        rp = replan_after(outcome, spec, cfg, node_budget=replan_nodes,
                          time_budget=replan_time, root=root, corpus=corpus,
                          initial_snap=initial_snap)
        rn = _summary_norm(rp.get("best")) if rp.get("ran") else None
        row["fixed"] = fn
        row["replan"] = {
            "ran": rp.get("ran"), "status": rp.get("status"),
            "nodes": rp.get("nodes"), "decisions": rp.get("decisions"),
            "elapsed_sec": rp.get("elapsed_sec"),
            "terminals": rp.get("terminals"),
            "criteria_counts": rp.get("criteria_counts"),
            "norm": rn,
        }
        row["c_differs_from_b"] = not _same_play(fn, rn)
    else:
        row["fixed"] = immediate
    return row


def _same_play(a, b):
    if not a or not b:
        return False
    keys = ("activation_count", "field_monsters", "szone_count", "hand_count",
            "distinct_cards_accessed")
    return all(a.get(k) == b.get(k) for k in keys)


def select_worst(rows):
    """Full-information adversarial choice over all evaluated rows."""
    cands = []
    for i, r in enumerate(rows):
        if not r.get("ok"):
            continue
        rp = r.get("replan")
        norm = (rp or {}).get("norm") if rp and rp.get("ran") else r.get("fixed")
        if norm is None:
            norm = r.get("fixed") or r.get("immediate")
        if norm is None:
            continue
        cands.append((result_key(norm), r.get("window_step", 10**9),
                      str(r.get("choice")), i, r))
    if not cands:
        return None
    cands.sort(key=lambda x: (x[0], x[1], x[2], x[3]))
    key, step, choice, i, r = cands[0]
    rp = r.get("replan") or {}
    return {"policy": "full_info_theoretical", "row_index": i,
            "window_step": r.get("window_step"), "choice": r.get("choice"),
            "outcome_index": r.get("outcome_index"), "result_key": list(key),
            "result": (rp.get("norm") if rp.get("ran") else r.get("fixed")),
            "replan_status": rp.get("status"), "row": r}


def evaluate_interference_route(spec, prefix, cfg, root, corpus=None,
                                max_windows=6, max_options=2, max_outcomes=4,
                                replan_nodes=8, replan_time=8.0,
                                include_public=True):
    win_info = enumerate_windows(spec, prefix, cfg, root, corpus=corpus,
                                 include_snap=False)
    meta = {k: win_info.get(k) for k in
            ("ok", "reason", "forced_windows", "opponent_prompts", "prefix_len",
             "blocked_at", "final")}
    windows = win_info.get("windows", [])
    if len(windows) > max_windows:
        picks = sorted({round(i * (len(windows) - 1) / (max_windows - 1))
                        for i in range(max_windows)})
        selected = [windows[i] for i in picks]
        meta["sampled_window_steps"] = [w["step"] for w in selected]
    else:
        selected = windows
    meta["windows_total"] = len(windows)
    meta["windows_sampled"] = len(selected)
    meta["options_total"] = sum(len(w["active_choices"]) for w in windows)
    initial = root_initial(spec, cfg, root, corpus)
    rows, cache = [], {}
    opts_evaluated = 0
    for w in selected:
        labels = dedupe_options(w["active_choices"], max_options)
        opts_evaluated += len(labels)
        for label in labels:
            ap = apply_window(spec, prefix, w, label, cfg, root, corpus=corpus,
                              max_outcomes=max_outcomes)
            cache[(w["step"], label)] = ap
            suffix = prefix[w["step"] + 1:]
            for oi, out in enumerate(ap.get("outcomes", ())):
                res = _evaluate_outcome(spec, out, suffix, cfg, root, corpus,
                                        initial, replan_nodes, replan_time)
                res.update({"window_step": w["step"], "window_prompt": w["prompt"],
                            "window_chain": w["chain"],
                            "turn_player": w.get("turn_player"),
                            "choice": label, "choice_code": label_code(label),
                            "choice_desc": label_desc(label), "outcome_index": oi,
                            "apply_truncated": ap.get("truncated")})
                rows.append(res)
    meta["options_sampled"] = opts_evaluated
    meta["rows"] = len(rows)
    out = {"meta": meta, "windows": [
        {k: v for k, v in w.items() if k != "snapshot_before"} for w in windows],
        "rows": rows, "full_info": select_worst(rows)}
    if include_public:
        out["public"] = run_public(
            spec, windows, prefix, cache, cfg, root, corpus, max_outcomes,
            initial, replan_nodes, replan_time, _evaluate_outcome)
    return out
