"""Post-hoc acceptance checks and representative route analysis."""
import hashlib
import json

from .card_data import NINE
from .scenarios import make_scenario
from .experiment_cases import ROUTE_CASES, diff_summary
from .solver import solve
from .goaless_search import explore_goaless
from .goaless_analysis import (board_groups, pareto, select_representatives,
                               board_sig_from_snap)
from .goaless_trace import resource_trace, replay_to_snapshot2
from .potential import potential_continuations
from .diff_test import differential
from .events import chain_activations


def _goal_activation_tuples(events):
    out = set()
    for e in chain_activations(events):
        if e["controller"] == 0:
            out.add((e["code"], e["desc_code"], e["desc_index"]))
    return out


def _match_goal(goal_prefix, goal_events, spec, res, root, corpus):
    replay = replay_to_snapshot2(spec, goal_prefix, root=root, corpus=corpus)
    target_sig = board_sig_from_snap(replay["snapshot"])
    goal_act = _goal_activation_tuples(goal_events)
    hit = None
    for t in res["terminals"]:
        if not t.get("snapshot") or board_sig_from_snap(t["snapshot"]) != target_sig:
            continue
        acts = {tuple(x) for x in (t["features"] or {}).get("activated", [])}
        if goal_act <= acts:
            hit = t
            break
    return {
        "goal_board_sig_sha1": hashlib.sha1(target_sig.encode()).hexdigest()[:16],
        "goal_required_activations": sorted([list(x) for x in goal_act]),
        "found_in_goal_less": hit is not None,
        "matched_terminal": None if hit is None else {
            "state_hash": hit["state_hash"], "depth": hit["depth"],
            "prefix_len": hit["prefix_len"], "termination": hit["termination"],
            "prefix_sha256": hit["prefix_sha256"],
        },
    }


def run_goal_acceptance(root, corpus, main_res, main_spec, budget=400,
                       timeout=90.0, solve_nodes=800):
    out = {}
    cache = {}
    for name, goal, opp in ROUTE_CASES:
        spec = make_scenario(name=name, opp=opp)
        sol = solve(spec, goal, max_nodes=solve_nodes, max_depth=180,
                    timeout=30.0, root=root)
        rec = {"goal": goal, "opp_policy": opp,
               "round1_status": sol["status"],
               "round1_solution_found": sol["solution"] is not None}
        if sol["solution"] is not None:
            prefix = sol["solution"]["prefix"]
            rec["round1_prefix_len"] = len(prefix)
            rec["round1_prefix_sha256"] = hashlib.sha256(
                json.dumps(prefix, sort_keys=True, ensure_ascii=True).encode()).hexdigest()
            if opp == "passive":
                target_res = main_res
                rec["goal_less_source"] = "main_search"
            else:
                if name not in cache:
                    cache[name] = explore_goaless(
                        spec, mode="optimized", max_nodes=budget, timeout=timeout,
                        root=root, collect_snapshots=True, measure_memory=False)
                target_res = cache[name]
                rec["goal_less_source"] = f"goal_less_search_{budget}"
            rec["goal_less_nodes"] = target_res["stats"]["nodes_explored"]
            rec["goal_less_boards"] = len(board_groups(target_res["terminals"]))
            goal_events = replay_to_snapshot2(spec, prefix, root=root,
                                              corpus=corpus)["events"]
            rec.update(_match_goal(prefix, goal_events, spec, target_res, root, corpus))
        out[name] = rec
    return out


def _compact_features(f):
    return {k: v for k, v in f.items() if not isinstance(v, (list, tuple))} | {
        "activated": f.get("activated"), "hand_codes": f.get("hand_codes"),
        "field_codes": f.get("field_codes"), "szone_codes": f.get("szone_codes"),
        "grave_codes": f.get("grave_codes"), "overlay_codes": f.get("overlay_codes"),
    }


def build_representatives(main_res, spec, root, corpus, limit=5,
                          potential_nodes=100):
    boards = list(board_groups(main_res["terminals"]).values())
    front = pareto(boards)["frontier"]
    reps = select_representatives(front, limit=limit)
    out = []
    for idx, t in enumerate(reps):
        prefix = t["prefix"]
        trace = resource_trace(spec, prefix, root=root, corpus=corpus)
        diff = differential(spec, prefix, root=root)
        pot = potential_continuations(spec, t, main_res["initial"], max_nodes=potential_nodes,
                                      timeout=25.0, root=root)
        out.append({
            "rep_index": idx, "state_hash": t["state_hash"], "depth": t["depth"],
            "prefix_len": t["prefix_len"], "termination": t["termination"],
            "reason": t["reason"], "prompt": t["prompt"],
            "features": _compact_features(t["features"]),
            "prefix": prefix,
            "trace": trace,
            "differential": diff_summary(diff),
            "potential": pot,
        })
    return out
