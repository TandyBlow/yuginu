"""Classify engine-verified full pairs against single-card reachability."""
import json
from collections import defaultdict
from pathlib import Path

from . import identity

DISC = Path(__file__).resolve().parent.parent / "r10_results" / "discovery" / "matrix_r10.json"
R9 = Path(__file__).resolve().parent.parent / "r9_results" / "r9_starters" / "matrix.json"
OUT = Path(__file__).resolve().parent.parent / "r10_results" / "synergy"
SINGLE = ("single_strict",)


def run(out_dir=None):
    out_dir = Path(out_dir or OUT)
    m = json.loads(DISC.read_text(encoding="utf-8"))
    rows = list(m.get("rows", ())) + list(m.get("natural_rows", ()))
    if R9.exists():
        m9 = json.loads(R9.read_text(encoding="utf-8"))
        rows.extend(m9.get("rows", ()))
        rows.extend(m9.get("natural_rows", ()))
    single_goals = defaultdict(set)
    for r in rows:
        if r.get("engine_verified") and r.get("config") in SINGLE:
            st = r.get("config_starter")
            if st:
                single_goals[int(st)].add(r.get("goal_name"))
    pairs = {}
    for r in rows:
        if not r.get("engine_verified"):
            continue
        if r.get("config") != "pair_matrix" or r.get("goal_name") != "full":
            continue
        hand = [int(x) for x in (r.get("config_hand_cards") or ())]
        if len(hand) != 2:
            continue
        A, B = sorted(hand)
        pairs.setdefault((A, B), {"evidence_rows": 0, "goals": set()})
        pairs[(A, B)]["evidence_rows"] += 1
        pairs[(A, B)]["goals"].add(r.get("goal_name"))
    out = []
    for (A, B), rec in sorted(pairs.items()):
        ga, gb = single_goals.get(A, set()), single_goals.get(B, set())
        a_full = "full" in ga
        b_full = "full" in gb
        if a_full and b_full:
            cls = "redundant_or_independent_full"
        elif a_full or b_full:
            cls = "one_side_full_other_support"
        elif ga or gb:
            cls = "complementary_synergy"
        else:
            cls = "no_single_route_observed"
        out.append({
            "A": A, "B": B, "A_name": identity.db_name(A),
            "B_name": identity.db_name(B),
            "single_A_goals": sorted(ga), "single_B_goals": sorted(gb),
            "pair_verified_goals": sorted(rec["goals"]),
            "evidence_rows": rec["evidence_rows"], "class": cls,
        })
    result = {"schema": "r10_pair_engine_synergy_v1",
              "pairs": out,
              "class_counts": {c: sum(1 for x in out if x["class"] == c)
                               for c in sorted({x["class"] for x in out})}}
    path = out_dir / "pair_engine_synergy.json"
    path.write_text(json.dumps(result, ensure_ascii=False, indent=1),
                    encoding="utf-8")
    return result, path


if __name__ == "__main__":
    r, p = run()
    print(json.dumps({"path": str(p), "pairs": len(r["pairs"]),
                      "classes": r["class_counts"]}))
