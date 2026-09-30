"""_negate — 由 atom_extractor.py 拆出"""

import re
from model.card import (
    Card, AtomEffect, ScopeCondition, Rider, BattlePosition, TargetOwner,
    TriggerCondition,
)
from parser.scope_extractor import extract_scope
from parser.anaphoric_resolver import resolve_anaphoric_references, extract_antecedent_scope

def _extract_negate(atoms: list[AtomEffect], text: str, card: Card, trigger_condition=None):
    """提取无效型原子效果

    P45-GAP-NEGLOC: negate_source_location 区分（HAND/FIELD/GY/BANISH）
    P33-G6: NEGATE_EFFECT_UNTIL_END → NEGATE_EFFECT 无期限→康
    补充19: PASSIVE上下文中"不能发动/效果无效"是持续预防而非反应式无效，
    无反应窗口，不应提取NEGATE类原子（应通过LOCK建模持续封锁）。
    """
    if trigger_condition in (TriggerCondition.PASSIVE, TriggerCondition.PASSIVE_SUBSTITUTE,
                             TriggerCondition.PENDULUM_SCALE_PASSIVE):
        # 全池审计#7: PASSIVE 下"效果无效化"持续擦应放行（NEGATE_EFFECT_WHILE_FIELD），
        # 仍挡"不能发动"预防（→LOCK）与"不会被...无效化"保护。
        if not (re.search(r'无效化', text) and '不会被' not in text):
            return
    if re.search(r'(?:只要|若).{0,40}(?:存在|限)', text) and '才能发动' not in text and '的场合' not in text:
        # 持续无效效果（含无效化等关键词）不应跳过
        if not re.search(r'无效(?:化)?|不能发动', text):
            return

    scopes = extract_scope(text, card)
    # NEGATE_ALL_ON_FIELD: 全场无效（如"对方场上的怪兽效果无效化"）
    if re.search(r'全场.{0,20}(?:效果)?无效|对方.{0,5}场上.{0,20}(?:效果)?无效化', text):
        atoms.append(AtomEffect(type="NEGATE_ALL_ON_FIELD", base_value=4.0, scopes_groups=scopes))
        return

    if re.search(r'(?:无效|不能发动)', text) and '发动' in text:
        if re.search(r'(?:那次|这个)(?:特殊召唤|召唤)无效.{0,10}破坏', text):
            atoms.append(AtomEffect(type="NEGATE_SUMMON", base_value=3.5, scopes_groups=scopes))
        elif '破坏' in text:
            atoms.append(AtomEffect(type="NEGATE_EFFECT_AND_DESTROY", base_value=3.5, scopes_groups=scopes))
        elif re.search(r'发动无效|那个发动.{0,5}无效', text):
            atoms.append(AtomEffect(type="NEGATE_ACTIVATION", base_value=3.0, scopes_groups=scopes))
        elif re.search(r'那个(?:效果).{0,5}无效', text):
            atoms.append(AtomEffect(type="NEGATE_EFFECT_UNTIL_END", base_value=2.5, scopes_groups=scopes))
        else:
            # 默认按效果无效处理
            atoms.append(AtomEffect(type="NEGATE_EFFECT_UNTIL_END", base_value=2.5, scopes_groups=scopes))

    # P??-FIX: Summon negation without 发动 (e.g. "那次特殊召唤无效")
    # Matches the _is_negate_context pattern but is gated behind '发动' in text
    # inside the main negate block, so it's missed when effect_text has no 发动
    # (e.g. "才能发动" was split into condition_text).
    if not any(a.type and a.type.startswith("NEGATE") for a in atoms):
        if re.search(r'(?:那次|那个|这个).{0,5}(?:特殊召唤|召唤).{0,5}无效', text):
            atoms.append(AtomEffect(type="NEGATE_SUMMON", base_value=3.5, scopes_groups=scopes))

    # P??-FIX: Negation with 无效 but without 发动 (e.g., "效果直到回合结束时无效")
    if not any(a.type and a.type.startswith("NEGATE") for a in atoms):
        if re.search(r'效果.{0,60}无效(?!化)', text) and '发动' not in text and '不会被' not in text and not re.search(r'不能.{0,10}无效', text):
            atoms.append(AtomEffect(type="NEGATE_EFFECT_UNTIL_END", base_value=2.5, scopes_groups=scopes))

    # P??-FIX: Fallback for continuous negation without "发动" keyword
    # e.g., "装备怪兽的效果无效化" (equipped monster's effects negated)
    # 2026-08-16: 持续无效=擦→NEGATE_EFFECT_WHILE_FIELD（区分于康 NEGATE_EFFECT）
    # 2026-09-18: 带时限关键词（"直到回合结束时"）→ 有时限擦，不判 WHILE_FIELD
    _DURATION_KW = [
        r'直到回合结束时', r'这个回合中', r'直到结束阶段', r'直到回合结束',
        r'只要.{0,10}(?:存在|在场)', r'在.{0,10}期间', r'暂时',
        r'这个回合', r'直到下个回合', r'直到战斗阶段结束时',
    ]
    has_dur = any(re.search(kw, text) for kw in _DURATION_KW)
    # 时限类（直到回合结束…）才是 UNTIL_END；"只要…存在"是 WHILE_FIELD 语义
    _TIME_LIMIT_KW = (r'直到回合结束时', r'这个回合中', r'直到结束阶段', r'直到回合结束',
                      r'暂时', r'直到下个回合', r'直到战斗阶段结束时')
    has_time_limit = any(re.search(kw, text) for kw in _TIME_LIMIT_KW)
    if not any(a.type and a.type.startswith("NEGATE") for a in atoms):
        if re.search(r'无效化', text) and '发动' not in text and '不会被' not in text:
            if has_time_limit:
                atoms.append(AtomEffect(type="NEGATE_EFFECT_UNTIL_END", base_value=2.5, scopes_groups=scopes))
            else:
                atoms.append(AtomEffect(type="NEGATE_EFFECT_WHILE_FIELD", base_value=3.0, scopes_groups=scopes))

    # NEGATE_ATTACK: 攻击无效（如"把那只怪兽的攻击无效"）/ 战斗无效（如"把那次战斗无效"）
    # 匹配无"发动"关键词的攻击无效效果（"发动"在trigger condition中，不在effect_text中）
    # 2026-08-16 全池审计#7: 放宽到 "攻击X无效"（中间字，死灵守卫者"攻击只有1次无效"）
    if not any(a.type and a.type.startswith("NEGATE") for a in atoms):
        if re.search(r'攻击[^。，；\n]{0,15}无效|战斗[^。，；\n]{0,10}无效', text):
            atoms.append(AtomEffect(type="NEGATE_ATTACK", base_value=1.5, scopes_groups=scopes))

    # P33-G6: Duration auto-inference — 无持续时间关键词的有时限擦提升为康（单次效果无效）
    # 2026-08-16: NEGATE_EFFECT_UNTIL_END（有时限擦）→ NEGATE_EFFECT（康）
    for atom in atoms:
        if atom.type == "NEGATE_EFFECT_UNTIL_END" and not has_dur:
            atom.type = "NEGATE_EFFECT"
            atom.base_value = 4.0  # 2026-08-16 用户链模型：无效1次效果 ×4
    
    # P45-GAP-NEGLOC: negate_source_location推断
    for atom in atoms:
        if atom.type and atom.type.startswith("NEGATE"):
            if not atom.negate_source:
                if re.search(r'从手卡.{0,10}丢弃|丢弃.{0,10}从手卡', text):
                    atom.negate_source = "HAND"
                elif re.search(r'墓地.{0,10}除外.{0,10}才能发动|从自己墓地', text):
                    atom.negate_source = "GY"
                elif re.search(r'除外されている.{0,10}発動', text):
                    atom.negate_source = "BANISH"
                # 默认 = FIELD（不需要显式设置）
