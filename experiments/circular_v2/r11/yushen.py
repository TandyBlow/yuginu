"""R11 yushen rerun: single/pair/duplicate starts under pendulum semantics."""
import json
import time
from collections import Counter
from pathlib import Path

from ..r8 import core
from ..r8.semantics import SemanticSource
from ..r9 import specs, solver
from ..r10 import discovery, identity, routes as routes_lib, yushen_parts as YP
from . import common, semantics_r11

YUSHEN = [97556336, 25661743, 10266279, 70488851, 12375297]
OUT = common.OUT / "yushen"
DISC = common.OUT / "discovery" / "matrix_r11.json"


def _configs():
    out = list(discovery._configs())
    deck = core.load_r6_deck(core.ELF_CAND)
    counts = Counter(int(x) for x in deck["main"])
    for c in YUSHEN:
        if counts.get(c, 0) >= 2:
            out.append(("duplicate_strict", c, [c, c], True))
    return out


def _save_rec(rec, src, sp, fx, row, hand, gname, cfg, starter):
    rec = discovery._compact(row)
    rec.update({"config": cfg, "config_starter": starter,
                "config_hand_cards": list(hand), "goal_name": gname})
    if row["engine_verified"]:
        from ..r9 import tactics_db
        rec["tactic"] = tactics_db.extract(
            row, sp, fx, {"starter": starter, "target_id": gname})
    return rec


def run(out_dir=None, max_expansions=2500, time_limit=8.0):
    out_dir = Path(out_dir or OUT)
    out_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    semantics_r11.apply()
    src = SemanticSource("raw_lua_only")
    facts_cache = {}
    rows = []

    def facts_for(sp):
        key = tuple(sorted(core.semantic_scope(sp)))
        if key not in facts_cache:
            facts_cache[key] = src.load_all(list(key))
        return facts_cache[key]

    for cfg, starter, hand, singles in _configs():
        sp = specs.strict_hand_spec(core.ELF_CAND, hand, seed=7)
        goals = discovery._goals(include_single=singles)
        for gname, goal in goals.items():
            fx = facts_for(sp)
            row = solver.solve_goal(
                sp, goal, src, fx, declared_hand=sp["hand"],
                max_expansions=max_expansions, time_limit=time_limit)
            rows.append(_save_rec(row, src, sp, fx, row, hand, gname, cfg,
                                  starter))
    out = {"schema": "r11_yushen_matrix_v1", "goals": discovery._goals(True),
           "rows": rows, "max_expansions": max_expansions,
           "time_limit": time_limit,
           "elapsed_sec": round(time.perf_counter() - t0, 4)}
    path = out_dir / "matrix_r11.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                    encoding="utf-8")
    src.close()
    diag, dpath = diagnosis(out, out_dir)
    return out, diag, dpath


def diagnosis(matrix, out_dir=None):
    out_dir = Path(out_dir or OUT)
    rows = matrix["rows"]
    out = {
        "schema": "r11_yushen_diagnosis_v1",
        "statuses": YP.statuses(rows),
        "targeted_reachability": YP.targeted(rows),
        "row_count": len(rows),
        "statuses_total": dict(Counter(r["status"] for r in rows)),
        "verified": sum(1 for r in rows if r.get("engine_verified")),
        "config_statuses": {},
        "single_verified": {},
    }
    for cfg in sorted({r["config"] for r in rows}):
        rr = [r for r in rows if r["config"] == cfg]
        out["config_statuses"][cfg] = {
            "rows": len(rr),
            "statuses": dict(Counter(r["status"] for r in rr)),
            "verified": sum(1 for r in rr if r.get("engine_verified")),
        }
    for code in YUSHEN:
        rr = [r for r in rows if r["config"] == "single_strict" and
              r.get("config_starter") == code]
        out["single_verified"][str(code)] = {
            "name": identity.db_name(code),
            "goals": sorted({r["goal_name"] for r in rr
                             if r.get("engine_verified")}),
            "statuses": dict(Counter(r["status"] for r in rr)),
        }
    out["elapsed_sec"] = matrix.get("elapsed_sec")
    path = out_dir / "yushen_diagnosis_r11.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                    encoding="utf-8")
    return out, path


if __name__ == "__main__":
    res, diag, path = run()
    print(json.dumps({"path": str(path),
                      "rows": len(res["rows"]),
                      "statuses": diag["statuses_total"],
                      "verified": diag["verified"],
                      "elapsed": res["elapsed_sec"]}, ensure_ascii=False))
