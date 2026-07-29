"""isd_extensions.xyz_change — 由 split_isd_extensions.py 从 isd_extensions.py 逐字切出。"""

from utils import clamp
from model.card import Card, CardType, MonsterType, Effect, TriggerCondition, AtomEffect, TargetOwner
import re

_XYZ_CHANGE_PATTERNS = [
    re.compile(r'(?:叠放|重叠).{0,10}(?:超量召唤|XYZ召唤)'),
    re.compile(r'以.{0,10}作为超量素材(?:来|进行)超量召唤'),
    re.compile(r'也能把.{0,30}叠放来超量召唤'),
]


def _has_xyz_change_path(card: Card) -> bool:
    """检测卡片是否具有叠放召唤替代路径（spec正则匹配）"""
    text = (card.effect_text or '') + (card.pendulum_effect or '')
    for pattern in _XYZ_CHANGE_PATTERNS:
        if pattern.search(text):
            return True
    # 也检查效果文本中是否包含Rank-Up魔法类模式
    if re.search(r'升阶魔法|RUM|Rank-Up|Rank[ -]?Up', text, re.IGNORECASE):
        return True
    return False


def apply_use_restriction_with_xyz_change_exemption(card: Card, deck: list[Card]) -> None:
    """
    P54-FIX-4: USE_RESTRICTION与XYZ_CHANGE_PATH交互澄清。
    根据OCG规则："在上面重叠来超量召唤"（stack summon）不经过标准超量召唤流程，
    因此"不能作为超量召唤的素材"的USE_RESTRICTION不适用。
    
    副作用：若卡片有叠放召唤替代路径 + 超量素材限制→添加豁免标记。
    """
    if not _has_xyz_change_path(card):
        return
    for effect in card.effects:
        if effect.trigger_condition == TriggerCondition.USE_RESTRICTION:
            if '超量素材' in effect.effect_text or 'XYZ素材' in effect.effect_text:
                # Stack summon bypasses material restriction
                # 豁免：在ISD计算中不因"不能作为超量素材"降低评分
                effect.isd_modifier = 'XYZ_CHANGE_EXEMPT'
    # 同时检查反向：如果C是"被叠放"的目标（底下的怪兽）
    for other in deck:
        if other.name == card.name:
            continue
        if _has_xyz_change_path(other):
            # other可以在card上叠放→card的USE_RESTRICTION同样豁免
            for effect in card.effects:
                if effect.trigger_condition == TriggerCondition.USE_RESTRICTION:
                    if '超量素材' in effect.effect_text or 'XYZ素材' in effect.effect_text:
                        effect.isd_modifier = 'BEING_STACKED_BY_XYZ_CHANGE'


def xyz_change_path_isd(card: Card, deck: list[Card]) -> float:
    """
    P45新增·超量叠放替代ISD路径（GAP-12修复）。
    spec §4.1.2: ISD_XYZ_CHANGE = 9.5（极高出性——不需要凑素材等级，
    仅需场上已有符合条件的超量怪兽）。
    调用方应使用 ISD_ED = max(ISD_ED, ISD_XYZ_CHANGE) 而非加法。
    """
    if not _has_xyz_change_path(card):
        return 0.0
    # 叠放召唤无需素材凑齐，出场门槛极低（≈ISD魔法卡级别）
    return 9.5


def xyz_change_path_bonus(card: Card, deck: list[Card]) -> float:
    """兼容旧接口：返回0.0，实际由xyz_change_path_isd + max()替代"""
    return 0.0

# P45-GAP-COUNTERATK: 指示物驱动动态ATK估算


def counter_atk_estimate(card: Card, deck: list[Card]) -> float:
    has_counter_atk = any(
        re.search(r'攻击力.*指示物', e.effect_text)
        for e in card.effects
    )
    if not has_counter_atk: return 0.0
    # 期望3个指示物 × 典型每指示物300ATK = 900额外ATK
    counter_support = sum(1 for c in deck if any(
        a.type == 'COUNTER_PLACE' for eff in c.effects for a in eff.atoms
    ))
    expected_counters = min(3 + counter_support * 0.5, 6)
    return expected_counters * 0.3  # 每指示物≈0.3 ATK归一化值

# §4.1.2: 超量叠放替代ISD路径


def xyz_overlay_alternative_isd(card: Card, deck: list[Card]) -> float:
    """超量怪兽可以通过叠放在同阶级怪兽上来出场（混沌超量等）"""
    if not (card.monster_type and card.monster_type.name == 'XYZ'): return 0.0
    bonus = 0.0
    for other in deck:
        if other.monster_type and other.monster_type.name == 'XYZ':
            if other.rank == card.rank:
                bonus += 0.6
            elif other.rank and card.rank and abs(other.rank - card.rank) == 1:
                bonus += 0.3  # 阶级差1的叠放（如升阶魔法）
    return min(bonus, 2.0)

# §6.3 P39-8: 墓地脆弱性全怪兽扩展
