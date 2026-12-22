"""Section 4: equal-time algorithm benchmark, budget curve, route transfer."""
from ..r4.search import run_search
from . import defaults, exp_interference, exp_search, openings, specs
from .io_utils import item_cache, save_json


def section_perf(root, corpus, names, results_dir, cache_dir):
    cfg = defaults.make_cfg(node_budget=2000, time_budget=6.0)
    decks = specs.load_all(root)
    opp = decks["耀圣.ydk"]
    out = {}
    for deck_name in ("原神.ydk", "耀圣.ydk"):
        deck = decks[deck_name]
        sample = openings.sample_openings(deck["main"], 2, seed=424242)
        sp_list = [specs.hand_spec(deck, r["hand"], seed=31000 + i,
                                   opp_deck=opp, opp_seed=41000 + i)
                   for i, r in enumerate(sample)]
        rows = []
        for i, sp in enumerate(sp_list):
            key = ("perf_v2", deck_name, i, sp["seed"], tuple(sp["hand"]),
                   cfg.node_budget, cfg.time_budget)
            rows.append(item_cache(cache_dir, key, lambda sp=sp: exp_search.bench_algorithms(
                sp, root, corpus, cfg, node_budget=cfg.node_budget,
                time_budget=cfg.time_budget)))
        bc = exp_search.budget_curve(
            sp_list[0], root, corpus, defaults.make_cfg(node_budget=400,
                                                        time_budget=30.0),
            budgets=(25, 50, 100, 200, 400), algorithms=("dfs", "hybrid"),
            time_budget=30.0)
        base = run_search(sp_list[0], defaults.make_cfg(node_budget=60,
                                                       time_budget=15.0),
                          root=root, corpus=corpus)["result"]
        src_terms = exp_interference.select_routes(base["terminals"], 2)
        src_prefixes = [t["prefix"] for t in src_terms]
        extra = openings.sample_openings(deck["main"], 4, seed=55555)
        targets = [(f"t{j}", specs.hand_spec(deck, r["hand"], seed=52000 + j,
                                             opp_deck=opp, opp_seed=62000 + j))
                   for j, r in enumerate(extra)]
        transfer = exp_search.transfer_study(
            src_prefixes, targets,
            defaults.make_cfg(node_budget=8, time_budget=6.0), root, corpus,
            replan_nodes=6)
        same_targets = [(f"s{j}", specs.hand_spec(deck, sp_list[0]["hand"],
                                                  seed=53000 + j, opp_deck=opp,
                                                  opp_seed=63000 + j))
                        for j in range(4)]
        transfer_same = exp_search.transfer_study(
            src_prefixes, same_targets,
            defaults.make_cfg(node_budget=8, time_budget=6.0), root, corpus,
            replan_nodes=6)
        out[deck_name] = {
            "openings": [{"hand": sp["hand"], "seed": sp["seed"],
                          "algorithms": res} for sp, res in zip(sp_list, rows)],
            "budget_curve": bc, "transfer": transfer,
            "transfer_same_hand": transfer_same,
            "cache": exp_search.cache_check(sp_list[0], sp_list[1],
                                            defaults.make_cfg(node_budget=60,
                                                              time_budget=15.0)),
        }
    save_json(results_dir / "perf.json", out)
    return out
