"""state_material_estimates — 由 probability_tables.py 拆出(逐字)"""

from database.card_db import TYPE_MONSTER
from registry.atom_catalog import ATOM_BASE_VALUES as _CATALOG_BASE_VALUES, ATOM_CATALOG
from utils import clamp, lookup_norm, estimate_variable_cost as _estimate_variable_cost
from database.card_db import TYPE_EFFECT, TYPE_NORMAL, TYPE_FUSION, TYPE_SYNCHRO, TYPE_XYZ, TYPE_LINK, TYPE_RITUAL, TYPE_PENDULUM

def estimate_P_state(state_condition: str, deck: list | None = None) -> float:
    """按发动状态条件类别查表估算 P_state（发动时刻该状态成立的概率）。

    类别由 parser 分类（MUTUAL_LINKED/EXTRA_LINKED/ATTRIBUTE_ON_FIELD[:属性]/UNCLASSIFIED），
    替代旧签名（condition_text 原文）。deck 分支保留供 deck 可得时的精确估算。
    公式见 spec §发动时状态条件概率 P(co-linked) 的默认估算模型（P22新增）。
    """
    if state_condition == 'MUTUAL_LINKED':
        # 互相连接状态 = 该链接怪兽与另一只链接怪兽的箭头互相指向
        # 需要场上至少有2只链接怪兽且它们的箭头双向对齐
        if deck:
            link_count = sum(1 for c in deck if c.card_type_name == 'MONSTER' and getattr(c, 'link_arrow_count', 0) > 0)
        else:
            link_count = 3  # 无deck时用保守默认值
        if link_count >= 5:
            return 0.55  # 链接密度高，互相连接概率提高
        elif link_count >= 3:
            return 0.40  # 中等链接密度
        elif link_count >= 1:
            return 0.25  # 低链接密度
        else:
            return 0.15  # D中无其他链接怪兽，几乎不可能互相连接
    if state_condition == 'EXTRA_LINKED':
        return 0.10  # 额外连接状态极罕见（需3只以上链接怪兽的特定排列）
    if state_condition.startswith('ATTRIBUTE_ON_FIELD'):
        # 属性条件：估算 D 中该属性怪兽的密度（类别串带 :属性 后缀，供 deck 分支使用）
        if deck:
            attr = state_condition.split(':', 1)[1] if ':' in state_condition else ''
            if attr:
                count = sum(1 for c in deck if getattr(c, 'cattr', '') == attr)
                arch_density = count / max(len(deck), 1)
                return min(1.0, 0.30 + 0.40 * min(arch_density, 1.0))
        return 0.35
    return 0.35  # UNCLASSIFIED/未知 → 通用默认值


# ===== P22: 素材条件概率 P_material 默认估算模型 =====


def estimate_P_material(material_condition: str, deck: list | None = None) -> float:
    """根据素材条件文本和卡组估算 P_material（素材条件满足的概率）
    
    P_material = D 中满足 material_condition 的怪兽密度
    无 D 信息时返回 0.30（默认保守估计）
    支持指定卡名条件（「XX」），返回 0.50（D中有该卡）/ 0.65（有自身特召能力）/ 0.05（无该卡）
    """
    if not material_condition or not deck:
        return 0.30

    # 指定卡名条件（「XX」）——来自ConditionalEffectGrant
    import re as _re
    card_name_match = _re.search(r'「([^」]+)」', material_condition)
    if card_name_match:
        target_name = card_name_match.group(1)
        # 查找D中是否存在该卡名的卡
        matching_cards = [c for c in deck if getattr(c, 'cname', '') == target_name]
        if not matching_cards:
            return 0.05  # 极低概率（D中没有该指定素材卡）
        # 检查该卡是否有自身特召能力
        has_self_summon = False
        for c in matching_cards:
            for e in getattr(c, 'ceffects', []):
                tc = getattr(e, 'trigger_condition', None)
                if tc is not None:
                    tc_name = tc.name if hasattr(tc, 'name') else str(tc)
                    self_summon_types = {
                        'IGNITION', 'IGNITION_FROM_HAND',
                        'CONDITIONAL_IGNITION_FROM_HAND',
                        'CONDITIONAL_IGNITION_FROM_GY',
                        'CONDITIONAL_IGNITION_FROM_HAND_GY',
                        'CONDITIONAL_IGNITION_FROM_BANISH',
                        'CONDITIONAL_IGNITION_FROM_PENDULUM_ZONE',
                        'SELF_SPECIAL_SUMMONS_EXACT_NAME',
                    }
                    if tc_name in self_summon_types:
                        has_self_summon = True
                        break
            if has_self_summon:
                break
        return 0.65 if has_self_summon else 0.50  # 自身特召能力降低了凑素材的门槛

    # 从 material_condition 提取约束，过滤 D 计算密度
    # 支持常见模式：属性条件/卡类型条件/种族条件，复杂约束返回默认值
    filtered = list(deck)

    # 属性过滤（如"水属性"）
    attrs = ['光', '暗', '地', '水', '炎', '风', '神']
    for a in attrs:
        if a in material_condition and '属性' in material_condition:
            filtered = [c for c in filtered if getattr(c, 'cattr', '') == a]
            break

    # 卡类型过滤
    if '效果怪兽' in material_condition:
        filtered = [c for c in filtered if (c.ctype & TYPE_EFFECT)
                    and not (c.ctype & (TYPE_FUSION | TYPE_SYNCHRO | TYPE_XYZ | TYPE_LINK | TYPE_RITUAL | TYPE_PENDULUM))]
    elif '通常怪兽' in material_condition:
        filtered = [c for c in filtered if c.ctype & TYPE_NORMAL]
    elif '怪兽' in material_condition:
        filtered = [c for c in filtered if c.ctype & TYPE_MONSTER]

    if not filtered:
        return 0.05  # 极低概率

    density = len(filtered) / max(len(deck), 1)
    return max(0.05, min(0.95, density))


# ===== §4.1.3: 区域占用概率（隐式条件扣分用·spec line 9004-9006） =====
