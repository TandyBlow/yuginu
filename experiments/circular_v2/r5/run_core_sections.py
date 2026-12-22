"""Core R5 experiment sections: audit, openings, singles, pairs, compare, best."""
from pathlib import Path

from . import exp_basics, exp_decks, openings, specs, starter_scan
from .defaults import make_cfg
from .io_utils import item_cache, load_json, save_json

MATH_DECK_FILES = ("原神.ydk", "math_minus_1.ydk", "math_minus_2.ydk",
                   "math_minus_3.ydk", "math_no_laplacian.ydk", "原神_45.ydk")
YS_DECK_FILES = ("耀圣.ydk", "耀圣_45.ydk")


def deck_key(name):
    return name.replace(".ydk", "")


def scan_singles(deck_name, deck, root, corpus, names, cfg, cache_dir,
                 opp_present=False):
    base = {}
    for code in sorted(set(deck["main"])):
        key = ("single_v3", deck_name, code, "empty", cfg.node_budget,
               cfg.time_budget, cfg.seed)
        base[code] = item_cache(cache_dir, key, lambda c=code: starter_scan.scan_one(
            deck_name, c, deck, root, corpus, names, cfg, mode="single"))
    opp = {}
    if opp_present:
        for code in sorted(base):
            key = ("single_v3", deck_name, code, "opp", cfg.node_budget,
                   cfg.time_budget, cfg.seed)
            opp[code] = item_cache(cache_dir, key, lambda c=code: starter_scan.scan_one(
                deck_name, c, deck, root, corpus, names, cfg, mode="single_opp"))
    rows = []
    for code in sorted(base):
        b = base[code]
        o = opp.get(code)
        row = dict(b)
        row["opp_present"] = ({
            "status": o["status"], "criteria": o["criteria"],
            "best": o["best"], "usage": o.get("usage")} if o else None)
        row["classification"] = starter_scan.classify_single(b, o)
        rows.append(row)
    return rows


def starter_sets(rows):
    out = {"true_single": [], "hand_cost_single": [], "opponent_dependent": [],
           "partial_touch": [], "unresolved": [], "no_touch": [], "other": []}
    for r in rows:
        kind = r["classification"]["kind"]
        if kind in ("true_single", "hand_cost_single", "opponent_dependent"):
            out[kind].append(r["code"])
        elif kind == "partial_touch":
            out["partial_touch"].append(r["code"])
        elif "unresolved" in kind:
            out["unresolved"].append(r["code"])
        elif kind == "no_touch":
            out["no_touch"].append(r["code"])
        else:
            out["other"].append(r["code"])
    out["all_extension"] = sorted(set(out["true_single"]) |
                                  set(out["hand_cost_single"]))
    return out


def section_audit(root, results_dir, engine=None):
    data = exp_basics.audit(root, engine=engine, probe=True)
    save_json(results_dir / "audit.json", data)
    return data


def section_openings(root, results_dir):
    data = exp_basics.open_stats(root)
    save_json(results_dir / "openings.json", data)
    return data


def section_singles(root, corpus, names, cache_dir, results_dir):
    cfg = make_cfg(node_budget=60, time_budget=12.0)
    decks = specs.load_all(root)
    out = {}
    for name, deck in decks.items():
        opp_flag = name in ("原神.ydk", "耀圣.ydk")
        rows = scan_singles(name, deck, root, corpus, names, cfg, cache_dir,
                            opp_present=opp_flag)
        sets = starter_sets(rows)
        payload = {"deck": name, "cfg": cfg.as_dict(), "starters": sets,
                   "rows": rows}
        save_json(results_dir / f"singles_{deck_key(name)}.json", payload)
        out[name] = {"starters": sets, "counts": {
            k: len(v) for k, v in sets.items()}}
    save_json(results_dir / "singles_summary.json", out)
    return out


def section_pairs(root, corpus, names, cache_dir, results_dir):
    cfg = make_cfg(node_budget=60, time_budget=12.0)
    decks = specs.load_all(root)
    out = {}
    for name in ("原神.ydk", "耀圣.ydk"):
        deck = decks[name]
        sdata = load_json(results_dir / f"singles_{deck_key(name)}.json")
        rows = sdata["rows"]
        pairs, non_starters = starter_scan.pair_candidates(rows)
        pr = []
        for a, b in pairs:
            key = ("pair_v3", name, a, b, cfg.node_budget, cfg.time_budget,
                   cfg.seed)
            pr.append(item_cache(cache_dir, key, lambda a=a, b=b: starter_scan.scan_one(
                name, a, deck, root, corpus, names, cfg, mode="pair", partner=b)))
        classified = starter_scan.classify_pairs(pr, rows)
        payload = {"deck": name, "non_starters": non_starters,
                   "pairs_tested": len(pairs), "rows": classified}
        save_json(results_dir / f"pairs_{deck_key(name)}.json", payload)
        out[name] = {"pairs_tested": len(pairs), "kinds": {}}
        for r in classified:
            out[name]["kinds"][r["kind"]] = out[name]["kinds"].get(r["kind"], 0) + 1
    save_json(results_dir / "pairs_summary.json", out)
    return out


def section_added_45(root, corpus, names, results_dir):
    cfg = make_cfg(node_budget=60, time_budget=12.0)
    decks = specs.load_all(root)
    out = {}
    for name, base_name in (("原神_45.ydk", "原神.ydk"), ("耀圣_45.ydk", "耀圣.ydk")):
        sdata = load_json(results_dir / f"singles_{deck_key(base_name)}.json")
        starters = sorted(set(sdata["starters"]["all_extension"]))
        res = exp_decks.added_card_tests(name, decks[name], exp_decks.ADDED_45,
                                         starters, root, corpus, names, cfg)
        out[name] = res
    save_json(results_dir / "added_45.json", out)
    return out


def section_compare(root, corpus, names, results_dir, n_openings=12,
                    base_seed=5000):
    cfg = make_cfg(node_budget=60, time_budget=15.0)
    decks = specs.load_all(root)
    opp = decks["耀圣.ydk"]
    singles = {}
    for name in decks:
        s = load_json(results_dir / f"singles_{deck_key(name)}.json")
        if s:
            singles[name] = starter_sets(s["rows"])
    out = {}
    for name, deck in decks.items():
        specs_list = specs.paired_specs(deck, opp, range(n_openings),
                                        base_seed=base_seed)
        rows = []
        for i, spec in enumerate(specs_list):
            key = ("compare", name, i, spec["seed"], cfg.node_budget,
                   cfg.time_budget)
            rows.append(item_cache(cache_dir_of(results_dir), key,
                                   lambda n=name, s=spec: exp_decks.evaluate_opening(
                                       n, s, root, corpus, cfg)))
        base_name = ("原神.ydk" if name in MATH_DECK_FILES else
                     "耀圣.ydk" if name in YS_DECK_FILES else name)
        base_starters = singles.get(base_name, {}).get("all_extension", [])
        own_starters = singles.get(name, {}).get("all_extension", [])
        agg = exp_decks.aggregate_deck(rows, own_starters, direct_code=36521307)
        agg["base_starter_codes"] = base_starters
        agg["base_starter_present_rate"] = (
            sum(1 for r in rows if any(c in r["hand"] for c in base_starters)) /
            len(rows) if rows else None)
        main = deck["main"]
        agg["own_starter_exact_prob"] = openings.p_any_codes(main, own_starters)
        agg["base_starter_exact_prob"] = openings.p_any_codes(main, base_starters)
        agg["direct_card_exact_prob"] = openings.p_at_least_one(main, 36521307)
        out[name] = {"aggregate": agg, "own_starters": own_starters,
                     "rows": rows}
    save_json(results_dir / "compare.json", out)
    return out


def cache_dir_of(results_dir):
    return Path(results_dir).parent.parent.parent / "_out" / "r5_cache"


def section_best(root, results_dir):
    cmp_data = load_json(results_dir / "compare.json")
    sdata = load_json(results_dir / "singles_best_deck.json")
    rows = cmp_data["best_deck.ydk"]["rows"] if cmp_data else []
    isolated = exp_decks.best_isolated(sdata["rows"], rows) if sdata else None
    payload = {"aggregate": cmp_data.get("best_deck.ydk", {}).get("aggregate")
               if cmp_data else None,
               "isolated": isolated,
               "starters": sdata.get("starters") if sdata else None}
    save_json(results_dir / "best.json", payload)
    return payload
