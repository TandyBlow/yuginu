"""Route extraction and exact helper metrics for the 斩机 generality check."""
import glob
import json
import math
from collections import Counter
from pathlib import Path

from ..r8 import core
from ..r8.semantics import SemanticSource
from . import constraints, patches, probability, tactics_db


CARDS = {36521307: "圆武", 27182739: "西格玛", 17946349: "径武",
         87804365: "超阶乘"}


def _routes():
    src = SemanticSource("raw_lua_only")
    spec = core.starter_spec(core.MATH_ORIG, 36521307)
    facts = src.load_all(core.semantic_scope(spec))
    patches.enrich_facts(src, facts)
    out = []
    tdir = (core.R8_DIR / "r8_independent" / "math_36521307" / "targets")
    for f in sorted(tdir.glob("*.json")):
        row = json.loads(f.read_text(encoding="utf-8"))
        if row.get("outcome") != "engine_verified":
            continue
        tac = tactics_db.extract(row, spec, facts,
                                 {"source_dir": "math_36521307"})
        route = constraints.route_from_tactic(tac, spec, facts)
        route["goal_name"] = f"extra_{row['codes'][0]}"
        route["source"] = {"target_id": row["id"], "plan": row["plan"]}
        out.append(route)
    routes_path = core.R8_DIR / "r8_routes" / "routes.json"
    if routes_path.exists():
        for r in json.loads(routes_path.read_text(encoding="utf-8"))["routes"]:
            if r.get("name") != "math_set_fact" or not r.get("engine_verified"):
                continue
            row = {"plan": r["plan"], "goal": r["goal"],
                   "final_summary": r.get("final")}
            tac = tactics_db.extract(row, spec, facts,
                                     {"source_dir": "r8_routes/math_set_fact"})
            route = constraints.route_from_tactic(tac, spec, facts)
            route["goal_name"] = "set_87804365"
            route["source"] = {"route_name": r["name"], "plan": r["plan"]}
            out.append(route)
    src.close()
    return out


def _draw_prob(n, x):
    if x <= 0:
        return 0.0
    return round(1 - math.comb(n - min(x, n), 5) / math.comb(n, 5), 8)


def _available(route, extra):
    return all(int(k) in set(extra) for k in route.get("extra_min", ()))


def _conditional(routes, deck, queried):
    codes = set(queried)
    for r in routes:
        codes |= set(probability.route_hand_min(r))
        codes |= set(probability.route_deck_min(r))
    states = list(probability.enumerate_hand_states(deck, sorted(codes)))
    denom = math.comb(sum(deck.values()), 5)
    out = {c: {"in_hand": 0, "not_in_hand": 0, "in_hand_total": 0,
               "not_in_hand_total": 0} for c in queried}
    for hand, w in states:
        covered = any(probability.route_feasible(r, hand, deck) for r in routes)
        for c in queried:
            if hand.get(c, 0) > 0:
                out[c]["in_hand_total"] += w
                if covered:
                    out[c]["in_hand"] += w
            else:
                out[c]["not_in_hand_total"] += w
                if covered:
                    out[c]["not_in_hand"] += w
    for c, v in out.items():
        v["coverage_in_hand"] = round(v["in_hand"] / max(1, v["in_hand_total"]), 8)
        v["coverage_not_in_hand"] = round(
            v["not_in_hand"] / max(1, v["not_in_hand_total"]), 8)
        v["denominator"] = denom
    return out


