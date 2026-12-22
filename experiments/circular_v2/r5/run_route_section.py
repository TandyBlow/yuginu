"""Render Chinese-readable representative routes with Lua replay validation."""
from ..r4.search import run_search
from . import defaults, exp_interference, specs
from .criteria import best_terminal
from .io_utils import load_json, save_json
from .replan import replan_after, root_initial
from .route_text import trace_route, render_lines
from .run_core_sections import deck_key
from .window_apply import apply_window


def _trace_record(spec, prefix, root, corpus, names, kind, label):
    tr = trace_route(spec, prefix, root, corpus=corpus, names=names)
    return {"kind": kind, "label": label, "prefix_len": len(prefix),
            "replay_ok": True, "steps_count": len(tr["steps"]),
            "final_features": tr["final_features"],
            "final_prompt": tr["final_prompt"],
            "final_choices": tr["final_choices"][:12],
            "lines": render_lines(tr)}


def _pick_interference(data):
    for oi, rec in enumerate(data["openings"]):
        for route in rec["routes"]:
            for row in route["interference"]["rows"]:
                if not row.get("ok") or row.get("kind") != "our_decision":
                    continue
                rp = row.get("replan") or {}
                if not rp.get("ran"):
                    continue
                crit = (rp.get("norm") or {}).get("criteria") or {}
                if not crit.get("extension"):
                    continue
                fx = (row.get("fixed") or {}).get("criteria") or {}
                if row.get("c_differs_from_b") and not fx.get("extension"):
                    return oi, rec, route, row
    return None


def section_routes(root, corpus, names, results_dir):
    out = {"single": {}, "interference": {}}
    scfg = defaults.make_cfg(node_budget=40, time_budget=7.0)
    decks = specs.load_all(root)
    for deck_name, code in (("原神.ydk", 36521307), ("耀圣.ydk", 13597785)):
        spec = specs.single_card_spec(decks[deck_name], code, seed=7)
        res = run_search(spec, scfg, root=root, corpus=corpus)["result"]
        best = best_terminal(res["terminals"])
        if best:
            out["single"][deck_name] = _trace_record(
                spec, best["prefix"], root, corpus, names, "single_start",
                f"{names.get(code, code)} single-card route")
    icfg = defaults.make_cfg(node_budget=60, time_budget=15.0)
    for deck_name in ("原神.ydk", "耀圣.ydk"):
        data = load_json(results_dir / f"interference_{deck_key(deck_name)}.json")
        pick = _pick_interference(data)
        if not pick:
            continue
        oi, rec, route, row = pick
        deck, opp = decks[deck_name], decks["耀圣.ydk"]
        spec = specs.hand_spec(deck, rec["hand"], seed=rec["seed"],
                               opp_deck=opp, opp_hand=rec["opp_hand"],
                               opp_seed=rec["seed"] + 7919)
        base = run_search(spec, icfg, root=root, corpus=corpus)["result"]
        selected = exp_interference.select_routes(base["terminals"], 2)
        prefix = selected[route["route_index"]]["prefix"]
        w = next(x for x in route["interference"]["windows"]
                 if x["step"] == row["window_step"] and
                 x["prompt"] == row.get("window_prompt"))
        ap = apply_window(spec, prefix, w, row["choice"], icfg, root,
                          corpus=corpus, max_outcomes=4)
        outcome = ap["outcomes"][row["outcome_index"]]
        initial = root_initial(spec, icfg, root, corpus)
        rp = replan_after(outcome, spec, icfg, node_budget=8, time_budget=8.0,
                          root=root, corpus=corpus, initial_snap=initial,
                          keep_terminals=True)
        best_after = best_terminal(rp.get("terminals_raw") or [])
        rec_out = {
            "opening_index": oi, "hand": rec["hand"], "seed": rec["seed"],
            "route_index": route["route_index"],
            "window_step": row["window_step"], "window_prompt": row["prompt"],
            "interference_choice": row["choice"],
            "choice_code": row["choice_code"],
            "baseline_route": _trace_record(spec, prefix, root, corpus, names,
                                            "baseline", "baseline route"),
            "interference_trace": _trace_record(
                spec, outcome["prefix"], root, corpus, names,
                "after_interference", "after interference"),
            "replan_status": rp.get("status"),
            "replan_best_criteria": (rp.get("best") or {}).get("criteria"),
            "replan_route_differs": bool(
                best_after and best_after.get("prefix_sha256") !=
                route.get("prefix_sha256")),
        }
        if best_after:
            rec_out["replanned_route"] = _trace_record(
                spec, best_after["prefix"], root, corpus, names,
                "replanned", "replanned route after interference")
        out["interference"][deck_name] = rec_out
    save_json(results_dir / "routes.json", out)
    return out
