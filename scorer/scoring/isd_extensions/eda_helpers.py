"""isd_extensions.eda_helpers — 由 split_isd_extensions.py 从 isd_extensions.py 逐字切出。"""

from utils import clamp
from model.card import Card, CardType, Effect, TriggerCondition, AtomEffect, TargetOwner
from database.card_db import (TYPE_MONSTER, TYPE_NORMAL, TYPE_EFFECT, TYPE_FUSION,
                              TYPE_SYNCHRO, TYPE_XYZ, TYPE_LINK, TYPE_RITUAL, TYPE_PENDULUM)
import re

def _eda_scope_matches(atom: AtomEffect, card: Card) -> bool:
    """检查atom的范围是否匹配card（EDA内部辅助函数）

    ScopeGroup 之间为 OR 关系，任一 ScopeGroup 全部满足 → 整体满足
    ScopeGroup 内所有 scope 条件必须同时满足（AND 语义）
    """
    if not atom.scopes_groups:
        return True  # 无范围限制 → 匹配

    card_type_name = card.card_type.name  # "MONSTER" / "SPELL" / "TRAP"
    for sg in atom.scopes_groups:
        all_match = True
        for s in sg:
            st = getattr(s, 'scope_type', '')
            sv = getattr(s, 'value', '')
            if st == 'ARCHETYPE' or st == 'ARCHETYPE_MONSTER' or st == 'ARCHETYPE_CARD':
                if sv not in card.archetypes:
                    all_match = False
                    break
            elif st == 'EXACT_NAME':
                if sv != getattr(card, 'name', ''):
                    all_match = False
                    break
            elif st == 'CARD_TYPE':
                # 匹配卡片类型：MONSTER / SPELL / TRAP（中文别名由parser转为英文值）
                if sv == 'MONSTER' and card_type_name == 'MONSTER':
                    pass  # 匹配
                elif sv == 'SPELL' and card_type_name == 'SPELL':
                    pass  # 匹配
                elif sv == 'TRAP' and card_type_name == 'TRAP':
                    pass  # 匹配
                else:
                    all_match = False
                    break
            elif st == 'RACE':
                if sv != getattr(card, 'race', ''):
                    all_match = False
                    break
            elif st == 'ATTRIBUTE':
                if sv != getattr(card, 'attribute', ''):
                    all_match = False
                    break
            elif st == 'LEVEL_EXACT':
                lv = getattr(card, 'level', None) or getattr(card, 'rank', None) or 0
                if str(lv) != sv:
                    all_match = False
                    break
            elif st == 'MONSTER_CARD_TYPE' or st == 'MONSTER_CARD_TYPE_SINGLE':
                MONSTER_TYPE_CN_TO_BIT = {
                    "通常怪兽": TYPE_NORMAL, "效果怪兽": TYPE_EFFECT,
                    "融合怪兽": TYPE_FUSION, "同调怪兽": TYPE_SYNCHRO,
                    "超量怪兽": TYPE_XYZ, "链接怪兽": TYPE_LINK,
                    "连接怪兽": TYPE_LINK, "仪式怪兽": TYPE_RITUAL,
                    "灵摆怪兽": TYPE_PENDULUM,
                    "NORMAL": TYPE_NORMAL, "EFFECT": TYPE_EFFECT,
                    "FUSION": TYPE_FUSION, "SYNCHRO": TYPE_SYNCHRO,
                    "XYZ": TYPE_XYZ, "LINK": TYPE_LINK,
                    "RITUAL": TYPE_RITUAL, "PENDULUM": TYPE_PENDULUM,
                }
                bit = MONSTER_TYPE_CN_TO_BIT.get(sv, 0)
                if not (card.type_val & TYPE_MONSTER) or not (card.type_val & bit):
                    all_match = False
                    break
            elif st == 'ABILITY':
                ability_map = {
                    'SPIRIT': getattr(card, 'is_spirit', False),
                    'TUNER': getattr(card, 'is_tuner', False),
                    'GEMINI': getattr(card, 'is_gemini', False),
                    'FLIP': getattr(card, 'is_flip', False),
                    'TOON': getattr(card, 'is_toon', False),
                    'UNION': getattr(card, 'is_union', False),
                }
                if not ability_map.get(sv, False):
                    all_match = False
                    break
            elif st == 'ANY_MONSTER':
                if card_type_name != 'MONSTER':
                    all_match = False
                    break
            elif st == 'ANY_CARD':
                pass  # 任意卡片均匹配
            # 其他scope类型：默认允许通过
        if all_match:
            return True
    return False


def _calculate_extra_deck_eda(card: Card, deck: list[Card]) -> float:
    """
    §4.2 EDA (额外卡组怪兽分支): 原始额外卡组怪兽的独立检索/召唤可达性
    """
    eda = 0.0
    is_xyz = card.type_val & TYPE_XYZ
    is_synchro = card.type_val & TYPE_SYNCHRO
    is_fusion = card.type_val & TYPE_FUSION
    is_link = card.type_val & TYPE_LINK

    for other in deck:
        if other.name == card.name:
            continue
        for eff in other.effects:
            for atom in eff.atoms:
                # --- 1. 直接从额外卡组特殊召唤（无视正规手续） ---
                if atom.type in ('SS_SELF_FROM_EXTRA_DECK', 'SS_FROM_EXTRA_DECK'):
                    if 'EXTRA_DECK' in atom.source_locations:
                        if _eda_scope_matches(atom, card):
                            eda += 3.5

                # --- 2. 从额外卡组加入手卡 ---
                if atom.type and atom.type.startswith('SEARCH'):
                    if 'EXTRA_DECK' in atom.source_locations:
                        if _eda_scope_matches(atom, card):
                            eda += 2.5

                # --- 3. 字段检索（SEARCH_ARCHETYPE） ---
                if atom.type == 'SEARCH_ARCHETYPE':
                    if _eda_scope_matches(atom, card):
                        eda += 1.5

    # --- 4. 素材凑齐便利度 ---
    if is_xyz and card.rank is not None:
        for other in deck:
            if other.name == card.name:
                continue
            if getattr(other, 'level', 0) == card.rank and other.card_type == CardType.MONSTER:
                if not (other.type_val & (TYPE_FUSION | TYPE_SYNCHRO | TYPE_XYZ | TYPE_LINK)):
                    eda += 0.3

    if is_synchro:
        mat = card.material_requirement
        if mat is not None:
            c_level = getattr(card, 'level', None) or 0
            for other in deck:
                if other.name == card.name:
                    continue
                if other.card_type != CardType.MONSTER:
                    continue
                if getattr(other, 'is_tuner', False) and not (other.type_val & (TYPE_FUSION | TYPE_SYNCHRO | TYPE_XYZ | TYPE_LINK)):
                    tuner_level = getattr(other, 'level', None)
                    if tuner_level is not None and c_level > 0:
                        need = c_level - tuner_level
                        if need > 0:
                            has_matching = any(
                                x.name != other.name and x.name != card.name
                                and x.card_type == CardType.MONSTER
                                and getattr(x, 'level', 0) == need
                                for x in deck
                            )
                            if has_matching:
                                eda += 0.3
                if mat.race_restriction and other.race == mat.race_restriction:
                    if not getattr(other, 'is_tuner', False):
                        eda += 0.3
                if mat.level_min is not None and mat.level_max is not None:
                    if other.level is not None and mat.level_min <= other.level <= mat.level_max:
                        if not getattr(other, 'is_tuner', False):
                            eda += 0.15

    return eda
