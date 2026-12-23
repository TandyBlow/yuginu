"""Shared loaders/helpers for the independent R9 math audit."""
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

from experiments.circular_v2.r8 import core
from experiments.circular_v2.r9 import constraints, probability

HERE = Path(__file__).resolve().parent
R9_RESULTS = HERE.parents[1] / "r9_results"
DENOM = math.comb(40, 5)


def load_json(name):
    return json.loads((R9_RESULTS / name).read_text(encoding="utf-8"))


def load_decks():
    opt = load_json("deck_optimization/optimization.json")
    prog = {int(k): int(v) for k, v in opt["program_deck_counts"].items()}
    prog_extra = Counter(int(x) for x in opt["extra_deck"])
    orig_raw = core.load_r6_deck(core.ELF_ORIG)
    orig = dict(Counter(int(x) for x in orig_raw["main"]))
    orig_extra = Counter(int(x) for x in orig_raw["extra"])
    return {"optimization": opt, "program": prog, "program_extra": prog_extra,
            "original": orig, "original_extra": orig_extra}


def load_matrix():
    data = load_json("r9_starters/matrix.json")
    rows = data.get("rows", ()) + data.get("natural_rows", ())
    goals = dict(data.get("goals") or {})
    for r in rows:
        if r.get("status") == "engine_verified" and \
                r.get("goal_name") in ("hana", "crystal"):
            goals.setdefault(r["goal_name"], r["goal"])
    return data, rows, goals


def szone_counts(fs):
    up, st = Counter(), Counter()
    for x in (fs or {}).get("szone") or []:
        fu = x.get("faceup")
        if fu is None:
            fu = (int(x.get("position", 0)) & 8) == 0
        (up if fu else st)[int(x["code"])] += 1
    return up, st


def summary_holds(fs, goal, require_normal=False):
    """Match stored snapshot-summary fields (accepts achieved_board/final_summary)."""
    if not fs:
        return False
    g = goal or {}
    field = Counter(int(x["code"]) for x in fs.get("field") or [])
    up, st = szone_counts(fs)
    hand_raw = fs.get("hand") if fs.get("hand") is not None \
        else fs.get("hand_codes") or []
    hand = Counter(int(x) for x in hand_raw)
    req = {
        "field": Counter(int(x) for x in g.get("field") or []),
        "faceup_szone": Counter(int(x) for x in list(g.get("faceup_szone") or [])
                                + list(g.get("faceup_backrow") or [])
                                + list(g.get("szone") or [])),
        "set_szone": Counter(int(x) for x in list(g.get("set_szone") or [])
                             + list(g.get("set") or []) + list(g.get("backrow") or [])),
        "hand": Counter(int(x) for x in g.get("hand") or []),
    }
    have = {"field": field, "faceup_szone": up, "set_szone": st, "hand": hand}
    for loc, req_c in req.items():
        for code, n in req_c.items():
            if have[loc][code] < n:
                return False
    if require_normal and not bool(fs.get("normal_used")):
        return False
    return True


def constraint_key(route):
    def norm(d):
        return json.dumps({str(int(k)): int(v) for k, v in (d or {}).items()},
                          sort_keys=True)
    return (norm(route.get("hand_min")), norm(route.get("deck_min")),
            norm(route.get("extra_min")),
            json.dumps(route.get("generic") or [], sort_keys=True, default=str))


def extra_ok(route, extra_counts):
    return all(int(extra_counts.get(int(k), 0)) >= int(n)
               for k, n in (route.get("extra_min") or {}).items())


def build_entries(facts, base_spec):
    _, rows, _goals = load_matrix()
    nd = load_json("validation/new_dependency.json")
    entries = []
    for r in rows:
        if r.get("status") != "engine_verified":
            continue
        tac = r.get("tactic")
        if not tac:
            continue
        route = constraints.route_from_tactic(tac, base_spec, facts)
        board = tac.get("achieved_board") or r.get("final_summary")
        entries.append({
            "route": route, "board": board, "row": r,
            "goal_name": r.get("goal_name"), "config": r.get("config"),
            "natural": r.get("natural_seed") is not None, "nd": False,
            "achieved_eq_final": tac.get("achieved_board") == r.get("final_summary"),
        })
    tac = nd["tactic"]
    entries.append({
        "route": nd["route"], "board": tac.get("achieved_board"), "row": None,
        "goal_name": "new_dependency", "config": "new_dependency",
        "natural": False, "nd": True, "achieved_eq_final": True,
    })
    return entries


def collect_by_goal(entries, goals, require_normal=False, include_nd=True,
                    extra=None):
    out = defaultdict(dict)
    for e in entries:
        if not include_nd and e["nd"]:
            continue
        for gname, goal in goals.items():
            if summary_holds(e["board"], goal, require_normal):
                if extra is not None and not extra_ok(e["route"], extra):
                    continue
                out[gname].setdefault(constraint_key(e["route"]), e)
    return out


def routes_of(by_goal):
    return {g: [e["route"] for e in recs.values()]
            for g, recs in by_goal.items()}


def coverage_pct(routes, deck):
    if not routes:
        return {"numerator": 0, "denominator": sum(deck.values()) and
                math.comb(sum(deck.values()), 5) or 0, "percent": 0.0}
    return probability.coverage(routes, deck)


