#!/usr/bin/env python3
import sys, os, io
BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(BASE, 'scorer'))
if sys.stdout.encoding != 'utf-8':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
from database.card_db import CardDatabase
from parser.text_parser import segment_effects
from scoring.icp._effect_icp_mult import _compute_effect_multipliers
from scoring.icp._effect_icp_atoms import _accumulate_atoms_icp
from scoring.icp._effect_icp_post import _accumulate_conditional_amplification_icp, _accumulate_costs_icp, _apply_effect_level_finalizers
from scoring.icp._frequency import _aggregate_frequency
from scoring.icp._timing import _get_timing_window

db = CardDatabase(os.path.join(BASE, 'scorer', 'cards.cdb'), os.path.join(BASE, 'strings.conf'))
card = db.get_card(54562327)
card.effects = segment_effects(card)
e = card.effects[0]
print("=== Effect 0 解析字段 ===")
print("frequency_restriction:", e.frequency_restriction)
print("is_one_time_use:", e.is_one_time_use)
print("is_mandatory:", e.is_mandatory)
print("timing_word:", e.timing_word)
print("trigger_condition:", e.trigger_condition)
print("spell_speed:", e.spell_speed)
print("targets_how:", e.targets_how)
print("conditional_groups:", e.conditional_groups)
print("conditional_amplification:", e.conditional_amplification)
print("choose_one_group_id:", e.choose_one_group_id)

freq_mult, timing_mult, speed_mult, tword_mult, mandatory_mult, ss_disc, opp_ss = _compute_effect_multipliers(e, card)
print("\n=== 乘数 ===")
print(f"freq_mult      = {freq_mult:.4f}")
print(f"timing_mult    = {timing_mult:.4f}")
print(f"speed_mult     = {speed_mult:.4f}")
print(f"tword_mult     = {tword_mult:.4f}")
print(f"mandatory_mult = {mandatory_mult:.4f}")
print(f"self_select    = {ss_disc}")
print(f"opp_self_select= {opp_ss}")

atoms_total, max_atom_value = _accumulate_atoms_icp(e, card, None, (freq_mult, timing_mult, speed_mult, tword_mult, mandatory_mult, ss_disc, opp_ss))
print(f"\natoms_total    = {atoms_total:.4f}  (max_atom={max_atom_value:.4f})")
amp = _accumulate_conditional_amplification_icp(e, card, (freq_mult, timing_mult, speed_mult, tword_mult, mandatory_mult))
costs = _accumulate_costs_icp(e, card, timing_mult, freq_mult)
print(f"amplification  = {amp:.4f}")
print(f"costs_total    = {costs:.4f}")
print(f"finalizers     = {_apply_effect_level_finalizers(e, card, atoms_total+amp+costs):.4f}")
