"""Bias-resistant research decks, exploratory search, and reachability questions."""
from collections import Counter

from ..r8 import core
from ..r8.semantics import SemanticSource
from ..r9 import constraints, patches, specs, solver, tactics_db
from . import goal_model, routes as R, semantics_r10


def research_decks(part):
    var = list(part["variable_codes"])
    fixed = part["fixed_counts"]
    out = {}
    out["yushen_heavy"] = {**fixed, 10266279: 3, 70488851: 3, 25661743: 3,
                           97556336: 3, 12375297: 3, 13597785: 3,
                           59581480: 3, 56651978: 2}
    bal = {c: 2 for c in var}
    bal[var[0]] += 1
    out["balanced"] = {**fixed, **bal}
    under = {**fixed, 10266279: 3, 70488851: 3, 25661743: 3, 97556336: 3,
             12375297: 2, 13597785: 2, 59581480: 2, 56651978: 1,
             64491754: 1, 85976588: 1, 24092792: 2}
    out["under_explored_focus"] = under
    return out


def research_search(decks, extra, goals, seeds=(810001, 810002),
                    max_expansions=700, time_limit=5.0):
    semantics_r10.apply()
    src = SemanticSource("raw_lua_only")
    rows, new_routes = [], []
    for dname, main in decks.items():
        if sum(main.values()) != 40:
            continue
        for seed in seeds:
            for gname, goal in goals.items():
                sp = specs.opening_from_counts(main, extra, seed)
                scope = core.semantic_scope(sp)
                fx = src.load_all(list(scope))
                patches.enrich_facts(src, fx)
                row = solver.solve_goal(
                    sp, goal, src, fx, declared_hand=sp["hand"],
                    max_expansions=max_expansions, time_limit=time_limit)
                rec = {"research_deck": dname, "seed": seed,
                       "goal": gname,
                       "hand": sorted(int(x) for x in sp["hand"]),
                       "status": row.get("status"),
                       "engine_verified": row.get("engine_verified")}
                if row.get("engine_verified"):
                    tac = tactics_db.extract(
                        row, sp, fx, {"starter": None,
                                      "target_id": gname})
                    route = constraints.route_from_tactic(tac, sp, fx)
                    if row.get("final_summary"):
                        route["states"] = [
                            goal_model.state_from_final(row["final_summary"])]
                    emb = R.route_embeddable(
                        route, list(main), extra_counts=Counter(extra))
                    rec["embeddable"] = emb
                    new_routes.append({"deck": dname, "seed": seed,
                                       "goal": gname, "route": route,
                                       "embeddable": emb})
                rows.append(rec)
    src.close()
    return rows, new_routes


def questions(world, table):
    facts = world.get("facts") or {}
    out = []
    for c, rec in table.items():
        if not rec["no_usable_tactic_observed"] and rec["route_usage"][
                "actor_routes"] > 0:
            continue
        fact = facts.get(int(c)) or {}
        for eff in fact.get("effects") or ():
            actions = eff.get("actions") or []
            db = fact.get("db") or {}
            hints = []
            if int(db.get("type", 0)) & 0x1000000 and \
                    "place_zone" not in actions:
                hints.append("missing_pendulum_placement_from_hand")
            if "LOCATION_PZONE" in (eff.get("ranges") or []):
                hints.append("missing_pzone_trigger_or_cost_semantics")
            if "EFFECT_SPSUMMON_PROC" in (eff.get("codes") or []):
                hints.append("missing_special_summon_procedure")
            if eff.get("event") == "EVENT_TO_DECK":
                hints.append("return_to_deck_trigger")
            q = (f"Can card {c} ({db.get('name')}) using effect "
                 f"{eff.get('id')} ({eff.get('kind')}, "
                 f"event={eff.get('event')}, ranges={eff.get('ranges')}, "
                 f"actions={actions}) reach full/pair/hana/crystal from a "
                 f"legal hand?")
            out.append({
                "card": int(c), "name": db.get("name"),
                "effect_id": eff.get("id"),
                "kind": eff.get("kind"), "event": eff.get("event"),
                "ranges": eff.get("ranges"),
                "categories": eff.get("categories"),
                "actions": actions, "question": q,
                "card_exploration_class": rec["exploration_class"],
                "attempts": rec["attempts"],
                "verified_rows": rec["verified_rows"],
                "status_counts": rec["status_counts"],
                "missing_operation_hints": sorted(set(hints))})
    return out
