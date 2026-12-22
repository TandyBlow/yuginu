"""Cross-opening reuse and generic interference-window validation."""
import time

from ..card_data import CIRC, DDCROW, FILLERS
from ..goaless_engine import drive_prefix2
from ..goaless_options import resolve_spec
from ..goaless_search import explore_goaless
from ..native_duel import find_root
from ..scenarios import make_scenario
from .config import SearchConfig
from .coverage import summarize_terminals
from .interference_api import (InterferenceBudget, collect_windows, probe_window,
                               visible_state)
from .reuse import OpeningCache, replay_template, template_from_prefix
from .search import run_search


def _pick_route(terminals):
    cands = [t for t in terminals
             if t.get("prefix") and t.get("features")
             and any(a[0] == CIRC for a in t["features"].get("activated") or ())]
    if not cands:
        return None
    return max(cands, key=lambda t: (t.get("prefix_len", 0), t.get("depth", 0)))


def _continue(spec, prefix, cfg, root, budget=10):
    root0 = drive_prefix2(resolve_spec(spec, cfg.pruning_mode), cfg.pruning_mode,
                          [], root=root, script_source=cfg.script_source,
                          strict_scripts=True)
    initial = root0.get("snapshot")
    t0 = time.perf_counter()
    res = explore_goaless(spec, mode=cfg.pruning_mode, max_nodes=budget,
                          timeout=20.0, root=root, collect_snapshots=True,
                          measure_memory=False, start_prefix=prefix,
                          initial_snap=initial, script_source=cfg.script_source,
                          strict_scripts=True)
    dt = time.perf_counter() - t0
    return {"elapsed_sec": round(dt, 4),
            "nodes": res["stats"]["nodes_explored"],
            "coverage": summarize_terminals(res["terminals"], res["stats"])}


def reuse_section(root, base_spec):
    root = root or find_root()
    cfg = SearchConfig(script_source="lua", search_algorithm="dfs",
                       node_budget=80, time_budget=30.0, resource_eval="light")
    base = run_search(base_spec, cfg, root=root)
    route = _pick_route(base["result"]["terminals"])
    out = {"base_search": {
        "elapsed_sec": base["summary"]["stats"]["elapsed_sec"],
        "nodes": base["summary"]["stats"]["nodes_explored"],
        "coverage": base["summary"]["coverage"]}}
    if route is None:
        out["error"] = "no CIRC route found in base search"
        return out
    tmpl = template_from_prefix(route["prefix"])
    out["template"] = {"length": tmpl["length"], "prefix_sha256": tmpl["prefix_sha256"],
                       "source_prefix_len": route["prefix_len"]}
    new_spec = dict(base_spec)
    new_spec["hand"] = [CIRC, DDCROW] + FILLERS[:3]
    t0 = time.perf_counter()
    migrated = replay_template(new_spec, tmpl, cfg, root=root)
    out["migration_added_card"] = {
        "ok": migrated["ok"], "reason": migrated.get("reason"),
        "step": migrated.get("step"), "steps": migrated.get("steps"),
        "elapsed_sec": round(time.perf_counter() - t0, 4),
        "same_engine_validation": migrated["ok"],
    }
    if migrated["ok"]:
        out["incremental_search"] = _continue(new_spec, migrated["prefix"], cfg,
                                              root, budget=10)
        new_run = run_search(new_spec, cfg, root=root)
        out["fresh_search_new_opening"] = {
            "elapsed_sec": new_run["summary"]["stats"]["elapsed_sec"],
            "nodes": new_run["summary"]["stats"]["nodes_explored"],
            "coverage": new_run["summary"]["coverage"]}
    shift_spec = dict(base_spec)
    shift_spec["hand"] = [DDCROW, CIRC] + FILLERS[:3]
    shift = replay_template(shift_spec, tmpl, cfg, root=root)
    out["migration_shifted_hand_order"] = {
        "ok": shift["ok"], "reason": shift.get("reason"), "step": shift.get("step")}
    removed_spec = dict(base_spec)
    removed_spec["hand"] = [DDCROW] + FILLERS[:4]
    removed = replay_template(removed_spec, tmpl, cfg, root=root)
    out["migration_removed_card"] = {
        "ok": removed["ok"], "reason": removed.get("reason"), "step": removed.get("step")}
    cache = OpeningCache()
    key = cache.key(base_spec, cfg)
    t0 = time.perf_counter()
    cache.put(key, base["summary"])
    hit = cache.get(key)
    out["exact_cache"] = {
        "hit": hit is not None, "lookup_ms": round((time.perf_counter() - t0) * 1000, 4),
        "saved_search_sec": base["summary"]["stats"]["elapsed_sec"],
        "hits": cache.hits, "misses": cache.misses,
    }
    return out


def interference_section(root, known):
    root = root or find_root()
    cfg = SearchConfig(script_source="lua", pruning_mode="optimized",
                       resource_eval="light", node_budget=60, time_budget=20.0)
    route = next((r for r in known["routes"] if r["name"] == "opp_negate"), None)
    spec = make_scenario(name="interference_probe", opp="negate")
    out = {}
    if route and route.get("prefix"):
        windows = collect_windows(spec, route["prefix"], cfg, root=root)
        out["windows"] = {
            "count": len(windows["windows"]),
            "items": [{"step": w["step"], "prompt": w["prompt"],
                       "choices": len(w["choices"]),
                       "reject_labels": w["reject_labels"][:5]}
                      for w in windows["windows"][:12]],
        }
        if windows["windows"]:
            w = windows["windows"][0]
            label = (w["reject_labels"] or w["choices"])[0]
            probe = probe_window(spec, route["prefix"][:w["prefix_index"]],
                                 0, label, cfg, root=root)
            out["probe"] = {
                "ok": probe["ok"], "reason": probe.get("reason"),
                "choice": probe.get("choice"), "next_prompt": probe.get("next_prompt"),
                "before_turn": (probe.get("snapshot_before") or {}).get("turn_count"),
                "after_turn": (probe.get("snapshot_after") or {}).get("turn_count"),
            }
            if probe["ok"]:
                vis = visible_state(probe["snapshot_before"], 0)
                out["visible_state"] = {
                    "opponent_hand_visible_cards": len(vis["zones"]["1"]["hand"]),
                    "opponent_hand_count": vis["opponent_hand_count"],
                    "deck_order_present": any("deck_order" in k for k in vis),
                }
    budget = InterferenceBudget(1)
    out["budget"] = {"limit": budget.limit, "allow_before": budget.allow(),
                     "remaining_after_use": budget.use(),
                     "allow_after": budget.allow()}
    return out
