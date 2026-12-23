"""R10 tactic-DB self-reinforcement bias audit and bias-resistant exploration."""
import csv
import json
import time
from collections import Counter
from pathlib import Path

from ..r9 import deck_config
from . import loader, routes as R, selfbias_parts as SP

OUT = Path(__file__).resolve().parent.parent / "r10_results" / "selfbias"
REOPT = Path(__file__).resolve().parent.parent / "r10_results" / "reoptimize" / "decks.json"
R10_MATRIX = Path(__file__).resolve().parent.parent / "r10_results" / "discovery" / "matrix_r10.json"
R9_MATRIX = Path(__file__).resolve().parent.parent / "r9_results" / "r9_starters" / "matrix.json"


def _load_matrices():
    rows = []
    if R9_MATRIX.exists():
        m = json.loads(R9_MATRIX.read_text(encoding="utf-8"))
        for r in m.get("rows", ()) + m.get("natural_rows", ()):
            rows.append({"source": "r9", **r})
    if R10_MATRIX.exists():
        m = json.loads(R10_MATRIX.read_text(encoding="utf-8"))
        for r in m.get("rows", ()) + m.get("natural_rows", ()):
            rows.append({"source": "r10", **r})
    return rows


def _route_usage(routes, codes):
    out = {int(c): Counter() for c in codes}
    for r in routes:
        req = set(int(k) for k in (r.get("hand_min") or {}))
        req |= set(int(k) for k in (r.get("deck_min") or {}))
        req |= set(int(k) for k in (r.get("extra_min") or {}))
        actual = {int(g.get("actual_code")) for g in (r.get("generic") or [])
                  if g.get("actual_code")}
        elig = {int(x) for g in (r.get("generic") or ())
                for x in g.get("eligible", ())}
        actors, mats = set(), set()
        for src in r.get("sources", ()):
            tac = src.get("tactic") or {}
            for st in tac.get("symbolic_actions") or ():
                if st.get("actor") is not None:
                    actors.add(int(st["actor"]))
                if st.get("op") in ("synchro", "xyz", "link", "fusion"):
                    for k in ("materials", "tuner", "non_tuner", "tributes"):
                        v = st.get(k)
                        if isinstance(v, (list, tuple)):
                            mats |= {int(x) for x in v if x is not None}
                        elif v is not None:
                            mats.add(int(v))
        for c in codes:
            c = int(c)
            if c in req:
                out[c]["required_routes"] += 1
            if c in actual:
                out[c]["actual_cost_routes"] += 1
            if c in elig:
                out[c]["generic_eligible_routes"] += 1
            if c in actors:
                out[c]["actor_routes"] += 1
            if c in mats:
                out[c]["material_routes"] += 1
    return out


def _exploration_table(rows, routes, variable_codes):
    usage = _route_usage(routes, variable_codes)
    out = {}
    for c in variable_codes:
        c = int(c)
        att = [r for r in rows if c in [int(x) for x in
                                        (r.get("config_hand_cards") or
                                         r.get("hand") or ())]]
        ver = [r for r in att if r.get("engine_verified")]
        tids = {r["tactic"].get("tactic_id") for r in ver
                if r.get("tactic")}
        goals = sorted({r.get("goal_name") for r in ver})
        sts = Counter(r.get("status") for r in att)
        u = usage[c]
        if u["required_routes"] or u["actor_routes"]:
            cls = "combo_piece_or_starter"
        elif u["actual_cost_routes"] or u["generic_eligible_routes"]:
            cls = "generic_cost_or_material_only"
        elif att:
            cls = "no_verified_route_observed"
        else:
            cls = "insufficient_exploration"
        out[str(c)] = {
            "code": c, "attempts": len(att),
            "verified_rows": len(ver), "unique_tactics": len(tids),
            "verified_goals": goals,
            "status_counts": {str(k): v for k, v in sts.items() if k},
            "route_usage": {k: int(u.get(k, 0)) for k in (
                "required_routes", "actual_cost_routes",
                "generic_eligible_routes", "actor_routes",
                "material_routes")},
            "exploration_class": cls,
            "under_explored": len(att) < 10,
            "no_usable_tactic_observed": not (
                u["required_routes"] or u["actor_routes"] or
                u["generic_eligible_routes"] or ver),
        }
    return out


def run(out_dir=None):
    out_dir = Path(out_dir or OUT)
    out_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    world = loader.load_world(apply_semantics=True, include_r10=True)
    part = deck_config.partition()
    rows = _load_matrices()
    table = _exploration_table(rows, world["routes"],
                               part["variable_codes"])
    reopt = json.loads(REOPT.read_text(encoding="utf-8")) if REOPT.exists() else {}
    cands = reopt.get("candidates", {})
    decks = SP.research_decks(part)
    research_rows, new_routes = SP.research_search(
        decks, world["extra"],
        {"full": R.FULL, "hana": R.HANA})
    existing = {R.route_signature(r) for r in world["routes"]}
    novel = [x for x in new_routes
             if x["embeddable"].get("ok") and
             R.route_signature(x["route"]) not in existing]
    rejected = [x for x in new_routes
                if not x["embeddable"].get("ok")]
    qs = SP.questions(world, table)
    per_card = []
    for c, rec in table.items():
        pc = cands.get("program_r9", {}).get("main_counts", {}).get(c, 0)
        ce = cands.get("expanded_full", {}).get("main_counts", {}).get(c, 0)
        per_card.append({**rec, "r9_program_copies": int(pc),
                         "r10_expanded_copies": int(ce)})
    out = {
        "schema": "r10_selfbias_v1",
        "variable_codes": [int(x) for x in part["variable_codes"]],
        "exploration_table": table,
        "per_card": per_card,
        "research_decks": {k: {"main_counts": {str(a): int(b) for a, b in
                                               sorted(v.items())},
                               "main_size": sum(v.values())}
                           for k, v in decks.items()},
        "research_rows": research_rows,
        "embeddable_new_routes": [
            {"deck": x["deck"], "seed": x["seed"], "goal": x["goal"],
             "signature": str(R.route_signature(x["route"])),
             "hand_min": x["route"].get("hand_min"),
             "deck_min": x["route"].get("deck_min"),
             "extra_min": x["route"].get("extra_min"),
             "generic": x["route"].get("generic"),
             "states": x["route"].get("states"),
             "embeddable": x["embeddable"],
             "novel": x in novel} for x in new_routes],
        "novel_signature_count": len(novel),
        "rejected_new_route_count": len(rejected),
        "reachability_questions": qs,
        "historical_r9_routes_retained": True,
        "route_count_r10": len(world["routes"]),
        "elapsed_sec": round(time.perf_counter() - t0, 3),
    }
    path = out_dir / "selfbias.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                    encoding="utf-8")
    (out_dir / "reachability_questions.json").write_text(
        json.dumps(qs, ensure_ascii=False, indent=1), encoding="utf-8")
    fields = ["code", "attempts", "verified_rows", "unique_tactics",
              "exploration_class", "under_explored",
              "r9_program_copies", "r10_expanded_copies"]
    with (out_dir / "exploration_status.csv").open("w", encoding="utf-8",
                                                   newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(per_card)
    return out, path


if __name__ == "__main__":
    r, p = run()
    print(json.dumps({"path": str(p), "elapsed": r["elapsed_sec"],
                      "questions": len(r["reachability_questions"])}))
