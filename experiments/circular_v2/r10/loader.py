"""Load corrected R10 world: facts, routes, target goals, decks."""
import json
from collections import Counter
from pathlib import Path

from ..r8 import core
from ..r9 import constraints, deck_config, library
from . import routes as routes_lib, semantics_r10

R9_OPT = core.R8_DIR.parent / "r9_results" / "deck_optimization" / "optimization.json"


def load_opt():
    return json.loads(R9_OPT.read_text(encoding="utf-8"))


def load_world(apply_semantics=True, include_r10=False):
    if apply_semantics:
        semantics_r10.apply()
    src, base_spec, facts = library.load_facts()
    matrix = routes_lib.load_matrix()
    extra_mats = []
    if include_r10:
        m10 = routes_lib.load_r10_matrix()
        if m10:
            extra_mats.append(m10)
    tactics = routes_lib.tactics_from_matrix(
        matrix=matrix, extra_matrices=extra_mats)
    route_list = routes_lib.build_routes(tactics, base_spec, facts)
    src.close()
    goals = routes_lib.target_goals(matrix, include_user=True)
    pool = constraints._pool_codes(base_spec)
    cand = core.load_r6_deck(core.ELF_CAND)
    orig = core.load_r6_deck(core.ELF_ORIG)
    return {
        "base_spec": base_spec, "facts": facts, "matrix": matrix,
        "tactics": tactics, "routes": route_list, "goals": goals,
        "pool": pool,
        "extra": [int(x) for x in cand["extra"]],
        "original_extra": [int(x) for x in orig["extra"]],
        "candidate_main": Counter(int(x) for x in cand["main"]),
        "original_main": Counter(int(x) for x in orig["main"]),
    }


def r9_decks():
    opt = load_opt()
    program = {int(k): int(v) for k, v in opt["program_deck_counts"].items()}
    original = {int(k): int(v) for k, v in opt["original_variable_counts"].items()}
    original.update({int(k): int(v) for k, v in opt["fixed_counts"].items()})
    return {
        "program_r9": program,
        "original": {k: v for k, v in sorted(original.items()) if v > 0},
        "program_variable": {int(k): int(v) for k, v in
                             opt["program_variable_counts"].items()},
        "original_variable": {int(k): int(v) for k, v in
                              opt["original_variable_counts"].items()},
        "fixed_counts": {int(k): int(v) for k, v in opt["fixed_counts"].items()},
        "variable_codes": [int(x) for x in opt["variable_codes"]],
        "extra": [int(x) for x in opt["extra_deck"]],
    }


def route_stats(world, extra=None):
    out = {}
    for name, goal in world["goals"].items():
        rs = routes_lib.routes_for_goal(
            world["routes"], goal,
            extra_codes=extra if extra is not None else world["extra"])
        out[name] = len(rs)
    return out


def invalid_routes(world, extra=None):
    return routes_lib.validate_routes(
        world["routes"], world["pool"],
        extra_counts=Counter(extra if extra is not None else world["extra"]))


def partition():
    return deck_config.partition()
