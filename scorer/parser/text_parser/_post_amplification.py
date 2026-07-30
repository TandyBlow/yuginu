"""_post_amplification — 由 text_parser.py 拆出"""

import re
from typing import Dict, List, Optional
from model.card import (
    Card, CardType, MonsterType, SpellType, Effect, TriggerCondition,
    FrequencyRestriction, ActivationSource, AtomEffect, MetaEffectType,
    OptionalAlternativeActivationCost, ConditionalChoiceUpgrade,
    ConditionalEffectGrant, CostAtom, MaterialCondition, MaterialConditionType,
    ScopeCondition,
    SummonMaterialCondition,
    RelationalConstraint, RelationalConstraintType,
    MaterialRequirement,
)
T = TriggerCondition  # shorthand

from parser.atom_extractor import extract_atoms
from probability_tables import estimate_P_material

def extract_amplification_condition(amplification_text: str) -> 'AmplificationCondition':
    """P55-ARCH-4: 从 amplification_text 中提取条件并构建 AmplificationCondition。

    从形如 '对方场上有连接状态的表侧表示怪兽存在的场合，那些怪兽...' 的文本中
    提取条件子句（'对方场上有连接状态的表侧表示怪兽存在的场合'），
    推断 condition_type 和 P_condition_met。

    Returns:
        AmplificationCondition 对象
    """
    from model.card import AmplificationCondition, AmplificationConditionType

    # === 提取条件文本 ===
    amp_cond_match = re.search(
        r'(对方场上有.+?|自己墓地.+?|自己基本分[^，]+?)(?:的场合)',
        amplification_text
    )
    if amp_cond_match:
        condition_text = amp_cond_match.group(1).strip()
    else:
        cond_end = amplification_text.find('的场合')
        if cond_end > 0:
            condition_text = amplification_text[:cond_end].strip()
        else:
            condition_text = amplification_text[:60].strip()

    # === 推断 condition_type ===
    if re.search(r'对方场上.*连接状态', condition_text):
        condition_type = AmplificationConditionType.OPPONENT_HAS_LINKED_MONSTER
    elif re.search(r'自己墓地', condition_text):
        condition_type = AmplificationConditionType.SELF_GY_HAS_ARCHETYPE
    elif re.search(r'自己基本分.*少', condition_text):
        condition_type = AmplificationConditionType.LP_COMPARE
    elif re.search(r'对方场上', condition_text):
        condition_type = AmplificationConditionType.OPPONENT_CONDITION
    else:
        condition_type = AmplificationConditionType.OPPONENT_CONDITION

    # === 估算 P_condition_met ===
    # 优先使用特定条件类型对应的已知估算值
    if condition_type == AmplificationConditionType.OPPONENT_HAS_LINKED_MONSTER:
        P = 0.65  # 从CoLinkModel估算
    elif condition_type == AmplificationConditionType.SELF_GY_HAS_ARCHETYPE:
        P = 0.45
    elif condition_type == AmplificationConditionType.LP_COMPARE:
        P = 0.50
    elif re.search(r'对方场上', condition_text):
        P = 0.55 * 0.85
    else:
        P = 0.55

    return AmplificationCondition(
        condition_text=condition_text,
        condition_type=condition_type,
        P_condition_met=max(0.1, min(0.95, P))
    )


def extract_conditional_amplification(effect, card):
    """
    P55-ARCH-4 规则11: 条件性效果增强提取（ConditionalEffectAmplification Extraction）

    对已分段的Effect做ConditionalEffectAmplification检测。
    若匹配→构建ConditionalEffectAmplification结构并更新Effect。

    提取优先级（互斥检测顺序）：
    1. 先检测●bullet子项 → 优先ConditionalAtomGroup（规则7）
    2. 再检测"再"前缀 → 优先ConditionalEnhancement（规则6）
    3. 再检测"得到以下效果" → 优先ConditionalEffectGrant（规则8）
    4. 最后检测"对方场上/自己墓地有X存在的场合，那些Y"模式 → 本规则

    Args:
        effect: Effect对象（使用effect.effect_text检测）
        card: Card对象（用于解析原子）
    """
    import re
    from model.card import ConditionalEffectAmplification
    from parser.atom_extractor import extract_atoms
    from parser.regex_library import (
        PATTERN_OPPONENT_AMPLIFICATION,
        PATTERN_SELF_GY_AMPLIFICATION,
        PATTERN_LP_AMPLIFICATION,
    )

    # 仅当effect未匹配其他条件结构时触发（优先级互斥）
    if (effect.conditional_groups
            or effect.conditional_enhancement
            or effect.conditional_effect_grant):
        return

    for pattern in [
        PATTERN_OPPONENT_AMPLIFICATION,
        PATTERN_SELF_GY_AMPLIFICATION,
        PATTERN_LP_AMPLIFICATION,
    ]:
        m = pattern.search(effect.effect_text)
        if m:
            # === 分割base和amplification文本 ===
            split_pos = m.start()
            base_text = effect.effect_text[:split_pos].rstrip('，。')
            amplification_text = effect.effect_text[split_pos:]

            # === 提取amplification条件（使用新函数） ===
            amp_condition = extract_amplification_condition(amplification_text)

            # === 原子解析 ===
            try:
                base_atoms = extract_atoms(base_text, card) if base_text else []
            except Exception:
                base_atoms = []
            try:
                amplification_atoms = extract_atoms(amplification_text, card)
            except Exception:
                amplification_atoms = []

            # === P54-ARCH-3联动：解析amplification中的照应词（在原子级） ===
            if any(phrase in amplification_text for phrase in ['那些怪兽', '那些卡', '那只怪兽']):
                from parser.anaphoric_resolver import resolve_anaphoric_references_in_atoms
                try:
                    amplification_atoms = resolve_anaphoric_references_in_atoms(
                        amplification_atoms, effect.condition_text, effect.cost_text
                    )
                except Exception:
                    pass

            # === 构建ConditionalEffectAmplification ===
            effect.conditional_amplification = ConditionalEffectAmplification(
                amplification_condition=amp_condition,
                amplification_condition_text=amp_condition.condition_text,
                base_atoms=base_atoms,
                amplified_atoms=amplification_atoms,
                P_amplification_condition_met=amp_condition.P_condition_met,
                is_pre_condition_not_post=True
            )
            effect.amplification_original_text = amplification_text

            # === 从Effect.atoms主列表中移除amplified_atoms ===
            effect.atoms = [a for a in effect.atoms if a not in amplification_atoms]

            return


def _detect_conditional_amplification(eff, card, text):
    """
    向后兼容包装器，委托给 extract_conditional_amplification。

    P55-ARCH-4 规则11: 条件性效果增强提取
    注意：此函数由 _parse_single_effect 调用，但新代码应使用 extract_conditional_amplification。
    """
    extract_conditional_amplification(eff, card)

# ===== P54-FIX-7: meta-effect base_value默认值 =====
