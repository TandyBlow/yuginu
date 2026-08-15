from model.card import effect_heads
from model.card import get_trigger_condition

"""_isd_mdb — 由 acc.py 拆出"""


from database.card_db import TYPE_MONSTER, TYPE_SPIRIT, TYPE_FLIP, TYPE_TUNER
from typing import Dict, List, Optional, Set, Tuple

from model.card import Card, TriggerCondition, SummonOrigin, TriggerSubject, AmplificationConditionType, StapleCard, Lock, has_declaration, ROW_MAIN, iter_effect_groups, iter_effect_groups_full, meta_value
from database.card_db import TYPE_SYNCHRO, TYPE_NORMAL
from utils import clamp
from ._search_util import _search_scope_allows_card_type, _search_scope_matches_card
import re

def _count_searchable_cards(card: Card, deck: List[Card]) -> int:
    """统计D中能检索该卡的卡数（SEARCH原子scope匹配，每张卡计1）。

    spec §4.1.1 Lv7+行: ISD = min(10.0, 4.0 + 6.0 × (D中能检索此卡的卡数/max(D中怪兽总数,1)) × 3)。
    复用SEARCH_ACC的scope匹配逻辑（_search_main._scope_matches_card）。
    """
    card_type_name = card.card_type_name
    count = 0
    for other in deck:
        if other.cname == card.cname:
            continue
        can_search = False
        for m, atoms in iter_effect_groups(other, ROW_MAIN):
            for atom in atoms:
                if atom.type is None or not atom.type.startswith("SEARCH"):
                    continue
                if not _search_scope_allows_card_type(card_type_name, atom.scopes_groups):
                    continue
                if _search_scope_matches_card(card, card_type_name, atom.scopes_groups):
                    can_search = True
                    break
            if can_search:
                break
        if can_search:
            count += 1
    return count


def _from_hand_isd(level: int, card: Card, deck: List[Card]) -> float:
    """§4.1.1 手卡自跳ISD: Lv<7取平顶10.0，Lv7+走检索密度公式。

    Lv7+需2只祭品，但若有IGNITION_FROM_HAND或SS_SELF_FROM_HAND不占通召权，
    ISD = min(10.0, 4.0 + 6.0 × (检索密度) × 3)。
    """
    if level >= 7:
        monster_count = sum(1 for m in deck if m.ctype & TYPE_MONSTER)
        searchable = _count_searchable_cards(card, deck)
        density = searchable / max(monster_count, 1)
        return min(10.0, 4.0 + 6.0 * density * 3)
    return 10.0


def _isd_main_deck_base(card: Card, deck: List[Card]) -> float:
    """主卡组怪兽基础ISD: 等级/Spirit/Flip/调整/上级/tribute/自跳覆盖。
    返回 (base, _isd_tribute_base, _tribute_ease_val) 三元组。
    """
    level = card.clevel or 4
    # P38·G5再分析: Lv1专属路径已由SEARCH_ACC通用范围匹配覆盖，ISD中无需Lv1分支

    # spec §4.1.1: 特殊召唤怪兽基础ISD=3.0，会被后续SS_SELF路径(max 8.5~10.0)覆盖
    if has_declaration(card, "CANNOT_NORMAL_SUMMON"):
        base = 3.0
    else:
        if level <= 4:
            base = 10.0
        elif level <= 6:
            base = 7.0
        elif level <= 9:
            base = 4.0
        else:
            base = 3.0  # Lv10+（神）需要3只祭品
    
    # P43-GAP-2: Spirit怪兽 ISD ×0.80 修正（spec §4.1.1）
    # Spirit怪兽每次出场仅持续1回合（结束阶段回手），下回合需重新消耗通召权
    # 在ISD中反映其"循环出场成本"（比普通怪兽更难维持在场）
    # 使用乘法修正而非减法，确保低ISD基数下折扣影响合理
    if bool(card.ctype & TYPE_SPIRIT):
        base *= 0.80
    
    # P26-I3: FLIP怪兽 ISD ×0.75 修正
    # FLIP怪兽需要出场后存在至少1回合才能被翻开（除非被对手攻击翻开或效果翻开）
    # 效果价值释放需对方配合→ISD打75折
    if bool(card.ctype & TYPE_FLIP):
        base *= 0.75
    
    # P23-G8: TUNER标签ISD加成（spec §4.1.1）
    # 若C是调整且D中有≥3张同调怪兽 → ISD额外+0.5
    # 调整在同调卡组中是必需品，被主动检索和调度的目标，天然更易出场
    if bool(card.ctype & TYPE_TUNER):
        synchro_count = sum(1 for m in deck if m.ctype & TYPE_SYNCHRO)
        if synchro_count >= 3:
            base += 0.5
    
    # 保存tribute路径ISD（不含SS_SELF覆盖）用于P36自毁折扣
    # spec §4.1.1 P36: 自毁折扣仅作用于通常召唤路径，SS_SELF路径不受影响
    _isd_tribute_base = base

    # §2.4.1.7: IGNITION_FROM_HAND ISD基值=10.0（不占通召权）
    # 放置在Spirit/FLIP折扣之后，以自跳路径覆盖上述折扣：
    # ISD = max(discounted_tribute_path × 折扣, ss_self_isd)
    # §4.1.1: Lv7+按检索密度公式（见_from_hand_isd），Lv<7取平顶10.0
    has_ignition_from_hand = any(
        get_trigger_condition(m) == TriggerCondition.IGNITION_FROM_HAND
        for m in effect_heads(card, ROW_MAIN)
    )
    if has_ignition_from_hand:
        base = max(base, _from_hand_isd(level, card, deck))

    # §4.1.1 (spec §4.1.1 line 8266-8276): SS_SELF_FROM_HAND 来自手卡=最高可出性
    # 任何效果包含 SS_SELF_FROM_HAND 原子且 source_locations 含 HAND
    # → 该卡不需要通召即可从手卡特殊召唤自身上场，ISD=10.0（Lv7+按检索密度公式）
    has_ss_self_from_hand = any(
        a.type == "SS_SELF_FROM_HAND" and "HAND" in a.source_locations
        for m, atoms in iter_effect_groups(card, ROW_MAIN) for a in atoms
    )
    if has_ss_self_from_hand:
        base = max(base, _from_hand_isd(level, card, deck))

    # 自跳手段覆盖（其他来源的SS_SELF）
    has_self_ss = any(
        a.type in ("SS_SELF_FROM_GY", "SS_SELF_FROM_HAND_GY", "SS_SELF_FROM_BANISH")
        for m, atoms in iter_effect_groups(card, ROW_MAIN) for a in atoms
    )
    if has_self_ss:
        base = max(base, 8.5)
    # §2.4.1.7: IGNITION边界——cost从手卡发动（ISD≥9.5）
    has_hand_modifier = any(
        meta_value(full, 'ISD_MODIFIER', '') == "can_activate_from_hand"
        for _, full, _ in iter_effect_groups_full(card, ROW_MAIN)
    )
    if has_hand_modifier:
        base = max(base, 9.5)
    
    # P39-4: tribute_ease公式（替换旧版简化tribute_support修正）
    # spec §4.1.1 P39-4修复
    import re as _re_acc
    _tribute_ease_val = 0.0  # 保存供P36自毁折扣重建tribute路径用
    if level and level >= 5 and not has_declaration(card, "CANNOT_NORMAL_SUMMON"):
        # 仅对可通常召唤（上级召唤）的怪兽应用tribute_ease修正
        # 计算tribute_ease
        extra_normal_count = 0
        tribute_substitute_count = 0
        token_quantities: List[int] = []
        for other in deck:
            if other.cname == card.cname:
                continue
            effect_text = (getattr(other, 'desc', '') or other.cdesc or '')
            if _re_acc.search(r'(?:通常召唤外加上|在通常召唤之外|可以进行\d+次通常召唤|召唤(?:手续|条件)不需要)', effect_text):
                extra_normal_count += 1
            if _re_acc.search(r'(?:可以作为\d只解放的代替|当作\d只(?:的)?解放|可以(?:把|将).*作为解放的代替|不需要解放|可以作为\d只的数量解放|可以作为\d只的(?:数量)?(?:解放|祭品))', effect_text):
                # P24扩展·G14: 若该卡自身可特召上场，则提供2x祭品供给
                has_self_ss_tribute = any(
                    a.type in ("SS_SELF_FROM_HAND", "SS_SELF_FROM_GY", "SS_SELF_FROM_HAND_GY")
                    for m, atoms in iter_effect_groups(other, ROW_MAIN) for a in atoms
                )
                tribute_substitute_count += 2 if has_self_ss_tribute else 1
            # 衍生物产量估算：提取SS_TOKEN原子quantity（token_count）
            for m, atoms in iter_effect_groups(other, ROW_MAIN):
                for a in atoms:
                    if a.type == "SS_TOKEN":
                        token_quantities.append(a.quantity)
        
        # 衍生物产量中位数作为representative
        # spec §4.1.1: 对D中每张卡提取TOKEN生成效果的token_count，使用中位数
        if token_quantities:
            sorted_tq = sorted(token_quantities)
            token_representative = sorted_tq[len(sorted_tq) // 2]
        else:
            token_representative = 0.0

        tribute_ease = min(1.0,
            0.2  # P39-4: 下限从0.5降至0.2
            + 0.3 * (extra_normal_count / 40.0)
            + 0.5 * (tribute_substitute_count / 40.0)
            + 0.7 * (token_representative / 2.0)
        )
        _tribute_ease_val = tribute_ease  # 保存供P36重建tribute路径ISD用

        # P39-4新增·隐性机会成本因子（仅适用于通常怪兽或低价值怪兽）
        if card.ctype & TYPE_NORMAL and level >= 5:
            monster_icps = []
            for m in deck:
                if m.ctype & TYPE_MONSTER:
                    icp_val = getattr(m, 'icp_raw', None) or getattr(m, 'conditional_ICP', None) or 0.0
                    monster_icps.append(icp_val)
            if monster_icps:
                sorted_icps = sorted(monster_icps)
                median_icp = sorted_icps[len(sorted_icps) // 2] if sorted_icps else 0.0
                card_icp = getattr(card, 'icp_raw', None) or getattr(card, 'conditional_ICP', None) or 0.0
                if card_icp < median_icp:
                    icp_deficit_ratio = (median_icp - card_icp) / max(median_icp, 0.1)
                    opportunity_discount = max(0.5, 1.0 - icp_deficit_ratio * 0.5)
                    tribute_ease *= opportunity_discount
                    _tribute_ease_val = tribute_ease  # 更新折扣后的值
        
        # 应用tribute_ease到base（仅影响上级召唤路径，自跳路径由后续max覆盖）
        # 按spec: ISD = base + (10.0 - base) × tribute_ease
        # 其中base为未含tribute支援的原始值（Lv5-6=7.0, Lv7-9=4.0, Lv10+=3.0）
        base = base + (10.0 - base) * tribute_ease

    return base, _isd_tribute_base, _tribute_ease_val
from probability_tables import ZONE_OCCUPANCY_PROBS
