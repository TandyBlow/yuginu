"""Compile R25.2 concrete plans into structured tactics T=(G,H,D,E,C,R,A)."""
import json

from experiments.circular_v2.r251 import procedures as PR

from . import compile_sim as CS
from . import filters as FL
from . import tactic as T
from .paths import canonical_sha


def _slot_filters(ent):
    fs = list(ent["filters"])
    if "normal_summon" in ent["roles"]:
        fs.append({"normal_summonable": True})
    if "material" in ent["roles"]:
        spec = PR.procedure(int(ent["material_of"])) or {}
        if isinstance(spec.get("level"), int):
            fs.append({"level_eq": int(spec["level"])})
        if spec.get("filter"):
            fs.append(spec["filter"])
        if not isinstance(spec.get("level"), int) and not spec.get("filter"):
            fs.append({"type_groups": [{"mask": 1, "names": ["TYPE_MONSTER"],
                                        "all": False}]})
    return CS.uniq_filters(fs)


def _build_template(steps, refs, ents):
    out = []
    for step, ref in zip(steps, refs):
        s = dict(step)
        if "card" in ref:
            s["card"] = "@" + ents[ref["card"]]["slot"]
        if "costs" in ref:
            s["costs"] = [dict(c, cid="@" + ents[eid]["slot"])
                          for c, eid in zip(step.get("costs") or [], ref["costs"])]
        if "targets" in ref:
            s["targets"] = ["@" + ents[eid]["slot"] for eid in ref["targets"]]
        if "search" in ref:
            s["search"] = ["@" + ents[eid]["slot"] for eid in ref["search"]]
        if "materials" in ref:
            s["materials"] = ["@" + ents[eid]["slot"] for eid in ref["materials"]]
        out.append(s)
    return out


def compile_solution(solution, goal):
    """Return (tactic, None) or (None, reason)."""
    sim, err = CS.simulate(solution.get("steps") or [],
                           solution.get("hand_req") or {}, goal)
    if err:
        return None, err
    ents, locks, refs, xyz = sim["ents"], sim["locks"], sim["refs"], sim["xyz"]
    grant = goal.get("material_card") or goal.get("granted_by")
    grant = int(grant) if grant is not None else None
    for idx, tgt in xyz:
        applicable = [lk for lk in locks if int(lk["step"]) < idx]
        ok, bad = FL.target_allows_locks(tgt, applicable)
        if not ok:
            return None, "lock_conflict:" + json.dumps(bad, ensure_ascii=False)
    ec = 0
    for tent in ents:
        if "xyz_target" in tent["roles"]:
            tent["slot"] = "e%d" % ec
            ec += 1
    counters = {"HAND": 0, "DECK": 0}
    H, D, E = [], [], []
    for ent in ents:
        if not ent["roles"]:
            continue
        named = ("effect_source" in ent["roles"] or
                 "xyz_target" in ent["roles"] or
                 ("material" in ent["roles"] and grant is not None and
                  ent["cid"] == grant))
        org = ent["origin"]
        zone = {"hand": "HAND", "deck": "DECK",
                "extra_target": "EXTRA"}.get(org)
        if zone is None:
            return None, "unsupported_origin:" + org
        fs = _slot_filters(ent)
        if named:
            if zone == "HAND":
                sid = "h%d" % counters["HAND"]
                counters["HAND"] += 1
                H.append(T.named(sid, zone, ent["cid"]))
            elif zone == "DECK":
                sid = "d%d" % counters["DECK"]
                counters["DECK"] += 1
                D.append(T.named(sid, zone, ent["cid"]))
            else:
                sid = ent["slot"]
                E.append(T.named(sid, "EXTRA", ent["cid"]))
            ent["slot"] = sid
        else:
            if zone == "HAND":
                sid = "h%d" % counters["HAND"]
                counters["HAND"] += 1
                H.append(T.match(sid, zone, fs, role="hand_entity"))
            elif zone == "DECK":
                sid = "d%d" % counters["DECK"]
                counters["DECK"] += 1
                D.append(T.match(sid, zone, fs, role="deck_entity"))
            else:
                sid = ent["slot"]
                E.append(T.match(sid, "EXTRA", fs, role="extra_entity"))
            ent["slot"] = sid
        for sl in (H + D + E):
            if sl["slot"] == ent["slot"]:
                sl["source_cid"] = int(ent["cid"])
    template = _build_template(solution.get("steps") or [], refs, ents)
    steps_norm = solution.get("steps") or []
    normal_n = sum(1 for s in steps_norm if s.get("op") == "normal_summon")
    effs = [s.get("card") for s in steps_norm
            if s.get("op") in ("activate", "trigger")]
    assumptions = []
    if any(FL.has_assumption(s.get("filters")) for s in H + D):
        assumptions.append("ability_predicates_heuristic")
    tgt = xyz[-1][1] if xyz else None
    tactic = {
        "goal": dict(goal),
        "H": H, "D": D, "E": E, "S": {},
        "C": {"normal_summons": normal_n, "hand_slots": len(H),
              "deck_slots": len(D), "extra_slots": len(E),
              "effects": effs,
              "searches": sum(1 for s in steps_norm if s.get("search")),
              "revives": sum(1 for s in steps_norm if s.get("targets")),
              "costs": sum(len(s.get("costs") or ()) for s in steps_norm)},
        "R": {"normal_summons": normal_n,
              "locks": [{k: lk.get(k) for k in
                         ("card", "scope", "allowed_races", "allowed_types",
                          "allowed_setcards", "fn", "effect",
                          "raw")} for lk in locks],
              "grant_material": grant, "assumptions": assumptions,
              "scope": ["same_turn", "empty_initial_field_grave",
                        "empty_opponent_field_during_plan",
                        "turn1_normal_summon_available"]},
        "A": {"steps": template, "target": tgt,
              "slots": {s["slot"]: s for s in H + D + E},
              "original_steps": steps_norm,
              "original_hand_req": solution.get("hand_req") or {}},
        "sources": {"H": ["backward_derivation", "entity_trace", "lua_v2_filter"],
                    "D": ["backward_derivation", "entity_trace", "lua_v2_filter"],
                    "E": ["backward_derivation", "generic_xyz_procedure"],
                    "R": ["raw_lua", "generic_summon_rule"],
                    "A": ["r252_backward_plan", "forward_entity_simulation"]},
        "meta": {"source_plan_hash": solution.get("plan_hash"),
                 "source_hand_req": solution.get("hand_req") or {},
                 "engine_verified": False, "verified_deck": None},
    }
    tactic["id"] = canonical_sha({"cond": T.condition_key(tactic),
                                  "steps": template})[:16]
    return tactic, None


def compile_solutions(solutions, goal):
    out, errs, seen = [], [], {}
    for sol in solutions or ():
        t, err = compile_solution(sol, goal)
        if err:
            errs.append({"plan_hash": sol.get("plan_hash"), "error": err})
            continue
        key = T.condition_key(t)
        if key in seen:
            prev = out[seen[key]]
            prev["meta"]["duplicate_plans"] = prev["meta"].get(
                "duplicate_plans", 0) + 1
            if len(t["A"]["steps"]) < len(prev["A"]["steps"]):
                t["meta"]["duplicate_plans"] = prev["meta"]["duplicate_plans"]
                out[seen[key]] = t
            continue
        seen[key] = len(out)
        out.append(t)
    return out, errs
