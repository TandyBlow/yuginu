"""Directed battle scenarios covering the R16 protocol checklist."""
from .battle_cases import make_spec, deck, card
from .battle_helpers import (
    BE, SUMMONED_SKULL, GIANT_SOLDIER, LA_JINN, SPEAR_DRAGON, ZOMBYRA,
    HAYABUSA, GIANT_RAT, HONEST, ACID_GOLEM, NEGATE_ATTACK, COMPULSORY,
    GOBLIN_REMEDY, BURN_800, EXODIA_HEAD, EXODIA_PIECES, LUSTER_DRAGON,
    turn2, stop_after, stop_at_prompt, _combat, _heal_policy, _ced_policy,
    _rat_policy, _end_only, _cancel_policy, _ced_stop, _cancel_stop,
    _stop_bc, _stop_damage_any, _stop_rat, _stop_hayabusa,
    _mp2_policy, _mp2_stop,
)
from .policy import policy_greedy


def build_cases():
    cases = {}

    def add(name, spec, **kw):
        cases[name] = dict(name=name, spec=spec, **kw)

    sp = make_spec(mzone=[card(BE)])
    add("direct_3000", sp, prefix=turn2(sp), policy=_combat(),
        stop=stop_after("battle"))
    sp = make_spec(mzone=[card(BE, 1, 0), card(BE, 1, 1), card(BE, 1, 2)])
    add("three_blue_eyes_lethal", sp, prefix=turn2(sp), policy=_combat())
    sp = make_spec(mzone=[card(BE)], opp_mzone=[card(SUMMONED_SKULL)])
    add("attack_position_battle", sp, prefix=turn2(sp), policy=_combat(),
        stop=stop_after("battle"))
    sp = make_spec(mzone=[card(BE)], opp_mzone=[card(GIANT_SOLDIER, 4, 0)])
    add("defense_position_attacked", sp, prefix=turn2(sp), policy=_combat(),
        stop=stop_after("battle"))
    sp = make_spec(mzone=[card(SPEAR_DRAGON)],
                   opp_mzone=[card(LA_JINN, 4, 0)])
    add("piercing", sp, prefix=turn2(sp), policy=_combat(),
        stop=stop_after("battle"))
    sp = make_spec(mzone=[card(BE)], opp_mzone=[card(BE)])
    add("equal_atk_mutual_destruction", sp, prefix=turn2(sp), policy=_combat(),
        stop=stop_after("battle"))
    sp = make_spec(mzone=[card(SUMMONED_SKULL)], opp_mzone=[card(BE)])
    add("lower_atk_attacker_loses", sp, prefix=turn2(sp), policy=_combat(),
        stop=stop_after("battle"))
    sp = make_spec(hand=[HONEST], mzone=[card(BE)], opp_mzone=[card(BE)])
    add("honest_damage_step", sp, prefix=turn2(sp),
        policy=_combat(chain_codes=(HONEST,)), stop=stop_after("battle"))
    sp = make_spec(mzone=[card(BE)], szone=[card(COMPULSORY, 0x0A, 0)],
                   opp_mzone=[card(GIANT_SOLDIER, 4, 0)])
    add("target_removed_replay", sp, prefix=turn2(sp), policy=_ced_policy,
        stop=_ced_stop)
    sp = make_spec(mzone=[card(BE)], opp_mzone=[card(GIANT_SOLDIER, 4, 0)])
    add("attack_cancel", sp, prefix=turn2(sp), policy=_cancel_policy,
        stop=_cancel_stop)
    sp = make_spec(mzone=[card(BE)],
                   opp_szone=[card(NEGATE_ATTACK, 0x0A, 0)])
    add("attack_negated", sp, prefix=turn2(sp), policy=_combat(),
        opp_policy=_combat(attack=False, activate_any=True),
        stop=stop_after("attack_disabled"))
    sp = make_spec(deck=[4392470, LA_JINN] + deck(18),
                   mzone=[card(GIANT_RAT)], opp_mzone=[card(LA_JINN)])
    add("battle_destruction_trigger", sp, prefix=turn2(sp),
        policy=_rat_policy, stop=_stop_rat)
    sp = make_spec(mzone=[card(HAYABUSA)])
    add("multiple_attacks", sp, prefix=turn2(sp), policy=_combat(),
        stop=_stop_hayabusa)
    sp = make_spec(mzone=[card(ZOMBYRA)])
    add("cannot_direct_attack", sp, prefix=turn2(sp), policy=_combat(),
        stop=_stop_bc)
    sp = make_spec(mzone=[card(ACID_GOLEM)])
    add("acid_golem_no_attack", sp, prefix=turn2(sp),
        policy=_combat(chain_codes=(ACID_GOLEM,)), stop=_stop_bc)
    sp = make_spec(self_player=0, hand=[BURN_800], opp_lp=500)
    add("effect_damage_lethal", sp,
        policy=_combat(attack=False, activate_any=True))
    sp = make_spec(lp=3000, opp_mzone=[card(BE)])
    add("lp_recovery_no_heal", sp, prefix=turn2(sp), policy=_end_only,
        opp_policy=policy_greedy, stop=_stop_damage_any, max_prompts=200)
    sp = make_spec(lp=3000, hand=[GOBLIN_REMEDY], opp_mzone=[card(BE)])
    add("lp_recovery_with_heal", sp, prefix=turn2(sp), policy=_heal_policy,
        opp_policy=policy_greedy, stop=_stop_damage_any, max_prompts=200)
    sp = make_spec(deck=[], draw_count=1, opp_draw_count=1)
    add("deck_empty_overdraw", sp, policy=_end_only)
    sp = make_spec(hand=EXODIA_PIECES, deck=[EXODIA_HEAD] + deck(19, 3),
                   draw_count=1, opp_draw_count=1)
    add("special_victory_exodia", sp, policy=_end_only)
    sp = make_spec(self_player=0, mzone=[card(BE)])
    add("first_turn_no_battle", sp, policy=_end_only,
        stop=stop_at_prompt(("SELECT_IDLECMD",), 0))
    sp = make_spec(mzone=[card(BE)])
    add("turn2_battle_available", sp, prefix=turn2(sp), policy=_combat(),
        stop=stop_at_prompt(("SELECT_IDLECMD",), 1))
    sp = make_spec(mzone=[card(BE)])
    add("mp2_after_battle", sp, prefix=turn2(sp), policy=_mp2_policy,
        stop=_mp2_stop)
    sp = make_spec(self_player=0, start_count=5, draw_count=1,
                   opp_draw_count=1, deck=[LUSTER_DRAGON] * 5 + deck(30, 2),
                   opp_deck=[LA_JINN] * 5 + [LUSTER_DRAGON] + deck(29, 4))
    add("opponent_turn_draw_actions", sp, policy=policy_greedy,
        opp_policy=policy_greedy, stop=stop_after("battle"),
        max_prompts=200)
    sp = make_spec(self_player=0, start_count=5, draw_count=1,
                   opp_draw_count=1, deck=[LUSTER_DRAGON] * 5 + deck(30, 2),
                   opp_deck=[LA_JINN] * 5 + [LUSTER_DRAGON] + deck(29, 4))
    add("two_full_turns_real_draw", sp, policy=policy_greedy,
        opp_policy=policy_greedy, max_turns=3, max_prompts=250)
    return cases
