"""Build route-constraint libraries from recorded R9 tactic rows."""
import json
from collections import defaultdict

from ..r8 import core
from ..r8.semantics import SemanticSource
from . import constraints, patches, specs


def full_deck_spec(deck_name=core.ELF_CAND, seed=7):
    return specs.natural_spec(deck_name, seed)


def load_facts(mode="raw_lua_only", deck_name=core.ELF_CAND):
    src = SemanticSource(mode)
    spec = full_deck_spec(deck_name)
    facts = src.load_all(core.semantic_scope(spec))
    patches.enrich_facts(src, facts)
    return src, spec, facts


def routes_from_matrix(matrix_path=None, include_status=("engine_verified",)):
    matrix_path = matrix_path or (
        core.R8_DIR.parent / "r9_results" / "r9_starters" / "matrix.json")
    data = json.loads(open(matrix_path, encoding="utf-8").read())
    src, base_spec, facts = load_facts()
    routes_by_goal = defaultdict(list)
    seen = set()
    for r in data.get("rows", ()) + data.get("natural_rows", ()):
        if r.get("status") not in include_status:
            continue
        tac = r.get("tactic")
        if not tac:
            continue
        route = constraints.route_from_tactic(tac, base_spec, facts)
        key = (json.dumps(route["goal"], sort_keys=True),
               json.dumps({k: route[k] for k in
                           ("hand_min", "deck_min", "generic")},
                          sort_keys=True, default=str))
        if key in seen:
            continue
        seen.add(key)
        route["goal_name"] = r.get("goal_name")
        route["source_config"] = r.get("config")
        route["source_starter"] = r.get("config_starter")
        route["source_hand"] = r.get("config_hand_cards")
        route["source_goal_name"] = r.get("goal_name")
        route["source_natural"] = r.get("natural_seed") is not None
        route["runtime_required"] = tac.get("runtime_required") or []
        routes_by_goal[r.get("goal_name")].append(route)
    src.close()
    return routes_by_goal, base_spec, facts


def select_distinct_routes(routes, max_routes=6):
    """First route per distinct hand_min set, in discovery order."""
    out = []
    seen = set()
    for r in routes:
        key = json.dumps(r.get("hand_min") or {}, sort_keys=True)
        if key in seen:
            continue
        seen.add(key)
        out.append(r)
        if len(out) >= max_routes:
            break
    return out


def summarize_routes(routes_by_goal):
    out = {}
    for gname, routes in sorted(routes_by_goal.items()):
        out[gname] = {
            "route_count": len(routes),
            "routes": [{
                "route_id": r["route_id"],
                "source_config": r.get("source_config"),
                "source_starter": r.get("source_starter"),
                "source_hand": r.get("source_hand"),
                "hand_min": r["hand_min"],
                "deck_min": r["deck_min"],
                "extra_min": r["extra_min"],
                "generic_count": len(r["generic"]),
                "runtime": r.get("runtime_required"),
            } for r in routes],
        }
    return out
