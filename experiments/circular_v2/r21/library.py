"""Tactic library normalisation: every tactic carries clauses + parametric ops."""
import json
from collections import Counter

from ..r19 import coverage_match as CM
from . import paths

_CACHE = {}


def _clean_clauses(t):
    clauses = []
    for cl in t.get("clauses") or [t]:
        c = {"hand_min": {str(k): int(v) for k, v in
                          (cl.get("hand_min") or {}).items()},
             "hand_roles": cl.get("hand_roles") or [],
             "generic_costs": cl.get("generic_costs") or [],
             "deck_min": {str(k): int(v) for k, v in
                          (cl.get("deck_min") or {}).items()},
             "extra_min": {str(k): int(v) for k, v in
                           (cl.get("extra_min") or {}).items()},
             "static_false": bool(cl.get("static_false", False))}
        clauses.append(c)
    return clauses


def normalize_library(raw_tactics, plans_by_id=None):
    out = []
    for t in raw_tactics or []:
        if not t.get("ok", True):
            continue
        plan = t.get("plan") or {}
        ops = plan.get("ops")
        if not ops and plans_by_id:
            ops = (plans_by_id.get(t.get("tactic_id")) or {}).get("ops")
        route = plan.get("route") or []
        out.append({
            "tactic_id": t.get("tactic_id"),
            "case_id": t.get("case_id"),
            "ok": True,
            "clauses": _clean_clauses(t),
            "hand_min": t.get("hand_min") or {},
            "random_required": bool(t.get("random_required")),
            "ops": list(ops or []),
            "route": list(route),
            "source_route_digest": t.get("source_route_digest"),
            "self_deck": t.get("self_deck"),
            "opp_deck": t.get("opp_deck"),
            "provenance": t.get("provenance"),
            "plan_id": plan.get("plan_id") or (
                "P_" + str(t.get("tactic_id"))),
            "plan_sha256": plan.get("plan_sha256"),
        })
    return out


def load_library(path=None, name="tactics_db_final.json"):
    """Load the R20 final tactic DB plus external plans from plans_db.json."""
    p = paths.Path(path) if path else paths.R20_OUT / name
    key = str(p.resolve()) + "|" + paths.sha_file(p)
    if key in _CACHE:
        return _CACHE[key]
    doc = paths.read_json(p)
    raw = doc.get("tactics") or []
    plans_path = paths.R20_OUT / "plans_db.json"
    plans_by_id = {}
    if plans_path.exists():
        plans_by_id = {x["tactic_id"]: x for x in
                       paths.read_json(plans_path).get("plans") or []}
    lib = normalize_library(raw, plans_by_id)
    _CACHE[key] = lib
    return lib


def library_sha(lib):
    slim = [{"tactic_id": t["tactic_id"], "clauses": t["clauses"],
             "ops": t["ops"], "random_required": t["random_required"]}
            for t in lib]
    return paths.sha_obj(slim)


def match_tactics(hand_codes, deck_counts, extra_counts, library):
    hc = Counter(int(c) for c in hand_codes)
    out = []
    for t in library:
        if any(CM.hand_clause_ok(dict(cl), hc, deck_counts, extra_counts)
               for cl in (t.get("clauses") or [])):
            out.append(t)
    return out


def tactic_masses(library, deck_counts, extra_counts):
    """Exact static opening-hand coverage mass per tactic (own deck only)."""
    from ..r19 import coverage as CV
    slim = []
    for t in library:
        slim.append({"tactic_id": t["tactic_id"], "clauses": t["clauses"],
                     "hand_min": t.get("hand_min") or {},
                     "random_required": t["random_required"],
                     "extra_min": t.get("extra_min") or {}})
    r = CV.CoverageEngine(slim).evaluate(deck_counts,
                                         extra_counts=extra_counts,
                                         per_tactic=True)
    out = {}
    for tid, row in (r.get("per_tactic") or {}).items():
        out[tid] = int(row.get("numerator", 0))
    return out


def empirical_stats_from_audit(path=None):
    """Per-tactic transfer attempts/wins from the R20 audit (training set)."""
    p = path or (paths.R20_OUT / "audit_predictions.json")
    if not paths.Path(p).exists():
        return {}
    recs = paths.read_json(p).get("records") or []
    st = {}
    for r in recs:
        for tid, v in (r.get("per_tactic") or {}).items():
            row = st.setdefault(tid, {"trials": 0, "wins": 0,
                                      "repair_wins": 0})
            row["trials"] += 1
            if v.get("plan_ok"):
                row["wins"] += 1
            if (v.get("repair") or {}).get("win"):
                row["repair_wins"] += 1
    return st


def deck_counts(path):
    from ..r16 import decks
    yd = decks.parse_ydk(str(path))
    return (Counter(int(c) for c in yd["main"]),
            Counter(int(c) for c in yd["extra"]))


def write_library(lib, path):
    doc = {"n": len(lib), "library_sha": library_sha(lib), "tactics": lib}
    paths.write_json(path, doc)
    return doc
