"""Section F: route-database math and engine evidence on real archetypes."""
import json
import time
from collections import Counter
from pathlib import Path

from . import common, real_engine, real_math, real_routes, real_status
from .real_yaosheng import yaosheng_section, _normalize_deck
from .model_equiv import equivalent_hand_count
ROOT = Path(__file__).resolve().parents[3]
R10_OPT = ROOT / "experiments/circular_v2/r10_results/reoptimize"

def zhanji_section():
    path = ROOT / "experiments/circular_v2/r5_decks/原神.ydk"
    deck = real_routes.load_ydk(path)
    gen = json.loads((ROOT / "experiments/circular_v2/r9_results/generality/generality.json")
                     .read_text(encoding="utf-8"))
    routes = gen["routes"]
    conds = real_routes.filter_routes(routes, deck["main"], deck["extra"])
    fc = real_routes.f_curve(conds, deck["main"], hs=(1, 2, 3, 4, 5))
    k = real_routes.min_k(conds, deck["main"], max_h=5)
    exact = real_math.zhanji_single_route(40, deck["main"].get(36521307, 0))
    copy_sweep = []
    for copies in range(0, 4):
        f = real_math.p_at_least_one(40, copies, 5)
        copy_sweep.append({"copies": copies, "F_h5": round(f, 10),
                           "K": 1 if copies > 0 else None})
    # Route key cards: removing/replacing them with filler changes route count.
    key_cards = sorted({int(c) for r in routes for c in
                        list((r.get("hand_min") or {})) +
                        list((r.get("deck_min") or {}))})
    marginals = []
    for c in key_cards:
        d = Counter(deck["main"])
        d[c] = 0
        if d[c] == 0:
            del d[c]
        filler = 40 - sum(d.values())
        if filler:
            d[0] = d.get(0, 0) + filler
        cs = real_routes.filter_routes(routes, d, deck["extra"])
        f5 = real_routes.f_curve(cs, d, hs=(5,))["curve"][0]["probability"]
        marginals.append({"card": c, "removed_available_routes": len(conds) - len(cs),
                          "F_h5_without": f5})
    base_curve = [(r["h"], r["probability"]) for r in fc["curve"]]
    eq = equivalent_hand_count(base_curve, exact["F_curve"][5]["probability"],
                               deck_size=40)
    return {
        "deck_path": str(path.relative_to(ROOT)),
        "deck": _normalize_deck(deck["main"], deck["extra"]),
        "route_db_source": "r9_results/generality/generality.json",
        "route_count_total": len(routes),
        "route_count_after_extra_filter": sum(
            1 for r in routes if all(deck["extra"].get(int(k), 0) >= int(v)
                                     for k, v in (r.get("extra_min") or {}).items())),
        "route_conds": len(conds),
        "proven_unavailable_routes": [
            r.get("goal") for r in routes
            if any(deck["extra"].get(int(k), 0) < int(v)
                   for k, v in (r.get("extra_min") or {}).items())],
        "K": k.get("k"), "K_witness": k.get("witness_hand"),
        "F_curve_route_db": fc["curve"],
        "exact_single_starter_waiting": exact,
        "equivalent_hand_on_own_curve": eq,
        "starter_copy_sweep": copy_sweep,
        "key_card_marginals_route_coverage": marginals,
        "status": {"route_db": "abstract_route_db",
                   "engine": "saved r9_generality known_r8_outcomes verified=13; "
                             "not re-run in R14"},
    }


def _witch_deck(orig_main, specials):
    base = Counter(orig_main)
    need = len(specials)
    for c in sorted(base):
        if need <= 0:
            break
        if c in specials:
            continue
        while need > 0 and base[c] > 1:
            base[c] -= 1
            need -= 1
            break
    for c in sorted(base):
        while need > 0 and base[c] > 0:
            base[c] -= 1
            need -= 1
            if base[c] == 0:
                del base[c]
                break
    for c in specials:
        base[c] += 1
    return base


def witch_section():
    orig = real_routes.load_ydk(R10_OPT / "original.ydk")
    core = [36458063, 78700060, 7672244]
    variants = {
        "original_423585": core + [423585],
        "sub_3019642": core + [3019642],
        "sub_3376703": core + [3376703],
        "three_activators": core + [423585, 3019642, 3376703],
        "two_witch_copies": [36458063, 36458063, 78700060, 7672244, 423585],
        "no_activator": core,
    }
    ref_curve = None
    results = {}
    for name, specials in variants.items():
        main = _witch_deck(orig["main"], specials)
        groups = [main.get(c, 0) for c in core]
        optional_cards = [c for c in specials if c not in core]
        groups.append(sum(main.get(c, 0) for c in set(optional_cards)))
        if name == "two_witch_copies":
            groups = [main.get(36458063, 0), main.get(78700060, 0),
                      main.get(7672244, 0), main.get(423585, 0)]
        w = real_math.groups_waiting(40, groups)
        if ref_curve is None and name == "three_activators":
            pass
        results[name] = {
            "deck_main": {str(k): v for k, v in sorted(main.items())},
            "main_size": sum(main.values()),
            "max_copies": max(main.values()),
            "legal_40_main": sum(main.values()) == 40 and max(main.values()) <= 3,
            "groups": groups,
            "math": w,
        }
        if name == "three_activators":
            ref_curve = real_math.curve_points(w["F_curve"])
    for name, rec in results.items():
        eq = equivalent_hand_count(ref_curve,
                                   rec["math"]["F_curve"][5]["probability"],
                                   deck_size=40)
        rec["equivalent_hand_on_highest_coverage_ref"] = eq
    live = {"core": real_engine.verify_witch_core()}
    for sub in (3019642, 3376703):
        live["sub_%d" % sub] = real_engine.verify_witch_substitute(sub)
    return {
        "core_cards": core,
        "activators": [423585, 3019642, 3376703],
        "deck_build_note": "4-6 special slots placed into a 40-card legal build "
                           "derived from r10 original deck; filler composition "
                           "does not enter route hand_min constraints.",
        "variants": results,
        "live_engine_verification": live,
        "status": {
            "route_db": "R13 D route explicit 4-card hand requirement",
            "engine": "live verify_plan replay=True, seed=7, L0-L6 recorded",
            "opponent_condition": "route requires opponent hand/field >=1; "
                                  "engine uses standard opp_hand=5",
        },
    }


def run(out_dir=None, verbose=True):
    out_dir = common.ensure_dir(out_dir or common.OUT_DIR)
    t0 = time.perf_counter()
    res = {
        "schema": "r14_real_decks_v1",
        "zhanji": zhanji_section(),
        "yaosheng": None,
        "witch": witch_section(),
        "saved_engine_evidence": real_engine.load_saved_engine_evidence(),
        "run": common.Timer().stats(elapsed_sec=round(time.perf_counter() - t0, 3)),
    }
    if verbose:
        print("R14 斩机/魔女完成; 计算耀圣...")
    yao, rows = yaosheng_section(out_dir)
    res["yaosheng"] = yao
    res["status_classification"] = real_status.status_classification(res)
    for arch in ("zhanji", "witch"):
        if arch == "zhanji":
            z = res["zhanji"]
            rows.insert(0, {"archetype": "zhanji", "deck": "原神", "goal": "any",
                            "K": z["K"], "F_h5": z["exact_single_starter_waiting"]["F_curve"][5]["probability"],
                            "R_H5": next(x["R_H"] for x in z["exact_single_starter_waiting"]["H_sensitivity"] if x["H"] == 5),
                            "never_within_all_draws": z["exact_single_starter_waiting"]["P_T_infinity"]})
        else:
            for name, rec in res["witch"]["variants"].items():
                m = rec["math"]
                rows.append({"archetype": "witch", "deck": name, "goal": "magic_destroy_all",
                             "K": m.get("K"), "F_h5": m["F_curve"][5]["probability"],
                             "R_H5": next((x["R_H"] for x in m.get("H_sensitivity", []) if x["H"] == 5), None),
                             "never_within_all_draws": m.get("P_T_infinity")})
    common.write_csv(out_dir / "real_decks.csv", rows)
    common.write_json(out_dir / "real_decks.json", res)
    res["run"] = common.Timer().stats(elapsed_sec=round(time.perf_counter() - t0, 3))
    if verbose:
        print("R14 真实卡组实验完成:", res["run"])
        print("  zhanji F5", res["zhanji"]["F_curve_route_db"][4]["probability"],
              "witch variants", {k: v["math"]["F_curve"][5]["probability"]
                                 for k, v in res["witch"]["variants"].items()})
        print("  yaosheng full F5", {k: v["goals"]["full"]["F_curve_h1_to_5"][4]["probability"]
                                     for k, v in res["yaosheng"]["decks"].items()})
    return res


if __name__ == "__main__":
    run(verbose=True)
