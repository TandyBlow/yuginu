"""R10 algorithmic re-optimization with independent metrics and ydk export."""
import json
import time
from pathlib import Path

from ..r9 import deck_config
from . import (deck_constraints, metrics, optimizer_r10, reoptimize_util as RU,
               routes as R)

OUT = Path(__file__).resolve().parent.parent / "r10_results" / "reoptimize"


def full_routes(world, extra=None):
    extra = world["extra"] if extra is None else extra
    return R.routes_for_goal(world["routes"], world["goals"]["full"],
                             extra_codes=extra)


def _hill(routes, dc, starts, score_fn=None, max_evals=400, max_rounds=15):
    best = None
    runs = []
    for name, vc in starts:
        res = optimizer_r10.optimize_hill_climb(
            routes, dc, start_vc=vc, score_fn=score_fn,
            max_rounds=max_rounds, max_evals=max_evals)
        runs.append({"start": name, "score": res["score"],
                     "variable_counts": res["variable_counts"],
                     "evals": res["evals"]})
        if best is None or res["primary"] > best["primary"]:
            best = res
            best["start"] = name
    out = dict(best)
    out["runs"] = runs
    return out


def run(out_dir=None, hill_evals=200, hill_rounds=8, hl_evals=30,
        hl_rounds=4):
    out_dir = Path(out_dir or OUT)
    out_dir.mkdir(parents=True, exist_ok=True)
    wE = _load(True, True)
    wB = _load(True, False)
    part = deck_config.partition()
    dc = deck_constraints.DeckConstraints.from_partition(part)
    r9 = loader_r9()
    starts = RU.starts(part, r9)
    t0 = time.perf_counter()
    res = {}
    routes_E = full_routes(wE)
    routes_B = full_routes(wB)
    res["expanded_full"] = _hill(routes_E, dc, starts[:2],
                                 max_evals=hill_evals, max_rounds=hill_rounds)
    print('expanded done', round(time.perf_counter() - t0, 1), flush=True)
    res["corrected_consistency"] = _hill(
        routes_B, dc, starts[:2], max_evals=hill_evals, max_rounds=hill_rounds)
    print('corrected done', round(time.perf_counter() - t0, 1), flush=True)
    # per-goal and union candidates for Pareto set
    for goal in ("pair", "hana", "crystal", "full_normal", "user_end"):
        rs = R.routes_for_goal(wE["routes"], wE["goals"][goal],
                               extra_codes=wE["extra"])
        if not rs:
            res[goal] = None
            continue
        res[goal] = _hill(rs, dc, starts[:1], max_evals=60,
                          max_rounds=4)
    seen, union_rs = set(), []
    for goal in ("full", "full_normal", "pair", "hana", "crystal", "user_end"):
        for r in R.routes_for_goal(wE["routes"], wE["goals"][goal],
                                   extra_codes=wE["extra"]):
            key = R.route_signature(r)
            if key not in seen:
                seen.add(key)
                union_rs.append(r)
    res["goal_union"] = _hill(union_rs, dc, starts[:1],
                              max_evals=80, max_rounds=4)
    print('per-goal done', round(time.perf_counter() - t0, 1), flush=True)
    # hand-loss aware objectives
    for mode in ("active", "random"):
        fn, cache = RU.hand_loss_fn(routes_E, mode, k=1)
        res[f"{mode}_loss"] = _hill(
            routes_E, dc, [("expanded", res["expanded_full"][
                "variable_counts_int"])], score_fn=fn,
            max_evals=hl_evals, max_rounds=hl_rounds)
        res[f"{mode}_loss"]["score_cache_size"] = len(cache)
        print(mode, 'loss done', round(time.perf_counter() - t0, 1),
              flush=True)
    # build unique candidate decks
    candidates = {}
    candidates["original"] = dict(r9["original"])
    candidates["program_r9"] = dict(r9["program_r9"])
    for name, rec in res.items():
        if rec and rec.get("deck_counts"):
            candidates[name] = {int(k): int(v) for k, v in
                                rec["deck_counts"].items()}
    ev_cand = metrics.MetricEvaluator(wE, extra_codes=wE["extra"])
    ev_orig = metrics.MetricEvaluator(wE, extra_codes=wE["original_extra"])
    summaries = {}
    for name, deck in candidates.items():
        ev = ev_orig if name == "original" else ev_cand
        m = ev.compact(deck, include_hand_loss=True, ks=(1,))
        summaries[name] = {
            "deck_hash": RU.deck_hash(deck), "main_size": sum(deck.values()),
            "main_counts": {str(k): int(v) for k, v in sorted(deck.items())},
            "metrics": m,
        }
    keys = ("full_cov_prob", "pair_cov_prob", "union_cov_prob",
            "hand_loss_k1_random_prob")
    rows = [dict(name=n, **{k: s["metrics"][k] for k in keys},
                 **{"deck": candidates[n]}) for n, s in summaries.items()]
    front = optimizer_r10.pareto_front(rows, keys)
    front_names = [r["name"] for r in front]
    pareto_out = []
    for r in front:
        deck = candidates[r["name"]]
        cname = f"pareto_{r['name']}"
        ydk = out_dir / f"{cname}.ydk"
        extra = wE["original_extra"] if r["name"] == "original" else part["extra"]
        deck_config.write_ydk(ydk, deck, extra)
        pareto_out.append({"name": r["name"], "ydk": str(ydk),
                           "deck_hash": summaries[r["name"]]["deck_hash"],
                           "metrics": summaries[r["name"]]["metrics"]})
    for name in ("original", "program_r9", "corrected_consistency",
                 "expanded_full", "active_loss", "random_loss"):
        if name in candidates:
            ydk = out_dir / f"{name}.ydk"
            extra = wE["original_extra"] if name == "original" else part["extra"]
            deck_config.write_ydk(ydk, candidates[name], extra)
            summaries[name]["ydk"] = str(ydk)
    result = {
        "schema": "r10_reoptimize_v1",
        "elapsed_sec": round(time.perf_counter() - t0, 3),
        "constraints": dc.to_dict(),
        "optimization": res,
        "candidates": summaries,
        "pareto_keys": list(keys),
        "pareto_front": front_names,
        "pareto_exports": pareto_out,
    }
    path = out_dir / "decks.json"
    path.write_text(json.dumps(result, ensure_ascii=False, indent=1),
                    encoding="utf-8")
    return result, path


def _load(apply_semantics, include_r10):
    from . import loader
    return loader.load_world(apply_semantics=apply_semantics,
                             include_r10=include_r10)


def loader_r9():
    from . import loader
    return loader.r9_decks()


if __name__ == "__main__":
    r, p = run()
    print(json.dumps({
        "path": str(p), "elapsed": r["elapsed_sec"],
        "pareto": r["pareto_front"],
        "decks": {n: {"full": s["metrics"]["full_cov_prob"],
                      "union": s["metrics"]["union_cov_prob"],
                      "random1": s["metrics"]["hand_loss_k1_random_prob"],
                      "hash": s["deck_hash"]}
                  for n, s in r["candidates"].items()}}))
