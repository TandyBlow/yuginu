"""_protection — 由 atom_extractor.py 拆出"""

import re
from model.card import (
    Card, AtomEffect, ScopeCondition, Rider, BattlePosition, TargetOwner,
)
from parser.scope_extractor import extract_scope
from parser.anaphoric_resolver import resolve_anaphoric_references, extract_antecedent_scope

def _extract_protection(atoms: list[AtomEffect], text: str, card: Card):
    """提取保护型原子效果（含授予型光环的区分）"""
    _is_aura = not any(
        s.scope_type == 'SELF_ONLY'
        for sg in (extract_scope(text, card) or [])
        for s in sg
    ) and bool(re.search(r'(?:只要|若).{0,40}(?:存在|限)', text))
    _prot_target = "SCOPE_ALL" if _is_aura else "SELF"

    _per_ben_freq = -1
    _pbf_m = re.search(r'(?:各1回合)?各有(\d)次', text)
    if _pbf_m:
        _per_ben_freq = int(_pbf_m.group(1))

    if re.search(r'不会成为[^。，\n]{0,20}对象', text):
        atoms.append(AtomEffect(type="TARGET_IMMUNE", base_value=1.5,
                                protection_target=_prot_target, per_beneficiary_frequency=_per_ben_freq))
    # 2026-09-30 全池审计: "不能以…为对象"变体（荷鲁斯的仆人——保护同字段怪兽组，
    # 全池仅 1 张但属完整性缺口）；与上面"不会成为"互斥句式，去重防双发
    if re.search(r'不能以[^。，\n]{0,30}为对象', text) and not any(
        a.type in ('TARGET_IMMUNE', 'TARGET_IMMUNE_CANNOT_BE_TARGETED') for a in atoms):
        atoms.append(AtomEffect(type="TARGET_IMMUNE_CANNOT_BE_TARGETED", base_value=1.6,
                                protection_target=_prot_target, per_beneficiary_frequency=_per_ben_freq))
    if re.search(r'不能(?:把|选择).{0,30}作为.{0,40}对象', text):
        atoms.append(AtomEffect(type="TARGET_IMMUNE_CANNOT_BE_TARGETED", base_value=1.6,
                                protection_target=_prot_target, per_beneficiary_frequency=_per_ben_freq))
    if re.search(r'不会被[^。，\n]{0,15}效果破坏', text):
        atoms.append(AtomEffect(type="EFFECT_DESTROY_IMMUNE", base_value=2.0,
                                protection_target=_prot_target, per_beneficiary_frequency=_per_ben_freq))
    if re.search(r'不会被[^。，\n]{0,12}?战斗破坏', text):
        atoms.append(AtomEffect(type="BATTLE_DESTROY_IMMUNE", base_value=1.2,
                                protection_target=_prot_target, per_beneficiary_frequency=_per_ben_freq))
    if re.search(r'不受[^。\n]{0,80}(?:的效果影响|效果的影响)', text):
        atoms.append(AtomEffect(type="EFFECT_DESTROY_IMMUNE", base_value=2.5,
                                protection_target=_prot_target, per_beneficiary_frequency=_per_ben_freq))
    if re.search(r'不能(?:把|将|选择).{0,30}作为.{0,40}对象', text) and not any(
        a.type in ('TARGET_IMMUNE', 'TARGET_IMMUNE_CANNOT_BE_TARGETED') for a in atoms):
        atoms.append(AtomEffect(type="TARGET_IMMUNE_CANNOT_BE_TARGETED", base_value=1.6,
                                protection_target=_prot_target, per_beneficiary_frequency=_per_ben_freq))
    if re.search(r'不会被战斗.{0,3}效果破坏', text):
        atoms.append(AtomEffect(type="EFFECT_DESTROY_IMMUNE", base_value=2.0,
                                protection_target=_prot_target, per_beneficiary_frequency=_per_ben_freq))
        atoms.append(AtomEffect(type="BATTLE_DESTROY_IMMUNE", base_value=1.2,
                                protection_target=_prot_target, per_beneficiary_frequency=_per_ben_freq))
    # Generic "不会被破坏" (no "效果" or "战斗" specifier) — full destruction immunity
    # This is a fallback after the specific patterns above, matching only when
    # neither "效果破坏" nor "战斗破坏" appears between "不会被" and "破坏".
    if re.search(r'不会被[^。，\n]{0,12}?破坏', text) and not any(
        a.type in ('EFFECT_DESTROY_IMMUNE', 'BATTLE_DESTROY_IMMUNE') for a in atoms):
        atoms.append(AtomEffect(type="EFFECT_DESTROY_IMMUNE", base_value=2.0,
                                protection_target=_prot_target, per_beneficiary_frequency=_per_ben_freq))
        atoms.append(AtomEffect(type="BATTLE_DESTROY_IMMUNE", base_value=1.2,
                                protection_target=_prot_target, per_beneficiary_frequency=_per_ben_freq))
    if re.search(r'不会被解放', text):
        atoms.append(AtomEffect(type="TRIBUTE_IMMUNE", base_value=1.5))
    if re.search(r'不能解放', text) and '这张卡' in text:
        atoms.append(AtomEffect(type="TRIBUTE_IMMUNE", base_value=1.5))

    # PXX-FIX: "控制权不能变更" — control change immunity
    # e.g. 元素女武神(97623219): "水属性：这张卡的控制权不能变更"
    # e.g. 魔龙星-饕餮(99946920) ③: "同调怪兽不能把控制权变更"
    # §6.1: CONTROL_IMMUNE base_value=0.25 in framework atom catalog
    if re.search(r'(?:控制权不能变更|不能把控制权变更)', text):
        atoms.append(AtomEffect(type="CONTROL_IMMUNE", base_value=0.25, protection_target="SELF"))

    # PXX-FIX: "不会被无效化" — negation immunity (e.g. Pendulum Summon cannot be negated)
    # This is a protection effect: the card or its summon cannot be negated.
    # Uses IMMUNE_ACTIVATED_EFFECTS as the closest existing atom type (registered in catalog but never extracted).
    if re.search(r'不会被无效化', text):
        atoms.append(AtomEffect(type="IMMUNE_ACTIVATED_EFFECTS", base_value=2.0, protection_target="SELF"))
