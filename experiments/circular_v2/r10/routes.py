"""R10 route library: verified tactics, endboard states, universal goal closure."""
import json
from collections import Counter
from pathlib import Path

from ..r8 import core
from ..r9 import constraints
from . import goal_model

R9 = core.R8_DIR.parent / "r9_results"
R10_RESULTS = core.R8_DIR.parent / "r10_results"
MATRIX_PATH = R9 / "r9_starters" / "matrix.json"
NEW_DEP_PATH = R9 / "validation" / "new_dependency.json"
R10_MATRIX_PATH = R10_RESULTS / "discovery" / "matrix_r10.json"
USER_ENDBOARD = {"field": [84815190, 50954680, 33158448],
                 "faceup_szone": [24092792], "hand": [56651978]}

FULL = {"field": [84815190, 50954680], "faceup_szone": [24092792, 64491754],
        "hand": [56651978]}
FULL_NORMAL = dict(FULL, normal_used=True)
PAIR = {"field": [84815190, 50954680]}
HANA = {"field": [84815190]}
CRYSTAL = {"field": [50954680]}


def load_matrix(path=None):
    path = Path(path or MATRIX_PATH)
    if not path.exists():
        return {"rows": [], "natural_rows": [], "goals": {}}
    return json.loads(path.read_text(encoding="utf-8"))


def load_r10_matrix(path=None):
    path = Path(path or R10_MATRIX_PATH)
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def target_goals(matrix=None, include_user=False):
    matrix = matrix or load_matrix()
    out = {"pair": PAIR, "full": FULL, "full_normal": FULL_NORMAL,
           "hana": HANA, "crystal": CRYSTAL}
    for name, g in (matrix.get("goals") or {}).items():
        if name.startswith("t"):
            out[name] = {"field": list(g.get("field") or ())}
    if include_user:
        out["user_end"] = USER_ENDBOARD
    return out


def tactics_from_matrix(matrix=None, dep_path=None, extra_matrices=()):
    """Unique engine-verified tactics with final snapshot states."""
    matrices = [matrix or load_matrix()] + [m for m in extra_matrices if m]
    out = {}
    for mat in matrices:
        for row in mat.get("rows", ()) + mat.get("natural_rows", ()):
            if row.get("status") != "engine_verified":
                continue
            tac = row.get("tactic") or {}
            tid = tac.get("tactic_id")
            if not tid:
                continue
            final = row.get("final_summary")
            rec = out.get(tid)
            if rec is None:
                out[tid] = {
                    "tactic": tac, "tactic_id": tid,
                    "state": goal_model.state_from_final(final) if final else None,
                    "states": [goal_model.state_from_final(final)] if final else [],
                    "goal": row.get("goal"), "goal_name": row.get("goal_name"),
                    "source_rows": [row.get("config")],
                    "starter": row.get("config_starter"),
                    "final_summary": final,
                    "r10_discovered": mat is not matrices[0],
                }
            else:
                rec["source_rows"].append(row.get("config"))
                if final and rec["state"] is None:
                    st = goal_model.state_from_final(final)
                    rec["state"] = st
                    rec["states"].append(st)
    dep_file = Path(dep_path or NEW_DEP_PATH)
    if dep_path is not False and dep_file.exists():
        dep = json.loads(dep_file.read_text(encoding="utf-8"))
        tac = dep.get("tactic") or {}
        tid = tac.get("tactic_id")
        if tid and tid not in out:
            st = goal_model.state_from_goal(dep.get("goal"))
            out[tid] = {
                "tactic": tac, "tactic_id": tid, "state": st,
                "states": [st], "goal": dep.get("goal"),
                "goal_name": "full", "source_rows": ["targeted_replan"],
                "starter": None, "final_summary": None,
                "dependency_route": dep.get("route"),
            }
    return out


def _generic_key(generic):
    return tuple(sorted(
        (int(g.get("step", -1)), tuple(sorted(int(x) for x in g.get("eligible", ()))))
        for g in generic or ()))


def route_signature(route):
    return (tuple(sorted((int(k), int(v)) for k, v in route.get("hand_min", {}).items())),
            tuple(sorted((int(k), int(v)) for k, v in route.get("deck_min", {}).items())),
            tuple(sorted((int(k), int(v)) for k, v in route.get("extra_min", {}).items())),
            _generic_key(route.get("generic")))


def route_from_tactic(tactic, base_spec, facts):
    return constraints.route_from_tactic(tactic, base_spec, facts)


def build_routes(tactics_by_id, base_spec, facts, include_status=True):
    """Build deduped route records; duplicates merge tactic id and states."""
    out, by_sig = [], {}
    for tid, rec in tactics_by_id.items():
        tac = rec["tactic"]
        if tac.get("symbolic_actions") is None and rec.get("dependency_route"):
            route = dict(rec["dependency_route"])
        else:
            route = route_from_tactic(tac, base_spec, facts)
        sig = route_signature(route)
        states = [s for s in rec.get("states", ()) if s is not None]
        if sig in by_sig:
            cur = by_sig[sig]
            cur["tactic_ids"].append(tid)
            cur["states"].extend(states)
            cur["sources"].append(rec)
            continue
        rr = dict(route)
        rr["tactic_id"] = tid
        rr["tactic_ids"] = [tid]
        rr["states"] = states
        rr["tactic"] = tac
        rr["sources"] = [rec]
        rr["goal_name"] = rec.get("goal_name")
        rr["source_rows"] = rec.get("source_rows")
        by_sig[sig] = rr
        out.append(rr)
    return out


def route_satisfies(route, goal):
    return any(goal_model.state_satisfies(st, goal)
               for st in route.get("states", ()))


def filter_routes_for_extra(routes, extra_codes):
    ec = Counter(int(x) for x in (extra_codes or ()))
    out = []
    for r in routes:
        if all(ec.get(int(k), 0) >= int(v)
               for k, v in (r.get("extra_min") or {}).items()):
            out.append(r)
    return out


def routes_for_goal(routes, goal, extra_codes=None):
    selected = filter_routes_for_extra(routes, extra_codes) \
        if extra_codes is not None else list(routes)
    return [r for r in selected if route_satisfies(r, goal)]


from .route_embeddable import _assign_generic, validate_routes, \
    route_embeddable  # noqa: E402,F401
