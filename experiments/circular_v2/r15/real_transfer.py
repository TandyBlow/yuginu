"""R15 N: honest real-Yu-Gi-Oh transfer audit (frozen evidence + smoke)."""
from . import common


def _load(path):
    return common.read_json(path) if path.exists() else None


def _zhanji(z):
    sweep = z.get("starter_copy_sweep", [])
    marg = z.get("key_card_marginals_route_coverage", [])
    return {
        "deck_path": z.get("deck_path"),
        "route_count_total": z.get("route_count_total"),
        "route_count_after_extra_filter": z.get("route_count_after_extra_filter"),
        "K": z.get("K"),
        "K_witness": z.get("K_witness"),
        "starter_copy_sweep": sweep,
        "F5_route_coverage": next(
            (r.get("F_h5") for r in sweep if r.get("copies") == 3), None),
        "key_card_marginals": marg[:8],
        "status": z.get("status"),
    }


def _yaosheng(y):
    decks = {}
    for name, d in (y.get("decks") or {}).items():
        goals = {}
        for g, gv in (d.get("goals") or {}).items():
            f5 = None
            for pt in gv.get("F_curve_h1_to_5", []):
                if pt.get("h") == 5:
                    f5 = pt.get("probability")
            goals[g] = {"F5": f5, "K": gv.get("K"),
                        "route_conds": gv.get("route_conds")}
        decks[name] = {"path": d.get("path"),
                       "legal_40_main": d.get("legal_40_main"),
                       "legal_extra_le15": d.get("legal_extra_le15"),
                       "goals": goals}
    return {"source": y.get("source"), "goals": y.get("goals"),
            "decks": decks}


def _witch(w):
    variants = {}
    for name, v in (w.get("variants") or {}).items():
        groups = v.get("groups") or {}
        variants[name] = {
            "main_size": v.get("main_size"),
            "legal_40_main": v.get("legal_40_main"),
            "max_copies": v.get("max_copies"),
            "groups": list(groups) if isinstance(groups, dict) else groups,
            "equivalent_hand": v.get("equivalent_hand_on_highest_"
                                    "coverage_ref"),
        }
    return {
        "core_cards": w.get("core_cards"),
        "activators": w.get("activators"),
        "variants": variants,
        "live_engine_verification": w.get("live_engine_verification"),
        "status": w.get("status"),
    }


def _counterfactual(c):
    out = {}
    for k, v in (c or {}).items():
        if isinstance(v, dict):
            out[k] = {
                "verified_level": v.get("verified_level"),
                "levels": v.get("levels"),
                "failure_reason": v.get("failure_reason"),
                "target_activated": v.get("target_activated"),
                "plans_found": v.get("plans_found"),
                "note": v.get("stats", {}).get("exhausted")
                if isinstance(v.get("stats"), dict) else None,
            }
        elif isinstance(v, str):
            out[k] = v
    return out


def _deck_eval_summary(d):
    if not d:
        return None
    return {
        "goal": d.get("goal"),
        "seeds": d.get("seeds"),
        "config": d.get("config"),
        "variants": {
            k: {"n": v.get("n"), "verified": v.get("verified"),
                "rate": v.get("rate"), "ci95": v.get("ci95"),
                "outcomes": v.get("outcomes")}
            for k, v in (d.get("variants") or {}).items()
        },
        "elapsed_sec": d.get("elapsed_sec"),
    }


def run(out_dir=None, verbose=True):
    out_dir = common.ensure_dir(out_dir or common.OUT_DIR)
    frozen = common.R14_RESULTS / "real_decks.json"
    r14 = _load(frozen) or {}
    r11_path = common.R14_RESULTS.parent / "r11_results" / "deck_eval" / "deck_eval.json"
    r11 = _load(r11_path)
    r13_cf = _load(common.R14_RESULTS.parent / "r13_results" /
                   "counterfactual.json")
    smoke_dir = out_dir / "real_transfer_smoke"
    smoke = _load(smoke_dir / "deck_eval.json")
    out = {
        "schema": "r15_real_transfer_v1",
        "zhanji": _zhanji(r14.get("zhanji", {})),
        "yaosheng": _yaosheng(r14.get("yaosheng", {})),
        "witch": _witch(r14.get("witch", {})),
        "r11_frozen_deck_eval": _deck_eval_summary(r11),
        "r13_counterfactual": _counterfactual(r13_cf),
        "live_smoke_r11_2seeds": _deck_eval_summary(smoke),
        "battle_interface_assessment": {
            "choice_filter_allow_battle_default":
                "False: experiments/circular_v2/choice_filter.py:56 "
                "filters attack/to_bp/to_m2 unless spec allow_battle is set",
            "r13_plan_policy_idle_behavior":
                "PlanPolicy._idle returns to_ep/to_bp for self player and "
                "does not select attacks (r13/engine_policy.py:67-75)",
            "planner_scope":
                "R13 plans/solvec and verify_plan L0-L6 check activation, "
                "resources and replay; they do not search lethal damage or "
                "next-turn opponent lethal threats.",
            "frozen_metrics":
                "F5/K/R_H/P_T_inf are route-setup/coverage metrics, not real "
                "duel win rates. Engine records verify route activation only.",
        },
        "transfer_attempts": {
            "zhanji_starter_copy_swap":
                "Frozen abstract F5 sweep 0/1/2/3 = 0.0/0.125/0.237179/0.337551; "
                "copy 3 is route-coverage optimum; no real win-rate proof exists.",
            "yaosheng_variants":
                "Frozen r11_deck_eval 12seeds: original 5/12, program_r9 10/12, "
                "expanded_full 11/12; live 2-seed smoke re-ran all 6 variants, "
                "see live_smoke_r11_2seeds (both seeds verified for all 6).",
            "witch_component_swaps":
                "r13 counterfactual A reaches L6 full replay; B L3 (activation "
                "not observed); C L1; D/E replanning found plans (D:4).",
            "same_random_paired_single_card_swap":
                "NOT achieved in real engine: no battle-outcome evaluator; "
                "paired slot coupling remains virtual-only (R15 F on MiniDuel).",
            "shared_state_reuse_real":
                "NOT achieved at real-deck scale; virtual canonical reuse "
                "proved in R15 G; real routes use planner replay/caches but not "
                "paired counterfactual state reuse.",
            "lethal_damage_and_threat_search":
                "NOT available in frozen R13/R14 engine layer; requires battle "
                "phase policy + opponent-next-turn threat model first.",
        },
        "unresolved_bottlenecks": [
            "No real duel win/loss outcome model: battle phase choices are "
            "filtered by default and PlanPolicy does not attack.",
            "No real lethal-route search or damage accounting in solvec.",
            "No opponent-next-turn lethal-threat search.",
            "Frozen route probabilities are not win probabilities; do not "
            "equate combo/setup/board with real win.",
        ],
    }
    common.write_json(out_dir / "real_transfer.json", out)
    if verbose:
        print("real_transfer: smoke=%s frozen_r11=%s" %
              (bool(smoke), bool(r11)))
    return out
