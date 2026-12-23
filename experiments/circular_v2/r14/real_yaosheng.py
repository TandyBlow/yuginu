"""Yaosheng route-database evaluation for the R14 real-deck section."""
from pathlib import Path

from . import common, real_routes
from .model_equiv import equivalent_hand_count

ROOT = Path(__file__).resolve().parents[3]
R10_OPT = ROOT / "experiments/circular_v2/r10_results/reoptimize"


def _deck_paths():
    return {
        "original": R10_OPT / "original.ydk",
        "program_r9": R10_OPT / "program_r9.ydk",
        "expanded_full": R10_OPT / "expanded_full.ydk",
        "r11_candidate": ROOT / "experiments/circular_v2/r11_results/decks/yaosheng_r11_candidate.ydk",
        "r11_alt975": ROOT / "experiments/circular_v2/r11_results/decks/yaosheng_r11_candidate_alt975.ydk",
    }


def _normalize_deck(main, extra):
    return {"main": dict(sorted(main.items())), "extra": dict(sorted(extra.items())),
            "main_size": sum(main.values()), "extra_size": sum(extra.values())}


def yaosheng_section(out_dir):
    from ..r10 import loader, routes as rl
    world = loader.load_world(apply_semantics=True, include_r10=True)
    deck_paths = _deck_paths()
    decks = {name: real_routes.load_ydk(p) for name, p in deck_paths.items()}
    goals = ("any", "full", "hana", "crystal", "pair")
    ref_curves = {}
    out = {"source": "R10 world 173 routes; explicit hand_min/deck_min/extra_min; "
                     "generic search-step eligibility not re-validated",
           "decks": {}, "goals": list(goals)}
    for name, d in decks.items():
        out["decks"][name] = {
            "path": str(deck_paths[name].relative_to(ROOT)),
            "main_size": d["main_size"], "extra_size": d["extra_size"],
            "legal_40_main": d["main_size"] == 40 and max(d["main"].values()) <= 3,
            "legal_extra_le15": d["extra_size"] <= 15,
        }
    for name, d in decks.items():
        rec = {}
        for gname in goals:
            rsel = world["routes"] if gname == "any" else rl.routes_for_goal(
                world["routes"], world["goals"][gname],
                extra_codes=list(d["extra"].elements()))
            conds = real_routes.filter_routes(rsel, d["main"], d["extra"])
            fc = real_routes.f_curve(conds, d["main"], hs=(1, 2, 3, 4, 5))
            k = real_routes.min_k(conds, d["main"], max_h=5)
            wmc = real_routes.waiting_mc(
                conds, d["main"], opening=5, samples=5000, seed=7,
                H_values=(1, 2, 3, 5, 10), all_draws=True)
            rec[gname] = {
                "route_conds": len(conds),
                "K": k.get("k"), "K_witness": k.get("witness_hand"),
                "F_curve_h1_to_5": fc["curve"],
                "static_possible_full_hand": real_routes.static_possible(
                    conds, d["main"]),
                "waiting_mc": wmc,
            }
            if name == "original":
                ref_curves[gname] = [(r["h"], r["probability"])
                                     for r in fc["curve"]]
        out["decks"][name]["goals"] = rec
    for name in out["decks"]:
        for gname in goals:
            rec = out["decks"][name]["goals"][gname]
            f5 = rec["F_curve_h1_to_5"][4]["probability"]
            eq = equivalent_hand_count(ref_curves[gname], f5, deck_size=40)
            rec["equivalent_hand_vs_original_curve"] = eq
    common.write_json(out_dir / "real_decks.json", out)
    rows = []
    for name, rec in out["decks"].items():
        for gname in goals:
            g = rec["goals"][gname]
            rows.append({
                "archetype": "yaosheng", "deck": name, "goal": gname,
                "K": g["K"], "F_h5": g["F_curve_h1_to_5"][4]["probability"],
                "R_H5": next(x["R_H"] for x in g["waiting_mc"]["H_sensitivity"]
                             if x["H"] == 5),
                "never_within_all_draws": g["waiting_mc"]["never_within_all_draws"],
            })
    return out, rows
