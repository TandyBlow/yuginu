"""Build a tactic record (constraints + provenance) from a traced real route."""
import copy
import hashlib
import time

from ..r16 import decks
from . import fairness as F
from . import tactic_resources as TR
from . import tactic_trace as TT

FILLER_BY_KIND = {"monster": 1929294, "spell": 1264320, "trap": 10529441}
FALLBACK_FILLERS = [1929294, 1264320, 10529441, 756652, 32864, 549481]


def _card_kind(code):
    cd = decks.card_data(code) or {}
    t = cd.get("type", 0)
    if t & 1:
        return "monster"
    if t & 2:
        return "spell"
    return "trap"


def _pick_filler(spec, replaced_code):
    deck = set(int(c) for c in spec.get("deck", []))
    kind = _card_kind(replaced_code)
    pref = [FILLER_BY_KIND[kind]] + FALLBACK_FILLERS
    for f in pref:
        if f not in deck:
            return f
    return FALLBACK_FILLERS[0]


def _hand_positions(spec, code):
    return [i for i in range(min(6, len(spec["deck"])))
            if int(spec["deck"][i]) == int(code)]


def _replace_hand(spec, pos_by_code, filler_for_code):
    s2 = copy.deepcopy(spec)
    for code, positions in pos_by_code.items():
        fill = filler_for_code[code]
        for p in positions:
            s2["deck"][p] = fill
    return s2


def find_hand_requirements(spec, route, trace, viewer=1, corpus=None,
                           max_trials=20):
    """Counterfactual hand-card removal with type-matched inert fillers."""
    init = TR._own_hand_counts(trace.get("root_snap") or {}, viewer)
    first_own = trace.get("first_own_idx")
    if first_own is not None:
        for _step, e in (trace.get("events") or []):
            if (_step >= first_own and e.get("kind") == "draw" and
                    e.get("player") == viewer):
                for c in e.get("codes") or []:
                    init[int(c)] += 1
                break
    trials = {}
    min_spec_plan = {}
    filler_for = {}
    trials_run = [0]
    for code, h in sorted(init.items()):
        code = int(code)
        positions = _hand_positions(spec, code)
        if len(positions) < h:
            trials[str(code)] = {"error": "positions_not_found",
                                 "hand_count": h, "positions": positions}
            continue
        filler = _pick_filler(spec, code)
        filler_for[code] = filler
        res = []
        for k in range(1, h + 1):
            if trials_run[0] >= max_trials:
                break
            trials_run[0] += 1
            pos_map = {code: positions[:k]}
            s2 = _replace_hand(spec, pos_map, {code: filler})
            rr = F.semantic_replay(s2, route, viewer, corpus=corpus,
                                   flexible_hand=True)
            res.append({"removed": k, "ok": bool(rr.get("ok")),
                        "reason": rr.get("reason"),
                        "diverged_at": rr.get("diverged_at")})
        ok_ks = [x["removed"] for x in res if x["ok"]]
        removable = max(ok_ks) if ok_ks else 0
        required = h - removable
        trials[str(code)] = {
            "code": code, "name": decks.card_name(code),
            "hand_count": h, "filler": filler,
            "removal_trials": res, "max_removable": removable,
            "required_count": required}
        if removable > 0:
            min_spec_plan[code] = positions[:removable]
    # verify minimal-required hand still replays
    if min_spec_plan:
        fill_map = {c: filler_for.get(c, FALLBACK_FILLERS[0])
                    for c in min_spec_plan}
        s_min = _replace_hand(spec, min_spec_plan, fill_map)
        rr = F.semantic_replay(s_min, route, viewer, corpus=corpus,
                               flexible_hand=True)
        verify = {"ok": bool(rr.get("ok")), "reason": rr.get("reason"),
                  "removed_positions": {str(k): v
                                        for k, v in min_spec_plan.items()}}
    else:
        verify = {"ok": None, "reason": "no_removal_succeeded"}
    hand_min = {int(c): int(v["required_count"])
                for c, v in trials.items() if "required_count" in v
                and v["required_count"] > 0}
    return {"hand_min": hand_min, "trials": trials,
            "minimal_replay": verify}


def _expand_predicate(pred, deck_codes):
    """Expand inferred cost predicate over available deck codes."""
    kind = pred.get("kind")
    if kind == "any":
        return {"any": True}
    if kind == "predicate":
        p = (pred.get("predicates") or [{}])[0]
        k = p.get("kind")
        codes = []
        for c in deck_codes:
            cd = decks.card_data(c) or {}
            t = cd.get("type", 0)
            lv = cd.get("level", 0) & 0xff
            if k == "monster" and (t & 1):
                codes.append(c)
            elif k == "spell" and (t & 2):
                codes.append(c)
            elif k == "trap" and (t & 4):
                codes.append(c)
            elif k == "level_le4" and (t & 1) and lv <= 4:
                codes.append(c)
            elif k == "level_ge5" and (t & 1) and lv >= 5:
                codes.append(c)
            elif k == "attribute" and cd.get("attribute") == p.get("value"):
                codes.append(c)
            elif k == "race" and cd.get("race") == p.get("value"):
                codes.append(c)
            elif k == "level" and lv == p.get("value"):
                codes.append(c)
        return {"eligible": sorted(set(codes)), "predicate": p}
    return {"eligible": sorted(set(pred.get("eligible_observed") or [])),
            "ambiguous": True}


def build_clause(resources, hand_min, spec):
    deck_codes = sorted(set(int(c) for c in spec.get("deck", [])))
    roles = []
    cost_details = []
    for gc in resources.get("generic_costs") or []:
        pred = gc.get("predicate") or {"kind": "any"}
        exp = _expand_predicate(pred, deck_codes)
        need = int(gc.get("need", 1))
        if exp.get("any"):
            roles.append({"need": need, "any": True})
            rule = {"any": True}
        else:
            roles.append({"need": need, "eligible": exp.get("eligible", [])})
            rule = {"eligible": exp.get("eligible", []),
                    "predicate": exp.get("predicate"),
                    "ambiguous": exp.get("ambiguous", False)}
        cost_details.append({"step": gc.get("step"), "need": need,
                             "predicate": pred, "cost_rule": rule})
    clause = {
        "hand_min": {int(k): int(v) for k, v in hand_min.items() if int(v) > 0},
        "hand_roles": roles,
        "deck_min": dict(resources.get("deck_min") or {}),
        "extra_min": dict(resources.get("extra_min") or {}),
        "generic_cost_details": cost_details,
    }
    return clause


def provenance_from(resources, hand_req, trace):
    prov = []
    for code, tr in (hand_req.get("trials") or {}).items():
        if tr.get("required_count", 0) > 0:
            prov.append({"atom": "hand_min", "code": int(code),
                         "need": tr["required_count"],
                         "source": "counterfactual_hand_removal",
                         "removal_trials": tr.get("removal_trials"),
                         "root_hand_count": tr.get("hand_count")})
    for m in resources.get("deck_removals") or []:
        prov.append({"atom": "deck_min", "code": m["code"],
                     "source": f"engine_move_deck_to_{m['to']}",
                     "step": m["step"], "reason": m.get("reason")})
    for m in resources.get("extra_removals") or []:
        prov.append({"atom": "extra_min", "code": m["code"],
                     "source": "engine_move_extra_to_field",
                     "step": m["step"]})
    for gc in resources.get("generic_costs") or []:
        prov.append({"atom": "generic_cost", "step": gc["step"],
                     "need": gc["need"], "predicate": gc.get("predicate"),
                     "source": "engine_prompt_cost_selection",
                     "chosen_codes": gc.get("chosen_codes")})
    for r in resources.get("restrictions_seen") or []:
        prov.append({"atom": "restriction", "step": r["step"],
                     "source": "engine_snapshot", "value": r["restrictions"]})
    for d in resources.get("delayed_effects") or []:
        prov.append({"atom": "delayed_effect", "code": d["code"],
                     "source": "set_then_activate", "steps": [d["set_step"],
                                                              d["activate_step"]]})
    return prov


def route_digest(route):
    blob = repr([(e.get("pt"), e.get("label"), e.get("player"))
                 for e in route or []]).encode()
    return hashlib.sha1(blob).hexdigest()[:16]


def extract_tactic(spec, route, trace=None, viewer=1, corpus=None,
                   tactic_id=None, run_removal=True, source_meta=None):
    t0 = time.perf_counter()
    if trace is None:
        trace = TT.trace_route(spec, route, viewer, corpus=corpus)
    if not trace.get("ok"):
        return {"ok": False, "error": trace.get("error") or "trace_not_win",
                "trace_ok": trace.get("ok")}
    resources = TR.extract_resources(trace, spec, viewer)
    if run_removal:
        hand_req = find_hand_requirements(spec, route, trace, viewer,
                                          corpus=corpus)
        hand_min = hand_req["hand_min"]
    else:
        hand_req = {"hand_min": dict(resources.get("used_initial_hand") or {}),
                    "trials": {}, "minimal_replay": None}
        hand_min = hand_req["hand_min"]
    clause = build_clause(resources, hand_min, spec)
    tid = tactic_id or ("T_" + route_digest(route))
    tactic = {
        "tactic_id": tid, "ok": True,
        "source_route_digest": route_digest(route),
        "source_meta": dict(source_meta or {}),
        "archetype": (source_meta or {}).get("archetype"),
        "viewer": viewer,
        "hand_size": 6,
        "clauses": [clause],
        "hand_min": clause["hand_min"],
        "hand_roles": clause["hand_roles"],
        "deck_min": clause["deck_min"],
        "extra_min": clause["extra_min"],
        "random_required": bool(resources.get("random_events")),
        "provenance": provenance_from(resources, hand_req, trace),
        "hand_requirement_experiment": hand_req,
        "resources": {
            "initial_hand": resources["initial_hand"],
            "used_initial_hand": resources["used_initial_hand"],
            "unused_initial_hand": resources["unused_initial_hand"],
            "search_targets": resources["search_targets"],
            "deck_sends": resources["deck_sends"],
            "deck_special_summons": resources["deck_special_summons"],
            "deck_banishes": resources["deck_banishes"],
            "extra_removals": resources["extra_removals"],
            "grave_dependencies": resources["grave_dependencies"],
            "banish_dependencies": resources["banish_dependencies"],
            "generic_costs": resources["generic_costs"],
            "normal_summon_count": resources["normal_summon_count"],
            "hopt_effects": resources["hopt_effects"],
            "hopt_groups": resources["hopt_groups"],
            "restrictions_seen": resources["restrictions_seen"],
            "used_card_features": resources["used_card_features"],
            "placements": resources["placements"],
            "mzone_sequences": resources["mzone_sequences"],
            "link_usage": resources["link_usage"],
            "delayed_effects": resources["delayed_effects"],
            "max_chain_length": resources["max_chain_length"],
            "attack_order": resources["attack_order"],
            "damage_sources": resources["damage_sources"],
            "pay_lp": resources["pay_lp"], "recover": resources["recover"],
            "random_events": resources["random_events"],
            "opponent_root": resources["opponent_root"],
            "opponent_actions": resources["opponent_actions"],
            "opponent_chain_activations":
                resources["opponent_chain_activations"],
            "final_board": resources["final_board"],
        },
        "dependencies": {
            "operated_initial_hand": resources["used_initial_hand"],
            "unused_initial_hand": resources["unused_initial_hand"],
            "indispensable_to_order": hand_min,
            "indispensable_to_tactic": None,
            "indispensable_to_victory": None,
        },
        "plan": {
            "route": route,
            "root_prefix_len": trace.get("first_own_idx"),
            "route_len": len(route),
            "win": trace.get("win"),
        },
        "extract_sec": round(time.perf_counter() - t0, 3),
    }
    return tactic
