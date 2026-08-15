"""isd_extensions.ritual — 由 split_isd_extensions.py 从 isd_extensions.py 逐字切出。"""

from database.card_db import TYPE_SPELL
from utils import clamp
from model.card import Card, TriggerCondition, AtomEffect, TargetOwner, declaration_first_name, ROW_MAIN, iter_effect_groups_full, meta_value
from database.card_db import TYPE_RITUAL

from .tribute import tribute_accessibility_dual_channel

def ritual_spell_accessibility(card: Card, deck: list[Card]) -> float:
    """
    仪式魔法可达性 (spec §4.1.1 Ritual Monster ISD / ritual_spell_accessibility):
    根据 ritual_spell_required 的格式分3个分支计算。
    返回 [0.0, 1.0] 之间的可达性值。
    """
    required = declaration_first_name(card, "RITUAL_SPELL_REQUIRED")
    if not required:
        # 分支3: 未提取到仪式魔法需求 → 回退扫描D中任意仪式魔法
        any_ritual_spell = any(
            other.ctype & TYPE_SPELL and '仪式' in other.cname
            for other in deck
        )
        return 0.3 if any_ritual_spell else 0.0

    if required.startswith('ARCHETYPE:'):
        # 分支2: 'ARCHETYPE:字段名' 格式
        archetype_field = required[len('ARCHETYPE:'):]
        matching_in_deck = [
            other for other in deck
            if other.ctype & TYPE_SPELL
            and archetype_field in other.carchetypes
            and '仪式' in other.cname
        ]
        ratio = len(matching_in_deck) / 1.0  # 至少1张即满足
        return min(1.0, ratio)

    # 分支1: 具体卡名（默认）
    # 扫描D中是否有该卡名的仪式魔法
    exact_match = any(
        required in other.cname
        and other.ctype & TYPE_SPELL
        for other in deck
    )
    if exact_match:
        accessibility = 1.0
    else:
        accessibility = 0.0

    # 检索加成: D中是否有能检索该仪式魔法的卡
    # SEARCH 原子涵盖该卡名或字段
    has_searcher = any(
        other.cname != card.cname
        for other in deck
        for _, _, atoms in iter_effect_groups_full(other, ROW_MAIN)
        for a in atoms
        if a.type.startswith('SEARCH') and (
            any(required in str(sg) for sg in (a.scopes_groups or []))
        )
    )
    if has_searcher and accessibility > 0:
        accessibility = min(1.0, accessibility + 0.5)
    elif has_searcher and accessibility == 0:
        # 有检索但无仪式魔法（检索后可拿上手，仍算部分可用）
        accessibility = 0.3

    return accessibility


def ritual_isd_adjustment(card: Card, deck: list[Card]) -> float:
    """
    仪式召唤ISD (spec §4.1.1 Ritual Monster ISD):
    ISD_ritual = clamp(3.0 + ritual_spell_accessibility × 4.0
                       + tribute_accessibility × 3.0, 1.0, 10.0)
    返回完整的 ISD 值 [0.0, 10.0]（非仪式怪兽返回 0.0）。

    spec §4.1.1（line 8262-8266）仪式魔法丢失时的兜底处理:
    若 D 中无所需仪式魔法，且 ritual_spell_required 非空
    → 该卡在 D 中不可用，ISD = 1.0（最低）。
    """
    if not (card.ctype & TYPE_RITUAL):
        return 0.0

    rsa = ritual_spell_accessibility(card, deck)
    ta = tribute_accessibility_dual_channel(card, deck)

    # P39-FIX: 仪式魔法丢失时的兜底处理
    # spec: 若 D 中无所需仪式魔法，且 RITUAL_SPELL_REQUIRED 声明非空 → ISD = 1.0
    if rsa == 0 and declaration_first_name(card, "RITUAL_SPELL_REQUIRED"):
        return 1.0

    isd = clamp(
        3.0
        + rsa * 4.0
        + ta * 3.0,
        1.0, 10.0
    )
    return isd


def ritual_source_restriction_multiplier(card: Card) -> float:
    """仪式素材来源受限ISD乘数 (P45-DIV-4)

    当仪式召唤的素材来源被限定为"仅场上"（而非标准"手卡·场上"）时，
    ISD额外×0.85（需场上先有怪 vs 手卡+场上双来源的标准仪式路径）。

    此修正在 ISD 计算中应用，而非在ICP的base_value中——
    素材来源限制影响的是"出场难度"而非"出场后的价值"。
    """
    if not (card.ctype & TYPE_RITUAL):
        return 1.0
    # Step A-5: "只有场上"/"只用自己场上" 由 parser 发 RITUAL_MATERIAL_SOURCE_RESTRICTION 原子
    has_field_only = any(
        meta_value(full, 'RITUAL_MATERIAL_SOURCE_RESTRICTION', False)
        for _, full, _ in iter_effect_groups_full(card, ROW_MAIN)
    )
    if has_field_only:
        return 0.85  # spec: ISD额外×0.85
    return 1.0
