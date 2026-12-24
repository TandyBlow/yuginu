"""Suite sections: lethal solver, interference and next-turn threat demos."""
import json
import os

from . import decks, deck_ops
from .battle_cases import make_spec, card
from .battle_helpers import (BE, HONEST, LA_JINN, SPEAR_DRAGON, HAYABUSA,
                             BURN_800, COMPULSORY, NEGATE_ATTACK, turn2)
from .interference import analyze_interference
from .lethal import find_lethal
from .threat import analyze_next_turn_threat

NAMED_THREAT_CARDS = (87804365, 88021907, 17946349, 39138610, 68934651,
                      84815190, 50954680)


def _save(out_dir, name, data):
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, name), "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1, default=str)


def run_solver(out_dir):
    cases = {}
    def add(name, spec, player=1, budget=40, prefix=None):
        cases[name] = {"spec": spec, "player": player, "budget": budget,
                       "prefix": prefix}
    sp = make_spec(mzone=[card(BE, 1, i) for i in range(3)])
    add("three_be_lethal", sp, prefix=turn2(sp), budget=20)
    sp2 = make_spec(mzone=[card(BE, 1, i) for i in range(2)])
    add("two_be_no_lethal", sp2, prefix=turn2(sp2), budget=60)
    spd = make_spec(mzone=[card(BE)])
    add("one_be_budget1", spd, prefix=turn2(spd), budget=1)
    sph = make_spec(hand=[HONEST], mzone=[card(BE)],
                    opp_mzone=[card(BE)], opp_lp=3000)
    add("honest_damage_step_lethal", sph, prefix=turn2(sph), budget=20)
    spp = make_spec(mzone=[card(SPEAR_DRAGON)],
                    opp_mzone=[card(LA_JINN, 4, 0)], opp_lp=900)
    add("piercing_lethal", spp, prefix=turn2(spp), budget=20)
    spm = make_spec(mzone=[card(HAYABUSA)], opp_lp=2000)
    add("multiple_attacks_lethal", spm, prefix=turn2(spm), budget=20)
    spb = make_spec(self_player=0, hand=[BURN_800], opp_lp=500)
    add("effect_damage_lethal", spb, player=0, budget=20)
    real_spec, meta = decks.build_initial_state(
        deck_ops.find_key("原神.ydk"), deck_ops.find_key("耀圣.ydk"),
        seed=7, self_player=0)
    add("real_40_card_initial_state", real_spec, player=0, budget=3)
    results = {}
    for name, cfg in cases.items():
        res = find_lethal({"spec": cfg["spec"], "prefix": cfg["prefix"] or []},
                          player=cfg["player"], search_budget=cfg["budget"],
                          information_mode="public_info")
        results[name] = {
            "status": res["status"], "lethal": res.get("lethal"),
            "search": res.get("search"), "player": cfg["player"],
            "budget": cfg["budget"],
            "conditions": {k: res.get("conditions", {}).get(k) for k in (
                "opponent_mode", "opponent_policy", "information_mode",
                "exhaustive", "completeness_basis", "unsupported", "error")},
            "replay_ok": (res.get("replay_check") or {}).get("ok"),
            "route": res.get("route"),
            "route_zh": res.get("route_zh"),
        }
    out = {
        "schema": "r16_solver_demos_v1",
        "real_state_note": "real_40_card_initial_state uses the actual "
                           "shuffled 40-card opening state; it is separate "
                           "from synthetic field demos",
        "real_state_expected_opening": meta["expected_self_opening"],
        "cases": results,
    }
    _save(out_dir, "solver_demos.json", out)
    return {k: {"status": v["status"],
                "expansions": (v["search"] or {}).get("decision_expansions")}
            for k, v in results.items()}


def run_interference(out_dir):
    s1 = make_spec(mzone=[card(BE)], opp_lp=3000,
                   opp_szone=[card(COMPULSORY, 0x0A, 0)])
    p1 = turn2(s1)
    r1 = analyze_interference(
        {"spec": s1, "prefix": p1}, player=1, budgets=(1, 2, 3),
        fixed_policies=("activate",), search_budget=50, replan_budget=20,
        enumerate_all=True, information_mode="public_info")
    s2 = make_spec(mzone=[card(BE, 1, i) for i in range(3)], opp_lp=6000,
                   opp_szone=[card(COMPULSORY, 0x0A, 0)])
    p2 = turn2(s2)
    r2 = analyze_interference(
        {"spec": s2, "prefix": p2}, player=1, budgets=(1, 2),
        fixed_policies=("activate",), search_budget=80, replan_budget=20,
        information_mode="public_info")
    out = {
        "schema": "r16_interference_v1",
        "no_robust_route_case": {
            "setup": "1 Blue-Eyes vs LP3000 with opponent set Compulsory "
                     "Evacuation Device",
            "result": r1},
        "robust_route_case": {
            "setup": "3 Blue-Eyes vs LP6000 with opponent set Compulsory "
                     "Evacuation Device",
            "result": r2},
    }
    _save(out_dir, "interference.json", out)
    def brief(r):
        return {
            "modes": {k: {"status": v.get("status"),
                          "expansions": (v.get("search") or {}).get(
                              "decision_expansions"),
                          "exhaustive": v.get("exhaustive")}
                      for k, v in r["modes"].items()},
            "replan_found": r["replan_single"].get("found_count"),
            "replan_cases": r["replan_single"].get("case_count"),
            "distinctions": r["distinctions"]}
    return {"no_robust": brief(r1), "robust": brief(r2)}


def run_threat(out_dir):
    base = dict(self_player=0, lp=3000, opp_mzone=[card(BE)], opp_lp=8000)
    no_def = analyze_next_turn_threat(
        make_spec(**base), defender=0, budgets=(1,),
        fixed_policies=("activate",), search_budget=40, replan_budget=20,
        information_mode="public_info")
    with_neg = analyze_next_turn_threat(
        make_spec(szone=[card(NEGATE_ATTACK, 0x0A, 0)], **base),
        defender=0, budgets=(1,), fixed_policies=("activate",),
        search_budget=40, replan_budget=20, information_mode="public_info")
    named = [{"code": c, "name": decks.card_name(c),
              "script": decks.script_flags(c)}
             for c in NAMED_THREAT_CARDS]
    out = {
        "schema": "r16_threat_v1",
        "no_defense_case": no_def,
        "defender_negate_attack_case": with_neg,
        "named_cards_script_check": named,
        "named_archetype_limitation": "Zhanji/Yaosheng end boards (超阶乘/"
            "拉普拉斯/径武/协心代码语者/暗流体, 鲜花女男爵/水晶翼) are not "
            "constructed by this round's combo search; threat results use "
            "real Negate Attack and Compulsory Evacuation Device only. "
            "Preset end boards would be human-set initial states and are "
            "not claimed as full real-hand routes.",
    }
    _save(out_dir, "threat.json", out)
    def brief(r):
        return {
            "status": r.get("status"),
            "modes": {k: {"status": v.get("status"),
                          "expansions": (v.get("search") or {}).get(
                              "decision_expansions")}
                      for k, v in r.get("modes", {}).items()},
            "stopping_count": len(r.get("answers", {}).get(
                "stopping_interferences", [])),
            "answers": {k: v for k, v in r.get("answers", {}).items()
                        if k != "stopping_interferences"},
        }
    return {"no_defense": brief(no_def), "negate_attack": brief(with_neg)}
