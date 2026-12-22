"""Non-search Round-4 sections: config, engine, census, pruning, ydk, openings."""
from pathlib import Path

from ..goaless_engine import drive_prefix2
from ..goaless_experiment import collect_small_scenarios
from ..goaless_search import explore_goaless
from ..goaless_options import resolve_spec
from ..native_duel import find_root
from ..native_protocol import MSG
from ..scenarios import make_scenario
from .bench_engine import engine_probe
from .bench_search import (compare_script_sources, json_overhead, search_modes,
                           tracemalloc_overhead)
from .census import census_prefix, prompt_class
from .config import SearchConfig
from .coverage import visible_board_key
from .openings import (brute_force_distribution, probability, summarize_openings)
from .orders import make_order_fn
from .v2_probe import static_probe
from .ydk import build_scenario, load_ydk, validate_deck

PROMPT_TYPE_BY_NAME = {v: k for k, v in MSG.items()}


def script_config_section(spec, root, budget=120):
    root = root or find_root()
    combos = []
    for source in ("lua", "v2"):
        for pruning in ("conservative", "optimized"):
            cfg = SearchConfig(script_source=source, pruning_mode=pruning,
                               action_order="default", node_budget=40,
                               time_budget=30.0, resource_eval="none")
            res = drive_prefix2(spec, pruning, [], root=root,
                                order_fn=make_order_fn("default"),
                                script_source=source, strict_scripts=True)
            combos.append({
                "script_source": source, "pruning_mode": pruning,
                "actual_source": res.get("script_source"),
                "script_records": res.get("script_records"),
                "fallback_scripts": res.get("fallback_scripts"),
                "root_prompt": (res.get("prompt") or {}).get("name"),
                "root_choices": len(res.get("choices", [])),
                "config": cfg.as_dict(),
            })
    return {
        "source_comparison": compare_script_sources(spec, root, budget=budget),
        "engine_lua": engine_probe(root, script_source="lua", depth=30),
        "engine_v2": engine_probe(root, script_source="v2", depth=30),
        "config_combinations": combos,
        "pruning_search_modes": search_modes(spec, root, nodes=80),
        "tracemalloc_overhead": tracemalloc_overhead(spec, root, nodes=40),
        "json_overhead": json_overhead(spec, root, nodes=40),
    }


def census_section(spec, root, known):
    root = root or find_root()
    primary = next((r for r in known["routes"] if r["name"] == "primary"), None)
    cfg = SearchConfig(script_source="lua", pruning_mode="optimized",
                       resource_eval="light", node_budget=200, time_budget=30.0)
    route = None
    if primary and primary.get("prefix"):
        route = census_prefix(spec, primary["prefix"], cfg, root=root)
    out = {"primary_route": route}
    res = drive_prefix2(resolve_spec(spec, "optimized"), "optimized", [],
                        root=root, script_source="lua", strict_scripts=True)
    out["root"] = {"status": res["status"],
                   "prompt": (res.get("prompt") or {}).get("name"),
                   "choices": [c["label"] for c in res.get("choices", [])],
                   "raw_choices": res.get("meta", {}).get("raw_choices")}
    out["decision_class_mapping"] = {
        name: prompt_class({"type": PROMPT_TYPE_BY_NAME.get(name)})
        for name in ("SELECT_IDLECMD", "SELECT_CARD", "SELECT_CHAIN", "SELECT_PLACE",
                     "SELECT_POSITION", "SELECT_EFFECTYN", "SELECT_UNSELECT_CARD")}
    return out


def equivalence_section(root):
    root = root or find_root()
    out = {}
    for name, spec in collect_small_scenarios().items():
        sets, rows = {}, {}
        for mode in ("conservative", "optimized", "approximate"):
            cfg = SearchConfig(pruning_mode=mode, script_source="lua",
                               resource_eval="light", node_budget=50000,
                               time_budget=60.0)
            r = explore_goaless(spec, mode=mode, max_nodes=cfg.node_budget,
                                timeout=cfg.time_budget, root=root,
                                collect_snapshots=True, measure_memory=False,
                                symmetry_prune=cfg.symmetry_prune(),
                                dedup_states=cfg.effective_dedup(),
                                script_source="lua", strict_scripts=True)
            boards = {visible_board_key(t["snapshot"]) for t in r["terminals"]
                      if t.get("snapshot")}
            sets[mode] = boards
            rows[mode] = {"nodes": r["stats"]["nodes_explored"],
                          "boards": len(boards),
                          "elapsed_sec": r["stats"]["elapsed_sec"],
                          "budget": r["stats"]["budget"],
                          "pruned_duplicate_states": r["stats"]["pruned_duplicate_states"],
                          "pruned_symmetry_options": r["stats"]["pruned_symmetry_options"]}
        base = sets["conservative"]
        for mode in rows:
            rows[mode]["missing_vs_conservative"] = len(base - sets[mode])
            rows[mode]["extra_vs_conservative"] = len(sets[mode] - base)
        out[name] = rows
    return out


def v2_static_section(root):
    return static_probe(root)


def ydk_section(root, engine=None):
    root = Path(root or find_root())
    out = {}
    for path in ("best_deck.ydk", "decks/他妈西.ydk"):
        full = root / path
        if full.exists():
            deck = load_ydk(full)
            out[path] = validate_deck(deck, root=root, engine=engine)
    deck = load_ydk(root / "best_deck.ydk")
    spec = build_scenario(deck, seed=7, hand_size=5, first_player=0,
                          name="best_deck_smoke")
    cfg = SearchConfig(script_source="lua", node_budget=15, time_budget=10.0,
                       resource_eval="none")
    from .search import run_search
    res = run_search(spec, cfg, root=root)
    out["best_deck_smoke"] = {
        "hand": spec["hand"], "nodes": res["summary"]["stats"]["nodes_explored"],
        "decisions": res["summary"]["stats"]["decisions"],
        "blocked_example": res["summary"]["stats"].get("blocked_example"),
        "elapsed_sec": res["summary"]["stats"]["elapsed_sec"],
    }
    t2 = make_scenario()
    t2.update({"hand": [36521307], "deck": [27182739], "extra": [],
               "turn_limit": 2, "self_player": 1})
    r2 = run_search(t2, SearchConfig(script_source="lua", node_budget=20,
                                    time_budget=10.0, resource_eval="light"),
                    root=root)
    out["second_player_smoke"] = {
        "self_player": 1, "nodes": r2["summary"]["stats"]["nodes_explored"],
        "decisions": r2["summary"]["stats"]["decisions"],
        "coverage": r2["summary"]["coverage"],
        "initial_present": r2["summary"]["initial_present"],
    }
    return out


def openings_section(spec):
    deck = list(spec["hand"]) + list(spec["deck"])
    out = {
        "nine_deck": summarize_openings(deck, 5),
        "base_hand_probability": probability(deck, spec["hand"]),
        "brute_force_small": {str(k): v for k, v in
                              brute_force_distribution([1, 1, 2, 2, 3], 2).items()},
        "unique_40_deck": summarize_openings(list(range(1, 41)), 5),
        "multiset_hand": summarize_openings([1, 1, 1, 2, 2, 3, 3, 4, 4, 5], 3),
    }
    out["brute_force_small_sum"] = round(sum(out["brute_force_small"].values()), 12)
    return out
