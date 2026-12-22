"""Opponent expansion impact of R6 endboards (real engine + replan)."""
from .continuation import _pref_choice
from .core import (MATH_CAND, ensure_results, root_path, write_json)
from .fulfillment_common import state_summary
from .opponent_walls import (WALLS, _compare, _replan, _scan_to_wall_window,
                             _with_wall, load_opp_baseline, pair_replay)


def run_wall(baseline, wall_name, root, corpus, replan_nodes=80):
    wall = WALLS[wall_name]
    sp = _with_wall(baseline["spec"], wall)
    pair = pair_replay(baseline, wall_name, root, corpus)
    rec = {"wall": wall_name, "wall_description": wall,
           "pair_replay": {k: pair[k] for k in
                           ("replay", "pair_replay_equal")},
           "wall_choice_code": wall.get("code")}
    if not wall.get("code"):
        rec["interference"] = None
        rec["replan"] = {"skipped": "no wall interruption"}
        rec["classification"] = "control_no_interference"
        return rec
    if not pair.get("pair_replay_equal"):
        rep = _replan(sp, None, root, corpus, replan_nodes)
        rec["interference"] = None
        rec["replan"] = rep
        rec["comparison"] = _compare(baseline, rep)
        reason = pair["replay"].get("reason")
        step = pair["replay"].get("step")
        rec["pair_failure"] = {"reason": reason, "step": step}
        rec["classification"] = (
            "pair_route_blocked_by_wall_presence_replanned_within_budget"
            if rep.get("best_state") is not None
            else "pair_route_blocked_by_wall_presence_no_replan_terminal")
        return rec
    drv, info = _scan_to_wall_window(baseline["prefix"], sp, wall, root, corpus)
    rec["window_scan"] = info
    try:
        if not info.get("ok"):
            rep = _replan(sp, None, root, corpus, replan_nodes)
            rec["replan"] = rep
            rec["classification"] = "wall_not_offered_on_route"
            return rec
        raw, _ = drv.raw()
        pre = state_summary(drv.session.snapshot2())
        wall_choice = next(c for c in raw
                           if f"c{wall['code']}" in c["label"])
        ev0 = len(drv.session.events)
        drv.respond(wall_choice, "wall_interfere")
        for _ in range(80):
            if drv.ev["kind"] != "prompt":
                break
            p = drv.ev["prompt"]
            raw2, err = drv.raw()
            if err:
                rec["error"] = err
                break
            if p.get("player") == drv.self_player and p["name"] == "SELECT_IDLECMD":
                if not drv.session.chain_active:
                    break
            if p.get("player") == drv.self_player and p["name"] == "SELECT_CHAIN":
                drv.respond(_pref_choice(raw2) or raw2[0], "decline")
                continue
            drv.respond(_pref_choice(raw2) or raw2[0], "settle")
        post = state_summary(drv.session.snapshot2())
        evs = drv.session.events[ev0:]
        rec["interference"] = {
            "wall_choice": wall_choice["label"],
            "activations": [{"code": e["code"], "controller": e["controller"]}
                            for e in evs if e["kind"] == "chain_activate"],
            "chain_negated": sum(1 for e in evs if e["kind"] == "chain_negated"),
            "chain_disabled": sum(1 for e in evs if e["kind"] == "chain_disabled"),
            "pre_state": pre, "post_state": post,
            "core_errors": list(drv.session.core.errors),
        }
        entries = list(drv.entries)
        rec["entries_len"] = len(entries)
        drv.close()
        rep = _replan(sp, entries, root, corpus, replan_nodes)
        rec["replan"] = rep
        rec["comparison"] = _compare(baseline, rep, post)
        rec["classification"] = (
            "still_achievable_with_one_interrupt"
            if not rec["comparison"]["baseline_field_missing_in_replan"]
            and not rec["comparison"]["baseline_szone_missing_in_replan"]
            else "baseline_pieces_missing_within_replan_budget_not_proven_prevented")
        return rec
    finally:
        try:
            drv.close()
        except Exception:
            pass


def run_opponent_impact(root=None, corpus=None, replan_nodes=80,
                        walls=tuple(WALLS.keys())):
    from .card_overlay import make_overlay_corpus
    own = corpus is None
    root = root or root_path()
    if corpus is None:
        corpus = make_overlay_corpus(root=root)
    try:
        baseline = load_opp_baseline(root)
        rows = [run_wall(baseline, w, root, corpus, replan_nodes=replan_nodes)
                for w in walls]
        out = {
            "schema": "r6_opponent_impact_v1",
            "opponent_deck": MATH_CAND,
            "opponent_hand": baseline["hand"],
            "opponent_seed": baseline["seed"],
            "baseline_route": {
                "source": baseline["source_run"],
                "prefix_len": len(baseline["prefix"]),
                "prefix_sha256": baseline["terminal"]["prefix_sha256"],
                "terminal_state": baseline["terminal"].get("state"),
            },
            "rows": rows,
            "notes": ("one fixed opponent opening/order; pair replay verifies the "
                      "baseline route with the wall present but passive; then one "
                      "wall interruption, then opponent replan search; budget "
                      "limits are reported, not treated as prevention"),
        }
        out["written"] = write_json(ensure_results() / "opponent_impact.json", out)
        return out
    finally:
        if own:
            corpus.close()


if __name__ == "__main__":
    import json
    r = run_opponent_impact()
    print(json.dumps({"rows": [{"wall": x["wall"],
                                "pair_equal": x["pair_replay"]["pair_replay_equal"],
                                "class": x.get("classification"),
                                "window": (x.get("window_scan") or {}).get("reason")}
                               for x in r["rows"]],
                      "written": r["written"]}, ensure_ascii=False, indent=1))
