"""Independent acceptance comparison, controls, and per-card table."""
import csv
import json
import math
import random
import time
from collections import Counter
from pathlib import Path

from ..r4.ydk import load_ydk
from ..r8 import core
from ..r8.semantics import SemanticSource
from . import deck_config, library, probability, specs, validation
from .validation_run import wilson

OUT = Path(__file__).resolve().parent.parent / "r9_results" / "comparison"
INERT = 999999999

from .compare_helpers import (_deck_cov, _engine_sample, _minus, _per_card,
                             _plus, _random_legal)


def run(out_dir=None, seeds=range(2000, 2016)):
    out_dir = Path(out_dir or OUT)
    out_dir.mkdir(parents=True, exist_ok=True)
    opt = json.loads((Path(__file__).resolve().parent.parent / "r9_results" /
                      "deck_optimization" / "optimization.json")
                     .read_text(encoding="utf-8"))
    part = deck_config.partition()
    rb, _, _ = library.routes_from_matrix()
    tactics = validation.load_tactics()
    cards = core.load_cards()
    src = SemanticSource("raw_lua_only")
    program = {int(k): int(v) for k, v in opt["program_deck_counts"].items()}
    prog_extra = [int(x) for x in opt["extra_deck"]]
    orig = core.load_r6_deck(core.ELF_ORIG)
    original = Counter(int(x) for x in orig["main"])
    orig_extra = [int(x) for x in orig["extra"]]
    cf_path = (Path(__file__).resolve().parent.parent / "r9_results" /
               "counterfactual" / "counterfactual.json")
    cf = json.loads(cf_path.read_text(encoding="utf-8")).get("cards", {}) \
        if cf_path.exists() else {}

    # Freeze program prediction before loading/computing original comparison.
    prog_goals = _deck_cov(rb, program)
    table = _per_card(rb, cards, original, program, cf)
    freeze = {"program_counts": {str(k): v for k, v in program.items()},
              "program_extra": prog_extra,
              "program_math_coverage": {k: v["percent"]
                                        for k, v in prog_goals.items()},
              "per_card_table": table}
    (out_dir / "freeze_program.json").write_text(
        json.dumps(freeze, ensure_ascii=False, indent=1), encoding="utf-8")

    y45 = load_ydk(Path(__file__).resolve().parent.parent / "r5_decks" /
                   "耀圣_45.ydk")
    y45_main = Counter(int(x) for x in y45["main"])
    y45_extra = [int(x) for x in y45["extra"]]
    dup_vc = {c: 0 for c in part["variable_codes"]}
    for c in (12375297, 13597785, 24092792, 56651978, 59581480,
              64491754, 85976588):
        dup_vc[c] = 3
    dup_vc[97556336] = 1
    dup_vc[10266279] = 1
    dup = deck_config.deck_counts(part, dup_vc)
    red_vc = {c: 0 for c in part["variable_codes"]}
    red_vc.update({13597785: 1, 59581480: 1, 56651978: 1, 12375297: 3,
                   24092792: 3, 64491754: 3, 85976588: 3, 97556336: 3,
                   10266279: 2, 25661743: 2, 70488851: 1})
    red = deck_config.deck_counts(part, red_vc)
    rand_decks = [_random_legal(part, seed=s) for s in range(2020, 2040)]
    rand_stats = [_deck_cov(rb, d) for d in rand_decks]
    rand_median_idx = sorted(range(len(rand_decks)),
                             key=lambda i: rand_stats[i]["full"]["numerator"])[
        len(rand_decks) // 2]
    rand_med = rand_decks[rand_median_idx]
    decks = [
        ("program", program, prog_extra),
        ("original", original, orig_extra),
        ("yaosheng_45", y45_main, y45_extra),
        ("duplicated_components", dup, prog_extra),
        ("reduced_starters", red, prog_extra),
        ("random_legal_median", rand_med, prog_extra),
    ]
    results = {}
    t0 = time.perf_counter()
    for name, dc, extra in decks:
        cov = _deck_cov(rb, dc)
        eng = _engine_sample(name, dc, extra, rb, tactics, src, seeds=seeds)
        results[name] = {
            "main_counts": {str(k): int(v) for k, v in sorted(dc.items())},
            "extra": extra, "math_coverage": cov,
            "engine": eng,
        }
    results["random_legal_population"] = {
        "n_decks": len(rand_decks), "seeds": list(range(2020, 2040)),
        "full_percent_min": min(x["full"]["percent"] for x in rand_stats),
        "full_percent_mean": round(sum(x["full"]["percent"]
                                       for x in rand_stats) / len(rand_stats), 6),
        "full_percent_max": max(x["full"]["percent"] for x in rand_stats),
        "selected_median_index": rand_median_idx,
    }
    out = {"schema": "r9_comparison_v1", "seeds": list(seeds),
           "decks": results, "per_card_table": table,
           "elapsed_sec": round(time.perf_counter() - t0, 4)}
    (out_dir / "comparison.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    with open(out_dir / "per_card.csv", "w", newline="",
              encoding="utf-8") as f:
        w = csv.writer(f)
        keys = ["code", "name", "original_count", "program_count",
                "coverage_if_minus_1", "coverage_if_plus_1", "hand_draw_prob",
                "coverage_with_card_in_hand", "hand_route_count",
                "deck_route_count", "generic_route_count", "roles",
                "substitute_codes", "tactics_participated", "reason"]
        w.writerow(keys)
        for r in table:
            w.writerow([r[k] for k in keys])
    src.close()
    return out, out_dir / "comparison.json"


if __name__ == "__main__":
    res, p = run()
    print(json.dumps({"path": str(p),
                      "decks": {k: v["math_coverage"]["full"]["percent"]
                                for k, v in res["decks"].items()
                                if "math_coverage" in v},
                      "sec": res["elapsed_sec"]}))
