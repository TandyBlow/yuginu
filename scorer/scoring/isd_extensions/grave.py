from model.card import get_trigger_condition

"""isd_extensions.grave — 由 split_isd_extensions.py 从 isd_extensions.py 逐字切出。"""

from utils import clamp

from model.card import Card, TriggerCondition, AtomEffect, TargetOwner, ROW_MAIN, iter_effect_groups_full, meta_value
import re

def grave_vulnerability_bonus(card: Card, deck: list[Card]) -> float:
    """P39-8 通用墓地脆弱性（全怪兽覆盖）
    评估C在墓地中暴露于对手干扰手段的脆弱性。
    返回值是ISD惩罚（负数），脆弱性越高惩罚越大。

    对手可通过以下泛用手段干扰墓地中的任何怪兽：
    1. 墓地除外系（D.D.乌鸦、墓穴的指名者等）→ 将C从墓地除外
    2. 墓地效果无效系（墓穴的指名者、技能抽取等适用墓地的无效类）→ 无效墓地效果
    3. 墓地封锁系（王家之谷等）→ 禁止墓地卡的效果发动/特殊召唤
    """
    if card.card_type_name != 'MONSTER':
        return 0.0

    # 1. 检查C在墓地中是否有保护效果
    has_gy_protection = False
    for m, full, atoms in iter_effect_groups_full(card, ROW_MAIN):
        # 检查原子级保护（DESTROY_SUBSTITUTE在墓地适用等）
        for a in atoms:
            if a.type == 'DESTROY_SUBSTITUTE':
                source_locs = a.source_locations or set()
                if 'GY' in source_locs or 'HAND_GY' in source_locs:
                    has_gy_protection = True
                    break
            if a.type in ('BANISH_IMMUNE', 'IMMUNE_ACTIVATED_EFFECTS'):
                # 墓地中也能适用的保护
                tc_name = get_trigger_condition(full).name if hasattr(get_trigger_condition(full), 'name') else str(get_trigger_condition(full))
                if tc_name in ('PASSIVE', 'PASSIVE_SUBSTITUTE'):
                    has_gy_protection = True
                    break
        if has_gy_protection:
            break
        # 检查效果文本中的墓地保护关键词
        eff_text = (m.effect_text or '') + (m.condition_text or '')
        if any(kw in eff_text for kw in ['不会从墓地除外', '在墓地存在时不能被除外', '不会被除外']):
            has_gy_protection = True
            break

    if has_gy_protection:
        base_gy_vul = 0.5  # 有保护 → 低脆弱
    else:
        # 无保护 → 评估威胁暴露
        # 保守估计：对手有至少1张墓地干扰卡的概率
        from probability_tables import GENERIC_GY_THREAT_LEVELS
        P_any_gy_threat = 1.0
        for p in GENERIC_GY_THREAT_LEVELS.values():
            P_any_gy_threat *= (1.0 - p)
        P_any_gy_threat = 1.0 - P_any_gy_threat
        # P_any_gy_threat ≈ 0.69（约69%的对局中对手有墓地干扰手段）
        base_gy_vul = P_any_gy_threat * 2.0  # → ~1.38

    # 返回负值作为ISD惩罚（脆弱性越高，ISD越低）
    return -base_gy_vul


# §4.2 P39-7: demand_driven_accessibility


def banished_multi_step_isd(card: Card, deck: list[Card]) -> float:
    """PXX/P25-ISSUE-3: 多步出场路径 ISD — 被除外→自身特召

    部分怪兽不通过直接祭品召唤出场，而是依赖
    "触发事件→自身特召"的多步路径。例如：卡从手卡·墓地除外时（代破代价或被对手除外）→
    触发 ON_BANISHED_FROM_HAND_GY → SS_SELF_FROM_BANISH 自身特召。

    spec §4.1.1 P25新增·ISSUE-3修复:
    返回多步路径独立ISD值（而非相对于7.0的增量），
    由调用方与祭品路径ISD取max。
    """
    max_banished_isd = 0.0
    for _m, full, atoms in iter_effect_groups_full(card, ROW_MAIN):
        tc = get_trigger_condition(full)
        if tc in (
            TriggerCondition.ON_BANISHED,
            TriggerCondition.ON_BANISHED_FROM_HAND,
            TriggerCondition.ON_BANISHED_FROM_GY,
            TriggerCondition.ON_BANISHED_FROM_HAND_GY,
            TriggerCondition.ON_BANISHED_FROM_FIELD,
        ):
            has_ss_self_from_banish = any(a.type == 'SS_SELF_FROM_BANISH' for a in atoms)
            if has_ss_self_from_banish:
                from probability_tables import TIMING_WINDOW
                tc_str = tc.name if hasattr(tc, 'name') else str(tc)
                P_banish = TIMING_WINDOW.get(tc_str, 0.30)
                # §4.1.1: banished_isd = 7.0 × P_banish（基础分7.0，条件触发，不需通召/祭品）
                banished_isd = 7.0 * P_banish
                # 若C有效果可将自身除外（如代破代价），P_banish额外提升
                # §4.1.1: if C has DESTROY_SUBSTITUTE_BANISH_SELF atom → banished_isd = min(10.0, banished_isd × 1.5)
                has_destroy_sub_banish_self = any(
                    a.type == 'DESTROY_SUBSTITUTE_BANISH_SELF'
                    for _, _, atoms2 in iter_effect_groups_full(card, ROW_MAIN) for a in atoms2
                )
                has_self_banish_cost = any(
                    c.type in ('COST_BANISH_SELF', 'COST_BANISH_SELF_FROM_FIELD', 'COST_BANISH_SELF_FROM_GY')
                    for m2, full2, _atoms2 in iter_effect_groups_full(card, ROW_MAIN) for c in meta_value(full2, 'COSTS', [])
                )
                if has_destroy_sub_banish_self or has_self_banish_cost:
                    banished_isd = min(10.0, banished_isd * 1.5)
                max_banished_isd = max(max_banished_isd, banished_isd)
    return max_banished_isd
