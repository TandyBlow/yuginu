"""isd_extensions.tribute — 由 split_isd_extensions.py 从 isd_extensions.py 逐字切出。"""

from database.card_db import TYPE_MONSTER, TYPE_SPELL
from utils import clamp
from model.card import Card, TriggerCondition, AtomEffect, TargetOwner, declaration_first_name, ROW_MAIN, iter_effect_groups_full, meta_value
import re

from .tribute_helpers import calculate_tribute_feasibility, extract_banish_alternative_condition, count_qualifying_monsters_in_GY

def tribute_accessibility(card: Card, deck: list[Card]) -> float:
    """
    解放素材可达性 (spec §4.1.1 tribute_accessibility):
    基于 calculate_tribute_feasibility 计算单一通道（手卡·场上解放）的可达性。
    返回 [0.0, 1.0]。
    """
    required_level = card.clevel or 4
    return calculate_tribute_feasibility(required_level, deck)


def tribute_accessibility_by_atk_def(card: Card, deck: list[Card]) -> float:
    """
    基于ATK+DEF分布的解放素材可达性（SUMMON_RULE场景专用）。
    spec §4.1.1 line 8302-8305:
    - 扫描D中怪兽的ATK+DEF分布以估算N_expected
    - 若D中有高ATK/DEF怪兽（≥2500）→N_expected可能降低→tribute_accessibility提高
    """
    qualifying = [
        m for m in deck
        if m.ctype & TYPE_MONSTER
        and (m.catk is not None or m.cdef is not None)
    ]
    if not qualifying:
        return 0.0
    
    # 按ATK+DEF总和从高到低排序
    sorted_by_stat = sorted(
        qualifying,
        key=lambda m: max(m.catk or 0, 0) + max(m.cdef or 0, 0),
        reverse=True
    )
    
    cumulative_stat = 0
    count = 0
    # 估算所需总ATK+DEF阈值（默认10000，参考万物创世龙示例）
    # 若card有COST_TRIBUTE_THRESHOLD，取其threshold_value
    threshold = 10000  # 默认阈值
    for m, full, _atoms in iter_effect_groups_full(card, ROW_MAIN):
        for cost in meta_value(full, 'COSTS', []):
            if cost.type == "COST_TRIBUTE_THRESHOLD" and cost.threshold_converge is not None:
                threshold = max(threshold, cost.threshold_converge.threshold_value)
    
    for m in sorted_by_stat:
        stat = max(m.catk or 0, 0) + max(m.cdef or 0, 0)
        cumulative_stat += stat
        count += 1
        if cumulative_stat >= threshold:
            break
    
    if cumulative_stat < threshold:
        # 全部怪兽凑齐也不够阈值
        # 若D中有高ATK/DEF怪兽（≥2500）→ 部分可用
        high_stat_count = sum(
            1 for m in qualifying
            if (m.catk or 0) >= 2500 or (m.cdef or 0) >= 2500
        )
        if high_stat_count >= 3:
            return 0.4  # 有足够高攻辅助
        return 0.2
    
    # 3只以下解放=容易，否则=困难
    tribute_feasibility = 1.0 if count <= 3 else 0.6
    # 密度因子
    density_factor = min(1.0, len(qualifying) / 10.0)
    # 高ATK/DEF加成
    high_stat_ratio = sum(
        1 for m in qualifying
        if (m.catk or 0) >= 2500 or (m.cdef or 0) >= 2500
    ) / max(len(qualifying), 1)
    high_stat_bonus = min(0.2, high_stat_ratio * 0.3)
    
    return min(1.0, tribute_feasibility * density_factor + high_stat_bonus)


def tribute_accessibility_dual_channel(
    card: Card, deck: list[Card], ritual_spell: Card | None = None
) -> float:
    """
    P41-5 双通道解放资源 (spec §4.1.1 tribute_accessibility_dual_channel):
    对于仪式魔法提供两条解放路径的情况，
    取两条通道的最优可达性作为 tribute_accessibility。

    参数:
        card: 仪式怪兽
        deck: 卡组
        ritual_spell: 对应的仪式魔法卡（可选，未提供则从 deck 中查找）
    """
    # === 通道A：手卡·场上怪兽解放（原逻辑） ===
    channel_A = calculate_tribute_feasibility(card.clevel or 4, deck)

    # === 通道B：墓地除外替代（从仪式魔法文本检测） ===
    channel_B = 0.0

    # 查找仪式魔法
    rsr = declaration_first_name(card, "RITUAL_SPELL_REQUIRED")
    if ritual_spell is None and rsr:
        for other in deck:
            if (rsr in other.cname
                    and other.ctype & TYPE_SPELL):
                ritual_spell = other
                break

    if ritual_spell is not None:
        ritual_text = ritual_spell.desc if hasattr(ritual_spell, 'desc') else (ritual_spell.cdesc or '')
        # Spec §4.1.1 检测正则 (line 8202-8204):
        # r'(?:作为解放|作为祭品)的代替而?把.{0,20}(?:墓地|除外).{0,10}除外'
        has_banish_alternative = re.search(
            r'(?:作为解放|作为祭品)的代替而?把.{0,20}(?:墓地|除外).{0,10}除外',
            ritual_text
        ) is not None

        if has_banish_alternative:
            banish_scope = extract_banish_alternative_condition(ritual_text)
            qualifying_in_gy = count_qualifying_monsters_in_GY(deck, banish_scope)

            if qualifying_in_gy >= 1 and len(deck) > 0:
                banish_feasibility = min(1.0, qualifying_in_gy / max(1, len(deck) * 0.25))
                channel_B = banish_feasibility * 0.85

    # 双通道取max
    tribute_accessibility_val = max(channel_A, channel_B)

    # 双通道共存时的额外加成（灵活性溢价）
    if channel_A > 0 and channel_B > 0:
        tribute_accessibility_val = min(1.0, tribute_accessibility_val + 0.05)

    # P39-4: 双通道机会成本减免（spec §4.1.1 / 联动P39-4）
    # 当channel_B（墓地除外替代）可用且优于channel_A时，
    # 解放素材的机会成本降低——因墓地资源不占用通召权且已在墓地中"闲置"。
    # 减免规则：若channel_B > channel_A → opportunity_discount = max(0.75, original_discount)
    # 即机会成本惩罚最多减25%。
    # original_discount默认0.5（已应用50%折扣的中间值），
    # 使机会折扣至少提升到75%（惩罚最高减25%）。
    if channel_B > channel_A:
        original_discount = 0.5  # 默认中间折扣水平
        opportunity_discount = max(0.75, original_discount)
        # 惩罚减免增量 = opportunity_discount - original_discount
        # 最大0.25（当original=0.5时），映射到ta: 0.25×0.2=0.05
        penalty_reduction = opportunity_discount - original_discount
        ta_boost = penalty_reduction * 0.2
        tribute_accessibility_val = min(1.0, tribute_accessibility_val + ta_boost)

    return tribute_accessibility_val
