"""_semantic_atoms — 文本启发式→语义原子发射（Step A-5 其余声明原子）。

消费方旧文本读的语义化前置：解析期检测，_metadata_atoms 折叠为 effect_meta 原子，
打分端经 meta_value 读。每条检测与打分端旧文本读逐字对应（refactor_equiv 兜底）。
"""

import re

from database.card_db import TYPE_RITUAL
from model.card import TriggerCondition

_RITUAL_FIELD_ONLY_RE = re.compile(r"只用自己场上")
_SELF_EXILE_END_PHASE_RE = re.compile(r'(?:这张卡|此卡).*(?:的回合).{0,10}(?:发动).*(?:这张卡|此卡).*(?:除外)')


def detect_ritual_material_source_restriction(eff, card):
    """仪式素材来源仅场上（isd_extensions/ritual.py:114 同款；仅仪式怪兽卡发射）。"""
    if not (card.ctype & TYPE_RITUAL):
        return None
    text = eff.condition_text + eff.effect_text
    if "只有场上" in text or _RITUAL_FIELD_ONLY_RE.search(text):
        return "RITUAL_MATERIAL_SOURCE_RESTRICTION", True
    return None


def detect_self_attack_activation_blocked(eff, card):
    """条件性自身限制的不能攻击/不能发动（syn/_causal_role.py:88-90 同款）。

    仅 PASSIVE_CONDITIONAL_SELF_RESTRICTION 效果发射；effect_text 子串与旧读一致。
    """
    if eff._trigger_condition != TriggerCondition.PASSIVE_CONDITIONAL_SELF_RESTRICTION:
        return []
    res = []
    if "不能攻击" in eff.effect_text:
        res.append(("SELF_ATTACK_BLOCKED", True))
    if "不能发动" in eff.effect_text:
        res.append(("ACTIVATION_BLOCKED", True))
    return res


def detect_self_exile_end_phase(eff, card):
    """特定阶段自动除外（mat/vul_helpers.py:49 模式3 同款；'这张卡...发动...除外'）。"""
    if _SELF_EXILE_END_PHASE_RE.search(eff.effect_text):
        return "SELF_EXILE_END_PHASE", True
    return None


def detect_semantic_atoms(eff, card):
    """全部 Step A-5 语义原子检测；返回 [(type, payload), ...]（未命中过滤）。"""
    atoms = []
    _r = detect_ritual_material_source_restriction(eff, card)
    if _r:
        atoms.append(_r)
    atoms.extend(detect_self_attack_activation_blocked(eff, card))
    _r = detect_self_exile_end_phase(eff, card)
    if _r:
        atoms.append(_r)
    return atoms
