"""Shared configuration and result-shaping helpers for R13 experiments."""
import time

from .common import Ctx, card_name, rss_mb
from .planner import Solver
from .engine_verify import verify_plan, compact_record

SEED = 7
WITCH = 36458063
DARKLORD = 47297616
DECK = 12580477


def base_cfg(group, **over):
    cfg = {
        "group": group, "max_hand": 5, "max_turns": 3,
        "max_normal_summons_per_turn": 1, "opp_hand": 5,
        "allow_our_given": False, "allow_opp_given": False,
        "allow_opp_generic_monster": False, "allow_open": False,
        "allow_unverified": False, "max_nodes": 1000,
        "time_limit": 20.0, "max_solutions": 4, "max_providers": 60,
        "max_targeting": 12, "forbidden_cards": set(),
        "forbidden_effects": set(), "cegar_rules": (),
    }
    if group == "A":
        cfg.update(allow_open=True, allow_unverified=True,
                   allow_our_given=True, allow_opp_given=True,
                   allow_opp_generic_monster=True, max_nodes=500,
                   time_limit=12.0)
    elif group == "B":
        cfg.update(allow_our_given=True, allow_opp_given=True,
                   max_nodes=800, time_limit=15.0, max_providers=40)
    elif group == "B_our_only":
        cfg.update(allow_our_given=True, max_nodes=1200, time_limit=20.0)
    elif group == "C":
        cfg.update(allow_opp_generic_monster=True, max_nodes=1000,
                   time_limit=20.0)
    elif group == "D":
        pass
    cfg.update(over)
    return cfg


def solvec(ctx, target, cfg, effect_id=None, max_plans=6):
    t0 = time.perf_counter()
    s = Solver(ctx, cfg)
    plans = s.plan_target(target, effect_id=effect_id,
                          max_plans=max_plans)
    el = round(time.perf_counter() - t0, 3)
    stats = s.budget.stats()
    stats["wall_sec"] = el
    stats["rss_mb"] = rss_mb()
    return plans, stats


def plan_brief(plan):
    init = plan.get("initial") or {}
    return {
        "rank": plan.get("rank"),
        "target_card": plan.get("target_card"),
        "target_name": plan.get("target_name"),
        "target_effect": plan.get("target_effect"),
        "hand": [{"card": h.get("card"), "name": h.get("name")}
                 for h in init.get("hand") or ()],
        "our_mzone": init.get("our_mzone"),
        "our_szone": init.get("our_szone"),
        "opp_mzone": init.get("opp_mzone"),
        "opp_szone": init.get("opp_szone"),
        "opp_hand_count": init.get("opp_hand_count"),
        "givens": plan.get("givens"),
        "schedule": [{"turn": s.get("turn"), "op": s.get("op"),
                      "card": s.get("card"), "name": s.get("name"),
                      "effect": s.get("effect_id"),
                      "actor": s.get("actor"),
                      "target": [t.get("card") for t in s.get("target") or ()],
                      "chain": s.get("chain"),
                      "chain_pos": s.get("chain_pos"),
                      "outcomes": s.get("outcomes")}
                     for s in plan.get("schedule") or ()],
        "chain": plan.get("chain"),
        "variables": plan.get("variables"),
        "assumptions": plan.get("assumptions"),
        "unverified": plan.get("unverified"),
        "open_conditions": plan.get("open_conditions"),
        "notes": plan.get("notes"),
        "resource_estimate": plan.get("resource_estimate"),
        "budget": plan.get("budget"),
        "explanation_zh": plan.get("explanation_zh"),
    }


def verify_brief(plan, replay=False, keep_record=False, **kw):
    res = verify_plan(plan, replay=replay, keep_record=keep_record, **kw)
    v = res["verification"]
    out = {
        "verified_level": v["verified_level"],
        "level_ok": v["level_ok"],
        "levels": v["levels"],
        "failure_reason": v["failure_reason"],
        "target_activated": v["target_activated"],
        "target_negated": v["target_negated"],
        "target_offered": v["target_offered"],
        "offered_count": v["offered_count"],
        "prefix_ok": v["prefix_ok"],
        "prefix_bad": v["prefix_bad"],
        "resource_check": v["resource_check"],
        "init_counts": v["init_counts"],
        "final_counts": v["final_counts"],
        "lp": v["lp"],
        "event_kinds": v["event_kinds"],
        "replay_diff": v["replay_diff"],
    }
    if keep_record and "record" in res:
        out["record"] = compact_record(res["record"])
        out["record_policy"] = res["record"].get("policy")
        out["record_actions"] = res["record"].get("actions")
        out["record_events"] = res["record"].get("events_full")
        out["record_spec"] = res["record"].get("spec")
        out["record_final"] = res["record"].get("final")
    return out


def names(xs):
    return [{"card": c, "name": card_name(c)} for c in xs]


def open_ctx():
    return Ctx()
