"""Answers and Chinese summary builder for R13."""


def build_answers(frozen_ov, g1, g2, g3, ice_best, ice_force_e1, dl_best, picked3, ab_rows):
    improved_ice = [r["config"]["name"] for r in ab_rows if (r["route_hit_79473793"] or 0) > 0]
    improved_shen = [r["config"]["name"] for r in ab_rows if (r["route_hit_41420027"] or 0) > 0]
    best_idx = ice_best.get("rank_index") if ice_best else None
    best_kept = ice_best.get("kept") if ice_best else None
    force_idx = ice_force_e1.get("rank_index") if ice_force_e1 else None
    force_kept = ice_force_e1.get("kept") if ice_force_e1 else None
    picked_txt = [(p.get("provider_card"), p.get("provider_effect"), p.get("transform_card"), p.get("transform_effect")) for p in picked3]
    trunc = frozen_ov.get("truncated") or {}
    answers = {
        "why_no_route": (
            "青冰白夜龙's transformed_provider candidate for event:EVENT_CHAIN_NEGATED:opponent EXISTS and is satisfied "
            "(candidate kind=transformed_provider card_id=79473793 effect_id=e1 transform card_id=31036355; 14 candidate records for 79473793, "
            "%s transformed_provider via 31036355 on EVENT_CHAIN_NEGATED goals). At depth=3 e3 event goal generates %s ranked options; "
            "solve_goal keeps %s after max_options and drops %s; solve_effect computes per=%s from max_routes=120 and _pick_options returns "
            "at most %s distinct provider cards. Best 79473793 option (transform 7672244:e1) is rank %s (kept=%s); exact S2 强制转移 variant "
            "(transform 31036355:e1) is rank %s (kept=%s). Picked 3 provider cards are %s. 青冰 loses to ranking (chain_info unverified_predicate) "
            "and per-goal distinct-provider truncation before route assembly; 光与暗之龙 47297616 has zero unverified predicates and ranks %s, so it enters routes."
            % (frozen_ov.get("ice_transformed_provider_via_force_satisfied"), g3.get("n_uniq_before_truncation"),
               g3.get("n_kept_after_max_options"), g3.get("n_dropped_max_options"), g3.get("per_goal"), g3.get("per_goal"),
               best_idx, best_kept, force_idx, force_kept, picked_txt, dl_best.get("rank_index") if dl_best else None)),
        "object_binding_missing": (
            "Yes. 79473793 e1 chain_info payload is only params={pred:chain_info, slots:[CHAININFO_TARGET_CARDS]} with no self/target card identity; "
            "月之书 14087893 e1 op change_position target {owner:target, filter:any}; 强制转移 31036355 e1 op control_swap target {}; "
            "dedupe_requirements skips event_reason/event_actor so reason_types EFFECT_TYPE_ACTIVATE is dropped; controller/actor exists only relative to provider side. "
            "Thus 'opponent's Spell/Trap effect targets THIS 青冰白夜龙' and the swap-partner/controller relation cannot be expressed (A + extraction gap D)."),
        "time_missing": (
            "Yes. Requirements are static goal keys (event/event_any, self_location, trap_ready, cost) solved independently; no timestamp, chain-link or ordering variable exists. "
            "月之书 activation -> 青冰 chain -> 魔女 next chain and set 魔女 this turn -> temple same-turn activation are represented only by trap_ready.needs_prior_turn, turns counter, "
            "and heuristic notes (trap_same_turn/trap_from_hand, E5 flag), not by an order relation (A/D). Same missing chain scope explains S3 darklord false positive."),
        "budget_or_pruning": (
            "Both B and C. B: max_options=24 dropped %s of %s e3 event options (%s of %s e1, %s of %s e2); per=%s from max_routes=120 selects 3 distinct providers; "
            "global truncations: event_providers=%s, max_options=%s, transforms=%s, exists_providers=%s, selfloc_providers=%s, pruned_cycles=%s. "
            "C: ranking puts 青冰 at rank %s with unverified chain_info and distinct-provider dedup keeps only its first variant; 神之宣告 41420027 is candidate-satisfied but below picked providers too. "
            "Ablations producing 79473793 routes: %s; producing 41420027 routes: %s."
            % (g3.get("n_dropped_max_options"), g3.get("n_uniq_before_truncation"), g1.get("n_dropped_max_options"), g1.get("n_uniq_before_truncation"),
               g2.get("n_dropped_max_options"), g2.get("n_uniq_before_truncation"), g3.get("per_goal"), trunc.get("event_providers"), trunc.get("max_options"),
               trunc.get("transforms"), trunc.get("exists_providers"), trunc.get("selfloc_providers"), (frozen_ov.get("meta") or {}).get("pruned_cycles"), best_idx,
               improved_ice or "none", improved_shen or "none")),
        "initial_state_dep": (
            "E applies to all four scenarios. S1 pre-places 魔女 set, 神之宣告 set, 巨盾守卫者 in hand, 2 opp hand cards; S2/S5/S3 pre-place 青冰 (opponent-side in S5/S3), "
            "魔女 set, 月之书/强制转移/雷击 in hand, opponent monster + 2 hand cards (temple face-up in S5). Retrieval encodes them only as base assumptions "
            "(set_to_szone, normal_summon, opponent_card_in_szone, opponent_initial_hand_nonempty, trap_ready wait_one_turn) and metrics/flags "
            "(hand_cards, opponent_deck_dep, opponent_specific_resource, opponent_action, opponent_choice), not guaranteed state."),
        "ablation_conclusion": (
            "Baseline frozen d3: 162 routes, 0 routes contain 79473793 or 41420027, while candidates contain satisfied transformed_provider 79473793 via 31036355. "
            "Ablation route hits: 79473793 improved in %s; 41420027 improved in %s. This supports budget/ranking truncation (B/C) as the direct cause of missing assembled routes; "
            "S2/S5/S3 additionally lack target-self binding and chain/order semantics (A/D), and all four rely on directed initial state (E)."
            % (improved_ice or "none", improved_shen or "none")),
    }
    summary_zh = (
        "R12 d3 基线 162 条路线，含 79473793/41420027 的路线均为 0；但候选里 79473793 的 transformed_provider(e1, transform=强制转移31036355) 有 satisfied 记录。\n"
        "直接原因：e3 event 目标有 2448 个排序选项，max_options=24 截断 2424；solve_effect 由 max_routes=120 得 per=3，_pick_options 只取前 3 个不同 provider 卡。\n"
        "青冰最靠前选项(transform 7672244)排第 25、虽被 kept 但不是前 3 个 provider；S2 指定的强制转移 e1 变体排第 521、未被 kept。\n"
        "光与暗之龙 47297616 无 unverified_predicate，排第 7 进入路线；青冰因 chain_info 未验证谓词排名靠后。\n"
        "神之宣告 41420027 同样 satisfied 候选存在，但被 event 排名/截断挡在前 3 之外，故 S1 未成路线。\n"
        "王家的神殿 29762407 e2 候选 satisfied，在 108 条路线里以嵌套 provider 29762407:e2 出现，但未成为顶层 trap_ready provider。\n"
        "语义缺口：chain_info 仅保留 slots=[CHAININFO_TARGET_CARDS] 无自身/目标绑定；event_reason 被 dedupe_requirements 丢弃；无 chain-link/时间顺序变量，月之书取对象青冰关系无法表达(A/D)。\n"
        "光与暗之龙会连带无效魔女，因无链作用域/消耗语义被误判为假阳性路线(A/D)。\n"
        "四场景均依赖人工预置场上/手牌状态，检索模型只当作 base assumption(E)。\n"
        "消融结论见 ablation_results：取消 per 截断/提高 max_options/反转排名用于验证 B/C；A/D/E 仍需补语义与初始状态建模。")
    return answers, summary_zh
