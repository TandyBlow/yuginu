"""_place — 由 atom_extractor.py 拆出"""

import re
from model.card import (
    Card, CardType, AtomEffect, ScopeCondition, Rider, BattlePosition, TargetOwner,
)
from parser.scope_extractor import extract_scope
from parser.anaphoric_resolver import resolve_anaphoric_references, extract_antecedent_scope

def _extract_place(atoms: list[AtomEffect], text: str, card: Card):
    """提取 PLACE_CARD_TO_FIELD 原子效果

    将魔法/陷阱卡从手卡/卡组/墓地直接放置到魔法与陷阱区域（表侧表示或里侧盖放）。
    区别于 SEARCH（加入手卡）和 SPECIAL_SUMMON（怪兽上场）以及 ACTIVATE（发动）。
    """
    scopes = extract_scope(text, card)

    # 判断放置方向（face-up/face-down）
    placement_face_down = None
    if '表侧表示放置' in text:
        placement_face_down = False  # face-up
    elif '盖放' in text or '里侧表示' in text:
        placement_face_down = True   # face-down
    # 未明确指定时，placement_face_down 保持 None，后续 ICP 默认 ×0.90

    # 判断来源并按优先级选择子类型
    from_hand = '从手卡' in text or '手卡' in text
    from_deck = '从卡组' in text or '卡组' in text
    from_gy = '从墓地' in text or '墓地' in text

    # 记录来源用于 PLACE_FROM_DECK_GY / PLACE_FROM_HAND_DECK_GY 概率加权
    sources = []
    if from_deck:
        sources.append('DECK')
    if from_gy:
        sources.append('GY')
    if from_hand:
        sources.append('HAND')

    if not sources:
        # 未明确指定来源，保守使用 PLACE_FROM_HAND
        atoms.append(AtomEffect(type='PLACE_FROM_HAND', base_value=1.5, scopes_groups=scopes,
                                placement_face_down=placement_face_down))
    elif len(sources) == 1:
        src = sources[0]
        if src == 'DECK':
            atoms.append(AtomEffect(type='PLACE_FROM_DECK', base_value=2.2, source_locations={'DECK'},
                                    scopes_groups=scopes, placement_face_down=placement_face_down))
        elif src == 'GY':
            atoms.append(AtomEffect(type='PLACE_FROM_GY', base_value=2.0, source_locations={'GY'},
                                    scopes_groups=scopes, placement_face_down=placement_face_down))
        else:  # HAND
            atoms.append(AtomEffect(type='PLACE_FROM_HAND', base_value=1.5, source_locations={'HAND'},
                                    scopes_groups=scopes, placement_face_down=placement_face_down))
    else:
        # 复合来源：使用概率加权和
        source_set = set(sources)
        if source_set == {'DECK', 'GY'}:
            atoms.append(AtomEffect(type='PLACE_FROM_DECK_GY', base_value=2.0,
                                    source_locations=source_set,
                                    scopes_groups=scopes, placement_face_down=placement_face_down))
        elif source_set == {'HAND', 'DECK', 'GY'}:
            # P60: 三来源加权 — HAND=0.25, DECK=0.40, GY=0.35（spec §3.2.1 PLACE_FROM_HAND_DECK_GY）
            atoms.append(AtomEffect(type='PLACE_FROM_HAND_DECK_GY', base_value=1.9,
                                    source_locations=source_set,
                                    source_probabilities={'HAND': 0.25, 'DECK': 0.40, 'GY': 0.35},
                                    scopes_groups=scopes, placement_face_down=placement_face_down))
        else:
            # HAND+DECK 或 HAND+GY 等二元但不属于标准模板的组合，使用加权平均
            weights = {'DECK': 1.6, 'GY': 1.5, 'HAND': 0.8}
            weighted = sum(weights[s] for s in sources) / len(sources)
            norm_val = 1.5 * (weighted / 1.3)  # 以 PLACE_FROM_HAND 为基准缩放
            atoms.append(AtomEffect(type='PLACE_FROM_HAND_DECK_GY', base_value=round(norm_val, 2),
                                    source_locations=source_set,
                                    scopes_groups=scopes, placement_face_down=placement_face_down))
