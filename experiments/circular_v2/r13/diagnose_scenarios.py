"""Directed scenario steps and A-E classifications for R13."""


def build_scenarios(frozen_ov, g1, g2, g3, picked1, picked3, h1, h3_ice, ice_best, ice_force_e1, dl_best, short):
    def shp1():
        return [{k: p.get(k) for k in ("rank_index", "status", "provider_card", "provider_effect", "transform_card", "transform_effect", "unverified")} for p in picked1]

    def shp3():
        return [{k: p.get(k) for k in ("rank_index", "status", "provider_card", "provider_effect", "transform_card", "transform_effect", "unverified", "rank_key")} for p in picked3]

    s1 = {
        "target_effect": "e1",
        "engine_verified": "r12_results/engine_verification.json S1_E1_shenzhi 8/8",
        "steps": [
            {"step": 1, "actor": "our", "action": "normal summon 巨盾守卫者 65240384", "role": "creates EVENT_SUMMON window", "goal": "base normal_summon + EVENT_SUMMON:any"},
            {"step": 2, "actor": "opponent", "card_id": 41420027, "effect_id": "e1", "provision": "capability negate_summon mode=summon + event EVENT_SUMMON_NEGATED actor=self", "requirements": ["EVENT_SUMMON any", "cost pay_lp", "self_location SZONE", "trap_ready prior_turn"], "frozen_candidates": frozen_ov["candidate_known_cards"].get("41420027"), "frozen_route_hits": frozen_ov["route_known_card_hits"].get("41420027")},
            {"step": 3, "actor": "our", "card_id": 36458063, "effect_id": "e1", "provision": "op destroy + EVENT_DESTROY", "requirements": ["EVENT_SUMMON_NEGATED opponent", "opponent hand/field card exists", "self_location SZONE", "trap_ready prior_turn"]},
        ],
        "instrumentation": {"goal_key": g1.get("goal_key"), "n_uniq": g1.get("n_uniq_before_truncation"), "n_kept": g1.get("n_kept_after_max_options"), "n_dropped": g1.get("n_dropped_max_options"), "per_goal": g1.get("per_goal"), "n_opts_passed_pick": g1.get("n_opts_passed_pick"), "picked": shp1(), "shenzhi_best_rank": short(min(h1, key=lambda h: h["rank_index"])) if h1 else None, "shenzhi_hits_total": len(h1), "shenzhi_hits_kept": len([h for h in h1 if h.get("kept")])},
        "classification": {"categories": ["B", "C", "E"], "A": False, "B": "event goal 433 uniq -> 24 kept (409 dropped); per=3 _pick_options keeps 3 of 17 satisfied; 神之宣告 option not selected", "C": "ranking places 神之宣告 below picked direct providers; nested trap_ready provider adds unverified_predicate notes", "D": False, "E": True, "evidence": {"shenzhi_candidate_satisfied": True, "shenzhi_best_rank": short(min(h1, key=lambda h: h["rank_index"])) if h1 else None, "picked_event_providers": shp1()}},
    }
    s2 = {
        "target_effect": "e3",
        "engine_verified": "r12_results/engine_verification.json S2_E4_force_swap_ice 10/10",
        "steps": [
            {"step": 1, "actor": "our", "card_id": 31036355, "effect_id": "e1", "action": "activate 强制转移", "provision": "op control_swap (target {} empty)", "requirements": ["EVENT_FREE_CHAIN any", "exists self MZONE IsAbleToChangeControler", "exists opponent MZONE IsAbleToChangeControler", "self_location SZONE"]},
            {"step": 2, "actor": "our", "card_id": 14087893, "effect_id": "e1", "action": "activate 月之书 target opponent-side 青冰白夜龙", "provision": "op change_position target owner=target filter=any (no binding to 青冰)", "requirements": ["EVENT_FREE_CHAIN any", "self/opp MZONE face-up exists", "self_location SZONE"]},
            {"step": 3, "actor": "opponent", "card_id": 79473793, "effect_id": "e1", "action": "青冰白夜龙 negates 月之书", "provision": "capability negate_activation + event EVENT_CHAIN_NEGATED actor=self", "requirements": ["EVENT_CHAINING any", "chain_info CHAININFO_TARGET_CARDS (unverified predicate)", "event_reason reason_types EFFECT_TYPE_ACTIVATE (skipped)", "self_location MZONE"], "frozen_candidates": frozen_ov["candidate_known_cards"].get("79473793"), "frozen_route_hits": frozen_ov["route_known_card_hits"].get("79473793")},
            {"step": 4, "actor": "our", "card_id": 36458063, "effect_id": "e3", "provision": "op destroy + EVENT_DESTROY", "requirements": ["EVENT_CHAIN_NEGATED opponent", "opponent hand/field exists", "self_location SZONE", "trap_ready prior_turn"]},
        ],
        "instrumentation": {"goal_key": g3.get("goal_key"), "n_uniq": g3.get("n_uniq_before_truncation"), "n_kept": g3.get("n_kept_after_max_options"), "n_dropped": g3.get("n_dropped_max_options"), "per_goal": g3.get("per_goal"), "n_opts_passed_pick": g3.get("n_opts_passed_pick"), "picked": shp3(), "ice_best_rank": short(ice_best), "ice_force_e1_rank": short(ice_force_e1), "ice_hits_total": len(h3_ice), "47297616_best_rank": short(dl_best), "ice_transformed_provider_via_force_in_frozen_candidates": frozen_ov["ice_transformed_provider_via_force_satisfied"], "per_formula": "n_goals=4; while per<4 and (per+1)^4<=120 -> per=3 (4^4=256>120)", "pick_options_behavior": "_pick_options diversifies by provider card_id and returns first per distinct provider cards; 79473793 is 4th distinct provider"},
        "classification": {"categories": ["A", "B", "C", "D", "E"], "A": "target-self relation and swap partner/controller binding absent; no chain order", "B": "e3 event goal 2448 uniq -> 24 kept (2424 dropped); per=3 picks 3 distinct providers; exact 强制转移 e1 variant ranks outside top 24", "C": "chain_info unverified_predicate penalty + distinct-provider dedup puts 79473793 after top 3; best 79473793 option rank 25 kept but not picked", "D": "chain_info payload only slot CHAININFO_TARGET_CARDS (no self/target identity); event_reason dropped by dedupe_requirements", "E": "directed initial state: our 青冰/魔女 set, opponent monster, 强制转移+月之书 in hand", "evidence": {"candidate_satisfied": True, "ice_best_rank": short(ice_best), "ice_force_e1_rank": short(ice_force_e1), "dl_best_rank": short(dl_best), "picked_event_providers": shp3()}},
    }
    s5 = {
        "target_effect": "e3",
        "engine_verified": "r12_results/engine_verification.json S5_E5_temple_same_turn 6/6",
        "steps": [
            {"step": 1, "actor": "our", "card_id": 29762407, "effect_id": "e2", "action": "王家的神殿 face-up on our SZONE (initial state)", "provision": "capability trap_same_turn scope=player + property set_available", "requirements": ["self_location SZONE"]},
            {"step": 2, "actor": "our", "card_id": 36458063, "action": "set 魔女的一击 this turn (from hand)", "goal": "self_location SZONE; trap_ready satisfied by temple trap_same_turn (turns=1) instead of wait_one_turn (turns=2)"},
            {"step": 3, "actor": "our", "card_id": 14087893, "effect_id": "e1", "action": "activate 月之书 targeting opponent 青冰", "goal": "EVENT_CHAINING -> EVENT_CHAIN_NEGATED:opponent"},
            {"step": 4, "actor": "opponent", "card_id": 79473793, "effect_id": "e1", "action": "青冰白夜龙 negates 月之书", "requirements": ["EVENT_CHAINING", "chain_info", "event_reason", "self_location MZONE"]},
            {"step": 5, "actor": "our", "card_id": 36458063, "effect_id": "e3", "action": "魔女的一击 activates same turn and resolves"},
        ],
        "instrumentation": {"temple_candidate": frozen_ov["candidate_known_cards"].get("29762407"), "temple_route_hits": frozen_ov["route_known_card_hits"].get("29762407"), "temple_note": "29762407 appears in 108 routes as nested provider 29762407:e2 in route providers list; chosen top-level trap_ready providers are 21593977/30907810/31629407; temple option side=self is satisfied (hand_cards=[29762407], turns=1)", "ice_goal": short(ice_best), "ice_force_e1_rank": short(ice_force_e1), "picked_event_providers": shp3()},
        "classification": {"categories": ["A", "B", "C", "D", "E"], "A": "same-turn set/activate timing has no timestamp relation; chain order 月之书->青冰->魔女 absent; target-self binding absent", "B": "青冰 e3 provider cut by e3 event max_options/per=3 truncation; temple itself not cut", "C": "青冰 ranking/dedup excludes it from top 3 picked; temple e2 is candidate+routes nested but does not override ranking of 青冰", "D": "chain_info/event_reason predicates unverified; face-up/control/time fields missing", "E": "temple face-up and 魔女/月之书 pre-placed in hand, opponent 青冰 pre-placed on field", "evidence": {"temple_route_hits": frozen_ov["route_known_card_hits"].get("29762407"), "ice_best_rank": short(ice_best), "ice_force_e1_rank": short(ice_force_e1)}},
    }
    s3 = {
        "target_effect": "e3",
        "engine_verified": "r12_results/engine_verification.json S3_E4_darklord_counterexample 6/6 (expected_gain=false)",
        "steps": [
            {"step": 1, "actor": "our", "card_id": 12580477, "action": "activate 雷击/魔陷 to create chain"},
            {"step": 2, "actor": "opponent", "card_id": 47297616, "effect_id": "e3", "action": "光与暗之龙 negates activation (mandatory quick_forced)", "provision": "capability negate_activation + event EVENT_CHAIN_NEGATED actor=self", "requirements": ["EVENT_CHAINING any", "event_reason x2 (skipped)", "self_location MZONE"]},
            {"step": 3, "actor": "our", "card_id": 36458063, "effect_id": "e3", "action": "魔女的一击 would activate on EVENT_CHAIN_NEGATED; 光与暗之龙 also negates 魔女 activation -> no gain"},
        ],
        "instrumentation": {"darklord_route_hits_frozen": frozen_ov["route_known_card_hits"].get("47297616"), "darklord_best_rank": short(dl_best), "chosen_event_providers": frozen_ov["chosen_event_providers"].get("e3")},
        "classification": {"categories": ["A", "D", "E"], "A": "no chain/order model: same negator's forced effect not represented as applying to subsequent chain; no once-per-chain/usage consumption relation", "B": False, "C": False, "D": "event_reason predicates dropped in dedupe_requirements; no restriction/consumption semantics on EVENT_CHAIN_NEGATED provider; route generated as false positive", "E": "directed state: 光与暗之龙 on opponent field, 魔女 set, our spell in hand, opponent 2 hand cards", "evidence": {"darklord_best_rank": short(dl_best), "route_generated": True}},
    }
    return {"S1_E1_shenzhi": s1, "S2_E4_force_swap_ice": s2, "S5_E5_temple_same_turn": s5, "S3_E4_darklord_counterexample": s3}
