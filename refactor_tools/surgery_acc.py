"""surgery_acc.py — acc.py 手术: 从3个巨型函数提取helpers。

从 _calculate_isd (539行) 提取4个helper:
  _isd_non_monster, _isd_extra_deck, _isd_summon_rule_self, _isd_main_deck_base
"""
import os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'scorer', 'scoring', 'acc.py')

with open(SRC, encoding='utf-8') as f:
    original = f.read()
lines = original.splitlines(keepends=True)


def verify_line(lineno, expected_start):
    """Verify line `lineno` (1-indexed) starts with `expected_start`."""
    actual = lines[lineno-1].rstrip()
    if not actual.startswith(expected_start):
        print(f"  WARNING: line {lineno} expected '{expected_start[:30]}...' got '{actual[:50]}...'")


print("=== Verifying line numbers ===")
verify_line(271, 'def _calculate_isd')
verify_line(275, '    if card.card_type != CardType.MONSTER')
verify_line(409, '        return clamp(base, 1, 10)')
verify_line(410, '')  # blank
verify_line(411, '    if card.monster_type in (MonsterType.FUSION')
verify_line(476, '        return base')
verify_line(477, '')  # blank
verify_line(478, '    # 主卡组怪兽')
verify_line(512, '        return base')
verify_line(513, '')  # blank
verify_line(514, '    # P38·G5再分析')
verify_line(658, '    base += level_isd_bonus')
verify_line(659, '')  # blank
verify_line(660, '    # ISD扩展修正')
verify_line(808, '')

# Key sections:
# Lines 1-270: preamble (imports + small helpers + calculate_acc + ... + _calculate_isd header)
# Lines 271-274: _calculate_isd def + docstring + base=10.0
# Lines 275-409: non-monster branch (135 lines)
# Lines 410: blank
# Lines 411-476: extra deck branch (66 lines)
# Lines 477: blank
# Lines 478-512: SUMMON_RULE self branch (35 lines)
# Lines 513: blank
# Lines 514-658: main deck base (145 lines)
# Lines 659: blank
# Lines 660-807: extensions (148 lines)
# Lines 808: blank
# Lines 809+: _calculate_searchability and beyond

# Build the 4 helpers by wrapping the extracted sections.
# Each section is already at 4-space indent = correct for a function body.

preamble = ''.join(lines[:270])  # lines 1-270

# ── Helper 1: _isd_non_monster ──
# Body: lines 273-409 (base=10.0 + non-monster logic + return)
body1 = ''.join(lines[272:409])  # 0-idx: lines 273-409
_isd_non_monster_fn = (
    '\ndef _isd_non_monster(card: Card, deck: List[Card]) -> float:\n'
    '    """非怪兽卡(陷阱·魔法)ISD (spec §4.1.3/§4.1.4)"""\n'
    + body1
)

# ── Helper 2: _isd_extra_deck ──
# Body: lines 273-274 (base=10.0) + lines 411-476
# Actually, extra deck doesn't use base=10.0, it computes its own base.
# But the extra deck branch starts at line 411 with `if card.monster_type in (...)`
# and goes to `return base` at line 476.
body2 = ''.join(lines[410:476])  # lines 411-476
_isd_extra_deck_fn = (
    '\ndef _isd_extra_deck(card: Card, deck: List[Card]) -> float:\n'
    '    """额外卡组怪兽ISD (spec §4.1.2)"""\n'
    + body2
)

# ── Helper 3: _isd_summon_rule_self ──
# Body: lines 478-512 (SUMMON_RULE self logic + return base)
body3 = ''.join(lines[477:512])  # lines 478-512
_isd_summon_rule_self_fn = (
    '\ndef _isd_summon_rule_self(card: Card, deck: List[Card]) -> float:\n'
    '    """SUMMON_RULE自身规则特召ISD (spec §4.1.1)"""\n'
    + body3
)

# ── Helper 4: _isd_main_deck_base ──
# Body: lines 514-658 (main deck base: level/Spirit/Flip/tuner/tribute/SS_SELF overrides)
body4 = ''.join(lines[513:658])  # lines 514-658
_isd_main_deck_base_fn = (
    '\ndef _isd_main_deck_base(card: Card, deck: List[Card]) -> float:\n'
    '    """主卡组怪兽基础ISD: 等级/Spirit/Flip/调整/上级/tribute/自跳覆盖。\n'
    '    返回 (base, _isd_tribute_base, _tribute_ease_val) 三元组。\n'
    '    """\n'
    + body4
    + '\n    return base, _isd_tribute_base, _tribute_ease_val\n'
)

# ── Build the new slim _calculate_isd ──
# Keep lines 271-274 (def + docstring + base=10.0)
# Replace lines 275-658 with dispatcher calls
# Keep lines 660-808 (extensions)
# Add return at the end

new_isd = '''def _calculate_isd(card: Card, deck: List[Card]) -> float:
    """出场难度 (Inherent Summoning Difficulty)，得分越高越容易出场"""
    base = 10.0

    if card.card_type != CardType.MONSTER:
        return _isd_non_monster(card, deck)

    if card.monster_type in (MonsterType.FUSION, MonsterType.SYNCHRO,
                               MonsterType.XYZ, MonsterType.LINK):
        return _isd_extra_deck(card, deck)

    # 主卡组怪兽
    # P53-ARCH-9: SUMMON_RULE_SELF ISD路径
    is_summon_rule_self = any(
        eff.trigger_condition == TriggerCondition.SUMMON_RULE
        for eff in card.effects
    )
    if is_summon_rule_self and card.cannot_be_normal_summoned and card.monster_type not in (
        MonsterType.FUSION, MonsterType.SYNCHRO, MonsterType.XYZ, MonsterType.LINK
    ):
        return _isd_summon_rule_self(card, deck)

    base, _isd_tribute_base, _tribute_ease_val = _isd_main_deck_base(card, deck)

    # ISD扩展修正
    # P41-5/P45-GAP-RITUAL: 仪式怪兽使用独立ISD公式（spec §4.1.1）
    if card.monster_type == MonsterType.RITUAL:
        base = ritual_isd_adjustment(card, deck)
        base *= ritual_source_restriction_multiplier(card)
        if card.is_spirit or card.inferred_spirit:
            base *= 0.80
        has_ignition_from_hand = any(
            eff.trigger_condition == TriggerCondition.IGNITION_FROM_HAND
            for eff in card.effects
        )
        if has_ignition_from_hand:
            base = max(base, 10.0)
        else:
            has_self_ss = any(
                a.type in ("SS_SELF_FROM_GY", "SS_SELF_FROM_HAND_GY", "SS_SELF_FROM_BANISH")
                for eff in card.effects for a in eff.atoms
            )
            if has_self_ss:
                base = max(base, 8.5)
    else:
        base += 0.0
    base += token_closed_loop_bonus(card, deck)
    if card.is_gemini:
        base = gemini_dual_state_isd(card, deck)
    base += union_equip_state_vul(card, deck)
    base += trap_monster_dual_type_icp(card, deck)
    base *= toon_isd_multiplier(card, deck)
    apply_use_restriction_with_xyz_change_exemption(card, deck)
    xyz_isd = xyz_change_path_isd(card, deck)
    if xyz_isd > 0:
        base = max(base, xyz_isd)
    base += grave_vulnerability_bonus(card, deck)
    base += counter_atk_estimate(card, deck)
    base += find_synchro_combinations(card, deck)
    multi_step_isd = banished_multi_step_isd(card, deck)
    if multi_step_isd > 0:
        base = max(base, multi_step_isd)

    # §4.1.2: 灵摆怪兽双路径ISD
    if card.pendulum_scale is not None and card.pendulum_effects:
        from scoring.isd_extensions import calculate_pendulum_summon_availability
        psa = calculate_pendulum_summon_availability(card, deck)
        pendulum_summon_isd = 7.0 + 3.0 * (psa - 0.7) / 0.3
        if pendulum_summon_isd > base:
            base = pendulum_summon_isd
        base = max(base, PENDULUM_PLACEMENT_ISD)

    # P50-FIX-7: ISD同字段出场冲突修正
    for archetype in card.archetypes:
        if archetype in card.field_slot_limits:
            limit = card.field_slot_limits[archetype]
            same_arch_in_D = [other for other in deck if other.name != card.name and archetype in other.archetypes]
            if same_arch_in_D:
                conflict_probability = min(0.6, len(same_arch_in_D) / max(len(deck), 1) * 3)
                conflict_penalty = 1.0 - conflict_probability * 0.6
                base *= conflict_penalty
                base = max(base, 1.5)

    # P51-ARCH-4: ISD条件性成本因子
    conditional_isd = calculate_conditional_ISD(card, deck)
    if conditional_isd > 0:
        base = max(base, conditional_isd)

    # P36新增·出场即自毁型怪兽 ISD 折扣
    has_self_destruct_on_summon = False
    has_grave_trigger_for_value = False
    for eff in card.effects:
        if eff.trigger_condition in (TriggerCondition.ON_SUMMON, TriggerCondition.ON_NORMAL_SUMMON):
            for atom in eff.atoms:
                if atom.type in ("DESTROY", "DESTROY_MASS") and atom.target_owner.name == "OWN":
                    has_self_destruct_on_summon = True
                    break
            if has_self_destruct_on_summon:
                break
    if has_self_destruct_on_summon:
        for eff in card.effects:
            if eff.trigger_condition in (
                TriggerCondition.ON_DESTROYED,
                TriggerCondition.ON_SENT_TO_GY,
                TriggerCondition.ON_DESTROYED_BY_OWN,
                TriggerCondition.ON_SENT_TO_GY_BY_OWN,
            ):
                has_grave_trigger_for_value = True
                break
        if has_grave_trigger_for_value:
            self_destruct_discount = 0.80
        else:
            self_destruct_discount = 0.65
        has_ignition_from_hand = any(
            eff.trigger_condition == TriggerCondition.IGNITION_FROM_HAND
            for eff in card.effects
        )
        has_ss_self_from_hand = any(
            a.type == "SS_SELF_FROM_HAND" and "HAND" in a.source_locations
            for eff in card.effects for a in eff.atoms
        )
        has_self_ss = any(
            a.type in ("SS_SELF_FROM_GY", "SS_SELF_FROM_HAND_GY", "SS_SELF_FROM_BANISH")
            for eff in card.effects for a in eff.atoms
        )
        has_hand_modifier = any(
            getattr(eff, 'isd_modifier', '') == "can_activate_from_hand"
            for eff in card.effects
        )
        has_ss_path = (has_ignition_from_hand or has_ss_self_from_hand
                       or has_self_ss or has_hand_modifier)
        if not has_ss_path:
            base *= self_destruct_discount
        else:
            level = card.level or 4
            tribute_isd = _isd_tribute_base
            if level and level >= 5 and not card.cannot_be_normal_summoned:
                tribute_isd = tribute_isd + (10.0 - tribute_isd) * _tribute_ease_val
            discounted_tribute = tribute_isd * self_destruct_discount
            base = max(discounted_tribute, base)

    # P37新增·出场后最小预期收益修正
    try:
        from scoring.eff import _calculate_icp_raw
        icp_raw_ex_cost = _calculate_icp_raw(card, deck)
        if icp_raw_ex_cost < 1.0:
            low_value_discount = 0.5 + 0.5 * (icp_raw_ex_cost / 1.0)
            base *= low_value_discount
    except ImportError:
        pass

    # P49-FIX-3·两段式出场路径
    base = two_stage_gy_banish_isd(card, deck, base)

    # P17修复·事件触发型特殊召唤 ISD 模型
    event_isd = event_driven_isd(card, deck)
    if event_isd > 0.0:
        base = event_isd

    return clamp(base, 1, 10)
'''

# The rest of the file (from _calculate_searchability onward)
rest = ''.join(lines[808:])  # lines 809+

output = (
    preamble
    + '\n'
    + _isd_non_monster_fn
    + '\n'
    + _isd_extra_deck_fn
    + '\n'
    + _isd_summon_rule_self_fn
    + '\n'
    + _isd_main_deck_base_fn
    + '\n\n'
    + new_isd
    + '\n\n'
    + rest
)

with open(SRC, 'w', encoding='utf-8') as f:
    f.write(output)

print(f"Done. New acc.py: {output.count(chr(10))} lines")

# Quick validation
import subprocess
result = subprocess.run(
    [sys.executable, '-c',
     'import sys; sys.path.insert(0, "scorer"); '
     'from scoring.acc import calculate_acc, _calculate_isd; '
     'print("Import OK")'],
    cwd=ROOT, capture_output=True, text=True
)
print(result.stdout)
if result.returncode != 0:
    print("STDERR:", result.stderr)
    sys.exit(1)

# Check block sizes
sys.path.insert(0, os.path.join(ROOT, 'refactor_tools'))
from _slicer import parse_blocks
with open(SRC, encoding='utf-8') as f:
    blocks = parse_blocks(f.read())
print("\n=== Block sizes after surgery ===")
for name, block in blocks.items():
    nl = block.count('\n')
    flag = '  <<< OVER 200' if nl > 200 else ''
    print(f"  {name:40s} {nl:4d} lines{flag}")
