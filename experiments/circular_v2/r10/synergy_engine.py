"""Real-engine verification of representative positive/negative synergy cases."""
import json
import time
from pathlib import Path

from ..r8 import core
from ..r8.semantics import SemanticSource
from ..r9 import specs, validation
from . import engine_verify as EV, loader, routes as R, semantics_r10, synergy as SYN

OUT = Path(__file__).resolve().parent.parent / "r10_results" / "synergy"
REOPT = Path(__file__).resolve().parent.parent / "r10_results" / "reoptimize" / "decks.json"


def _tactics(world):
    t = {tid: rec["tactic"] for tid, rec in world["tactics"].items()}
    for r in world["routes"]:
        t.setdefault(r.get("route_id"), r.get("tactic"))
        t.setdefault(r.get("tactic_id"), r.get("tactic"))
    return t


def _select_cases(rows, k=2):
    pos = sorted(rows, key=lambda r: r.get("I_full_cov", 0.0), reverse=True)
    neg = sorted(rows, key=lambda r: r.get("I_full_cov", 0.0))
    out = []
    seen = set()
    for label, seq in (("positive", pos), ("negative", neg)):
        n = 0
        for r in seq:
            key = (r["base"], r["A"], r["B"])
            if key in seen or abs(r.get("I_full_cov", 0.0)) < 1e-12:
                continue
            seen.add(key)
            out.append({"label": label, **r})
            n += 1
            if n >= k:
                break
    return out


def run(out_dir=None, seeds=range(850000, 850008)):
    out_dir = Path(out_dir or OUT)
    out_dir.mkdir(parents=True, exist_ok=True)
    syn = json.loads((out_dir / "synergy.json").read_text(encoding="utf-8"))
    reopt = json.loads(REOPT.read_text(encoding="utf-8"))
    bases = {n: {int(k): int(v) for k, v in c["main_counts"].items()}
             for n, c in reopt["candidates"].items()}
    cases = _select_cases(syn["rows"], k=2)
    for c in cases:
        c["ref_pair"] = list(c["ref_pair"])
    world = loader.load_world(apply_semantics=True, include_r10=True)
    semantics_r10.apply()
    src = SemanticSource("raw_lua_only")
    tactics = _tactics(world)
    facts_cache = {}
    t0 = time.perf_counter()
    out_cases = []
    for ci, c in enumerate(cases):
        base = bases[c["base"]]
        extra = world["original_extra"] if c["base"] == "original" \
            else world["extra"]
        r1, r2 = c["ref_pair"]
        A, B = int(c["A"]), int(c["B"])
        decks = {
            "00": base,
            "10": SYN._swap_one(base, A, r1),
            "01": SYN._swap_one(base, B, r2),
            "11": SYN._swap_pair(base, A, B, r1, r2),
        }
        routes = R.routes_for_goal(world["routes"], world["goals"]["full"],
                                   extra_codes=extra)
        rb = {"full": routes}
        recs = {}
        for dname, deck in decks.items():
            if deck is None:
                continue
            rr = []
            for seed in seeds:
                sp = specs.opening_from_counts(deck, extra, seed)
                key = tuple(sorted(core.semantic_scope(sp)))
                if key not in facts_cache:
                    facts_cache[key] = src.load_all(list(key))
                rec = validation.evaluate_opening(
                    sp, R.FULL, rb, tactics, src, facts_cache[key],
                    goal_name="full", max_routes=6, max_expansions=800,
                    time_limit=4.0)
                rr.append({"seed": int(seed), "math": bool(rec["math_any"]),
                           "verified": bool(rec["fixed_verified"] or
                                            rec["replan_verified"]),
                           "outcome": rec["outcome"]})
            recs[dname] = rr
        def rate(name, field):
            rr = recs.get(name) or []
            return sum(1 for x in rr if x[field]) / len(rr) if rr else 0.0
        def Iemp(field):
            v00 = rate("00", field)
            v10 = rate("10", field)
            v01 = rate("01", field)
            v11 = rate("11", field)
            return round(v11 - v10 - v01 + v00, 6), [v00, v10, v01, v11]
        i_eng, rates_eng = Iemp("verified")
        i_math, rates_math = Iemp("math")
        out_cases.append({
            "case": ci, "label": c["label"], "base": c["base"],
            "ref_pair": c["ref_pair"], "A": A, "B": B,
            "A_name": c["A_name"], "B_name": c["B_name"],
            "math_I_full": c.get("I_full_cov"), "I_math_sample": i_math,
            "rates_math": rates_math, "I_engine": i_eng,
            "rates_engine": rates_eng,
            "deck_sizes": {k: sum(v.values()) for k, v in decks.items()
                           if v is not None},
            "decks": {k: {str(a): int(b) for a, b in sorted(v.items())}
                      for k, v in decks.items() if v is not None},
            "records": recs,
        })
    result = {"schema": "r10_synergy_engine_v1",
              "seeds": [int(s) for s in seeds], "cases": out_cases,
              "elapsed_sec": round(time.perf_counter() - t0, 3)}
    src.close()
    path = out_dir / "synergy_engine.json"
    path.write_text(json.dumps(result, ensure_ascii=False, indent=1),
                    encoding="utf-8")
    return result, path


if __name__ == "__main__":
    r, p = run()
    print(json.dumps({"path": str(p), "elapsed": r["elapsed_sec"],
                      "cases": [{"label": c["label"], "I_full": c["math_I_full"],
                                 "I_engine": c["I_engine"]} for c in r["cases"]]}))
