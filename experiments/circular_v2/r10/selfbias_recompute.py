"""Recompute candidate coverage and one build after bias-resistant new routes."""
import json
import time
from collections import Counter
from pathlib import Path

from ..r9 import deck_config, probability
from . import deck_constraints, loader, optimizer_r10, routes as R

OUT = Path(__file__).resolve().parent.parent / "r10_results" / "selfbias"
REOPT = Path(__file__).resolve().parent.parent / "r10_results" / "reoptimize" / "decks.json"


def _int_dict(d):
    return {int(k): int(v) for k, v in dict(d or {}).items() if int(v) > 0}


def _state(st):
    zones = {z: Counter(_int_dict((st.get("zones") or {}).get(z)))
             for z in ("field", "faceup_szone", "set_szone", "hand",
                       "grave", "removed", "overlays")}
    return {"zones": zones, "deck_total": st.get("deck_total"),
            "normal_used": st.get("normal_used")}


def _route_from_entry(e):
    route = {
        "hand_min": _int_dict(e.get("hand_min")),
        "deck_min": _int_dict(e.get("deck_min")),
        "extra_min": _int_dict(e.get("extra_min")),
        "generic": [
            {"step": int(g.get("step", -1)),
             "eligible": [int(x) for x in g.get("eligible", ())]}
            for g in (e.get("generic") or ())],
        "states": [_state(s) for s in (e.get("states") or ())],
    }
    return route


def run(out_dir=None, max_evals=60, max_rounds=4):
    out_dir = Path(out_dir or OUT)
    t0 = time.perf_counter()
    w = loader.load_world(apply_semantics=True, include_r10=True)
    part = deck_config.partition()
    dc = deck_constraints.DeckConstraints.from_partition(part)
    sb = json.loads((out_dir / "selfbias.json").read_text(encoding="utf-8"))
    existing = {R.route_signature(r) for r in w["routes"]}
    new_routes = []
    for e in sb.get("embeddable_new_routes", ()):
        if not e.get("novel") or not (e.get("embeddable") or {}).get("ok"):
            continue
        r = _route_from_entry(e)
        r["hand_min"] = {int(k): int(v) for k, v in r["hand_min"].items()}
        R.route_signature(r)
        if R.route_signature(r) in existing:
            continue
        r["route_id"] = "selfbias_novel_%d" % len(new_routes)
        r["tactic_id"] = r["route_id"]
        r["tactic_ids"] = [r["route_id"]]
        r["states"] = r.get("states") or []
        if R.route_embeddable(r, list(part["variable_codes"]),
                              extra_counts=Counter(w["extra"])).get("ok"):
            new_routes.append(r)
            existing.add(R.route_signature(r))
    routes0 = R.routes_for_goal(w["routes"], w["goals"]["full"],
                                extra_codes=w["extra"])
    routes1 = R.routes_for_goal(w["routes"] + new_routes, w["goals"]["full"],
                                extra_codes=w["extra"])
    reopt = json.loads(REOPT.read_text(encoding="utf-8"))
    per_deck = {}
    for name, rec in reopt["candidates"].items():
        deck = {int(k): int(v) for k, v in rec["main_counts"].items()}
        c0 = probability.coverage(routes0, deck)
        c1 = probability.coverage(routes1, deck)
        per_deck[name] = {
            "before": c0, "after": c1,
            "delta_numerator": c1["numerator"] - c0["numerator"],
            "delta_percent": round(c1["percent"] - c0["percent"], 6),
        }
    start = {int(k): int(v) for k, v in
             reopt["candidates"]["expanded_full"]["main_counts"].items()
             if int(k) in part["variable_codes"]}
    opt1 = optimizer_r10.optimize_hill_climb(
        routes1, dc, start_vc=start, max_evals=max_evals,
        max_rounds=max_rounds)
    out = {
        "schema": "r10_selfbias_recompute_v1",
        "novel_routes_added": len(new_routes),
        "novel_signatures": [str(R.route_signature(r)) for r in new_routes],
        "full_routes_before": len(routes0), "full_routes_after": len(routes1),
        "candidate_coverage": per_deck,
        "expanded_start_new_opt": {
            "score": opt1["score"], "evals": opt1["evals"],
            "rounds": len(opt1["rounds"]),
            "variable_counts": opt1["variable_counts"]},
        "elapsed_sec": round(time.perf_counter() - t0, 3),
    }
    path = out_dir / "recompute_after_new_tactics.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                    encoding="utf-8")
    return out, path


if __name__ == "__main__":
    r, p = run()
    print(json.dumps({"path": str(p), "novel": r["novel_routes_added"],
                      "delta": {k: v["delta_percent"] for k, v in
                                r["candidate_coverage"].items()}}))
