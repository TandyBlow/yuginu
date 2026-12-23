"""Deeper random-hand-loss-aware hill climb; updates random_loss candidate."""
import json
import time
from pathlib import Path

from ..r9 import deck_config
from . import deck_constraints, loader, metrics, optimizer_r10, reoptimize_util as RU
from . import reoptimize as RO
from . import routes as R

OUT = Path(__file__).resolve().parent.parent / "r10_results" / "reoptimize"


def run(out_dir=None, max_evals=120, max_rounds=8):
    out_dir = Path(out_dir or OUT)
    t0 = time.perf_counter()
    w = loader.load_world(apply_semantics=True, include_r10=True)
    part = deck_config.partition()
    dc = deck_constraints.DeckConstraints.from_partition(part)
    routes = R.routes_for_goal(w["routes"], w["goals"]["full"],
                               extra_codes=w["extra"])
    data = json.loads((out_dir / "decks.json").read_text(encoding="utf-8"))
    cands = data["candidates"]
    starts = [("expanded_full", {int(k): int(v) for k, v in
                                 cands["expanded_full"]["main_counts"].items()
                                 if int(k) in part["variable_codes"]})]
    if "program_r9" in cands:
        starts.append(("program_r9", {int(k): int(v) for k, v in
                                      cands["program_r9"]["main_counts"].items()
                                      if int(k) in part["variable_codes"]}))
    fn, cache = RU.hand_loss_fn(routes, "random", k=1)
    best = None
    runs = []
    for name, vc in starts:
        res = optimizer_r10.optimize_hill_climb(
            routes, dc, start_vc=vc, score_fn=fn,
            max_evals=max_evals, max_rounds=max_rounds)
        runs.append({"start": name, "score": res["score"],
                     "evals": res["evals"], "rounds": len(res["rounds"]),
                     "variable_counts": res["variable_counts"]})
        if best is None or res["primary"] > best["primary"]:
            best = res
            best["start"] = name
    best["runs"] = runs
    best["score_cache_size"] = len(cache)
    deck = {int(k): int(v) for k, v in best["deck_counts"].items()}
    ev = metrics.MetricEvaluator(w, extra_codes=w["extra"])
    m = ev.compact(deck, include_hand_loss=True, ks=(1,))
    ydk = out_dir / "random_loss.ydk"
    deck_config.write_ydk(ydk, deck, part["extra"])
    cands["random_loss"] = {
        "deck_hash": RU.deck_hash(deck), "main_size": sum(deck.values()),
        "main_counts": {str(k): int(v) for k, v in sorted(deck.items())},
        "metrics": m, "ydk": str(ydk),
    }
    data["optimization"]["random_loss"] = best
    (out_dir / "decks.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    out = {"schema": "r10_random_reopt_v1",
           "elapsed_sec": round(time.perf_counter() - t0, 3),
           "candidate": cands["random_loss"], "optimization": best}
    (out_dir / "random_loss_deep.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


if __name__ == "__main__":
    r = run()
    print(json.dumps({"elapsed": r["elapsed_sec"],
                      "score": r["optimization"]["score"],
                      "rounds": len(r["optimization"]["rounds"]),
                      "evals": r["optimization"]["evals"],
                      "random1": r["candidate"]["metrics"][
                          "hand_loss_k1_random"],
                      "counts": r["candidate"]["main_counts"]}))
