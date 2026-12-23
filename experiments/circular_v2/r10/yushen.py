"""Yushen underestimation diagnosis: discovery summary, reachability, semantics."""
import json
import time
from collections import Counter
from pathlib import Path

from . import identity, loader, routes as R, yushen_parts as YP

OUT = Path(__file__).resolve().parent.parent / "r10_results" / "yushen"
DISC = Path(__file__).resolve().parent.parent / "r10_results" / "discovery" / "matrix_r10.json"
REOPT = Path(__file__).resolve().parent.parent / "r10_results" / "reoptimize" / "decks.json"
YUSHEN = [97556336, 25661743, 10266279, 70488851, 12375297]
TARGETS = {"鲜花": 84815190, "水晶翼": 50954680, "红阵": 24092792,
           "电光赛道名将": 33158448, "小绿在手": 56651978}


def _all_rows(m):
    return list(m.get("rows", ())) + list(m.get("natural_rows", ()))


def _route_counts(world, extra):
    rs = R.routes_for_goal(world["routes"], world["goals"]["full"],
                           extra_codes=extra)
    out = {"total_full_routes": len(rs), "per_card": {}, "classes": Counter()}
    for code in YUSHEN + [12375297]:
        req = sum(1 for r in rs if int(code) in
                  {int(k) for k in (r.get("hand_min") or {})} |
                  {int(k) for k in (r.get("deck_min") or {})})
        cost = sum(1 for r in rs if int(code) in
                   {int(g.get("actual_code")) for g in
                    (r.get("generic") or ()) if g.get("actual_code")})
        elig = sum(1 for r in rs if any(int(code) in
                   {int(x) for x in g.get("eligible", ())}
                   for g in (r.get("generic") or ())))
        out["per_card"][str(code)] = {"required_routes": req,
                                      "actual_cost_routes": cost,
                                      "generic_eligible_routes": elig}
    yus = {97556336, 10266279, 70488851, 25661743}
    for r in rs:
        req = set(int(k) for k in (r.get("hand_min") or {}))
        req |= set(int(k) for k in (r.get("deck_min") or {}))
        req |= set(int(k) for k in (r.get("extra_min") or {}))
        actual = {int(g.get("actual_code")) for g in (r.get("generic") or ())
                  if g.get("actual_code")}
        out["classes"]["yushen_involving" if (req | actual) & yus
                         else "yaosheng_only"] += 1
    out["classes"] = dict(out["classes"])
    return out


def _facts_missing(world):
    facts = world.get("facts") or {}
    out = {}
    for code in (10266279, 70488851, 12375297, 25661743, 97556336):
        fact = facts.get(code) or {}
        db = fact.get("db") or {}
        effs = []
        for e in fact.get("effects") or ():
            effs.append({"id": e.get("id"), "kind": e.get("kind"),
                         "event": e.get("event"),
                         "ranges": e.get("ranges"),
                         "codes": e.get("codes"),
                         "categories": e.get("categories"),
                         "actions": e.get("actions"),
                         "has_cost": bool(e.get("cost"))})
        hints = []
        typ = int(db.get("type", 0) or 0)
        if typ & 0x1000000:
            hints.append("pendulum_monster_placement_from_hand_not_in_abstract_actions")
        if any("LOCATION_PZONE" in (e.get("ranges") or []) for e in effs):
            hints.append("pzone_effect_semantics_or_cost_incomplete")
        if any("EFFECT_SPSUMMON_PROC" in (e.get("codes") or []) for e in effs):
            hints.append("builtin_special_summon_procedure_not_modeled")
        out[str(code)] = {"name": identity.db_name(code),
                          "type": hex(typ), "level": db.get("level_raw"),
                          "effects": effs, "hints": hints}
    return out


def run(out_dir=None):
    out_dir = Path(out_dir or OUT)
    out_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    m = json.loads(DISC.read_text(encoding="utf-8")) if DISC.exists() else {}
    rows = _all_rows(m)
    world = loader.load_world(apply_semantics=True, include_r10=True)
    world_r9 = loader.load_world(apply_semantics=True, include_r10=False)
    # reload world r10 after world_r9 because semantic patches ok; routes unaffected
    world = loader.load_world(apply_semantics=True, include_r10=True)
    reopt = json.loads(REOPT.read_text(encoding="utf-8")) if REOPT.exists() else {}
    cands = reopt.get("candidates", {})
    decks = {n: {int(k): int(v) for k, v in c["main_counts"].items()}
             for n, c in cands.items()}
    # plan-step hand cost synergy from verified discovery rows
    cost_rows = []
    for r in rows:
        if not r.get("engine_verified"):
            continue
        for st in r.get("plan_steps") or ():
            p = st if "op" in st else (st.get("details") or
                                       st.get("params") or {})
            c = p.get("cost")
            if c in YUSHEN and p.get("op"):
                cost_rows.append({"config": r.get("config"),
                                  "hand": r.get("config_hand_cards"),
                                  "goal": r.get("goal_name"),
                                  "op": p.get("op"), "cost": c,
                                  "actor": p.get("actor"),
                                  "cost_from": p.get("cost_from")})
                break
    pair_full = []
    for r in rows:
        if r["config"] == "pair_matrix" and r["goal_name"] == "full" and \
                r.get("engine_verified"):
            pair_full.append(r.get("config_hand_cards"))
    out = {
        "schema": "r10_yushen_diagnosis_v1",
        "statuses": YP.statuses(rows),
        "targeted_reachability": YP.targeted(rows),
        "verified_pair_full": sorted({tuple(x) for x in pair_full}),
        "route_counts_r10": _route_counts(world, world["extra"]),
        "route_counts_r9_only": _route_counts(world_r9, world_r9["extra"]),
        "missing_semantics": _facts_missing(world),
        "hand_cost_synergy_rows": cost_rows[:30],
        "hand_cost_synergy_row_count": len(cost_rows),
        "copy_counts": {
            n: {str(c): int(d.get(c, 0)) for c in YUSHEN}
            for n, d in decks.items()},
        "r9_deleted_three": [10266279, 70488851, 25661743],
        "r10_discovery_counts": {
            "rows": len(m.get("rows", ())),
            "natural_rows": len(m.get("natural_rows", ())),
            "verified": sum(1 for r in rows if r.get("engine_verified")),
            "statuses": dict(Counter(r["status"] for r in rows)),
        },
        "elapsed_sec": round(time.perf_counter() - t0, 3),
    }
    path = out_dir / "yushen_diagnosis.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                    encoding="utf-8")
    return out, path


if __name__ == "__main__":
    r, p = run()
    print(json.dumps({"path": str(p),
                      "route_classes": r["route_counts_r10"]["classes"],
                      "r9_classes": r["route_counts_r9_only"]["classes"],
                      "elapsed": r["elapsed_sec"]}))
