"""_effect_meta — trigger_subject, activation_source, PASSIVE_META_GRANT, legacy fallback"""
import re
from typing import Optional
from model.card import Card, EffectMeta, TriggerCondition, AtomEffect
T = TriggerCondition
from parser.trigger_detector import classify_trigger_subject
from parser.atom_extractor import extract_atoms
from parser.legacy_parser import apply_legacy_fallback
from parser.meta_effect_detector import detect_passive_meta_grant
from ._post_activation import _extract_activation_source
from ._post_meta import _default_meta_base_value

def _process_effect_meta(eff: EffectMeta, card: Card, text: str, eid: int) -> None:
    """Apply meta-level processing: trigger_subject, activation_source,
    PASSIVE_META_GRANT detection, legacy fallback."""

    # P56-ARCH-2: TriggerSubject分类
    eff._trigger_subject = classify_trigger_subject(text)

    # P49-FIX-1: activation_source——效果发动源位置提取
    eff.activation_source = _extract_activation_source(text, eff)

    # P54-FIX-7: PASSIVE_META_GRANT自动检测——赋予他者属性的PASSIVE效果
    if eff._trigger_condition == TriggerCondition.PASSIVE_META_GRANT:
        meta_type, meta_scope, target_type = detect_passive_meta_grant(text)
        if meta_type is not None:
            # 为PASSIVE_META_GRANT效果构建MetaEffectGrant原子
            atom = AtomEffect(
                type='META_EFFECT_GRANT',
                base_value=_default_meta_base_value(meta_type),
                meta_effect_type=meta_type,
                meta_effect_scope=meta_scope,
                meta_effect_target_type=target_type,
                data_source_layer='L0_TEXT_EXTRACTABLE',
            )
            eff.atoms.append(atom)

    # P52-ARCH-3: 旧卡文本回退解析器
    legacy_applied = apply_legacy_fallback(eff, card, text)
    if legacy_applied:
        # 回退解析成功后，从清理后的effect_text重新提取原子效果
        # （原始text混有cost动词，可导致原子误提取或遗漏）
        eff.atoms = extract_atoms(eff.effect_text, card, trigger_condition=eff._trigger_condition)
        # 同时重新提取scope（原子可能依赖新的effect_text）
        # atoms已通过extract_atoms内部的scope提取重新获得scope信息
