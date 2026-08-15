"""isd_extensions.summon_method — 由 split_isd_extensions.py 从 isd_extensions.py 逐字切出。"""

from database.card_db import TYPE_MONSTER, TYPE_TUNER
from utils import clamp
from model.card import Card, TriggerCondition, AtomEffect, TargetOwner, ROW_MAIN, iter_effect_groups_full
from database.card_db import TYPE_FUSION, TYPE_SYNCHRO, TYPE_XYZ, TYPE_LINK
import re

def calculate_summon_method_availability(card: Card, deck: list[Card]) -> float:
    """
    计算额外卡组怪兽的召唤方式可用性（spec §4.1.2）:
    针对融合/同调/超量/链接怪兽，分别检查D中是否满足该类召唤的素材条件。

    返回值 ∈ [0.0, 1.5]，值越大表示该召唤方式在D中越容易满足。
    非额外卡组怪兽返回0.0。
    """
    if not (card.ctype & (TYPE_FUSION | TYPE_SYNCHRO | TYPE_XYZ | TYPE_LINK)):
        return 0.0

    import re
    availability = 0.0

    if card.ctype & TYPE_FUSION:
        # --- 融合 ---
        # 自身有"把自己场上...送入墓地...从额外卡组特殊召唤（视为融合召唤）"效果
        has_self_fusion = any(
            a.type == 'SS_SELF_FROM_EXTRA_DECK' or a.type == 'SELF_FUSION'
            for _, _, atoms in iter_effect_groups_full(card, ROW_MAIN)
            for a in atoms
        )
        # 也检查效果文本中的自融合模式
        if not has_self_fusion:
            et = card.cdesc or ''
            has_self_fusion = bool(re.search(
                r'(?:把自己场上|从自己场上).{0,30}(?:送入墓地|解放).{0,30}(?:从额外卡组特殊召唤|从额外卡组.*特殊召唤)',
                et
            )) and '视为融合召唤' in et
        if has_self_fusion:
            availability = 1.0  # spec: self-fusion → availability = 1.0

    elif card.ctype & TYPE_SYNCHRO:
        # --- 同调 ---
        target_level = card.clevel or 0
        if target_level > 0:
            # 统计D中的调整怪兽及其等级
            tuners_in_D = [
                m for m in deck
                if m.ctype & TYPE_MONSTER and bool(m.ctype & TYPE_TUNER) and m.clevel is not None
            ]
            non_tuners_in_D = [
                m for m in deck
                if m.ctype & TYPE_MONSTER and not bool(m.ctype & TYPE_TUNER) and m.clevel is not None
            ]
            if tuners_in_D and non_tuners_in_D:
                # 检查能否凑出目标等级
                combos = 0
                for tuner in tuners_in_D:
                    for non_tuner in non_tuners_in_D:
                        if tuner.clevel + non_tuner.clevel == target_level:
                            combos += 1
                # 每种组合 +0.05（上限+0.5）
                availability += min(combos * 0.05, 0.5)

            # 有能从卡组/手卡拉出调整的卡 → +0.1 each
            tuner_pullers = 0
            for other in deck:
                if other.cname == card.cname:
                    continue
                for _, _, atoms in iter_effect_groups_full(other, ROW_MAIN):
                    for a in atoms:
                        if a.type and a.type.startswith('SS_FROM_'):
                            # 检查scope是否为调整怪兽
                            for sg in (a.scopes_groups or []):
                                for s in sg:
                                    if s.scope_type == 'TUNER' or (
                                        s.scope_type == 'MONSTER_CARD_TYPE_SINGLE'
                                        and s.value == 'TUNER'
                                    ):
                                        tuner_pullers += 1
                                        break
                                else:
                                    continue
                                break
            # 也检查效果文本中是否含"调整"关键词的特召
            for other in deck:
                if other.cname == card.cname:
                    continue
                ot = other.cdesc or ''
                if re.search(r'调整.{0,10}(?:特殊召唤|从卡组|从手卡)', ot):
                    tuner_pullers += 1
            availability += tuner_pullers * 0.1

        availability = min(availability, 1.5)

    elif card.ctype & TYPE_XYZ:
        # --- 超量 ---
        target_rank = card.crank or 0
        if target_rank > 0:
            # 统计D中每个等级的怪兽数量
            level_counts: dict[int, int] = {}
            for m in deck:
                if m.ctype & TYPE_MONSTER and m.clevel is not None:
                    level_counts[m.clevel] = level_counts.get(m.clevel, 0) + 1
            count_at_rank = level_counts.get(target_rank, 0)
            # 若目标Rank = L 且 count(L) ≥ 3 → +0.3
            if count_at_rank >= 3:
                availability += 0.3

        # 有"叠光"类效果的卡 → +0.4
        has_overlay_effect = False
        for other in deck:
            if other.cname == card.cname:
                continue
            ot = other.cdesc or ''
            if re.search(r'(?:叠放|重叠).{0,10}(?:超量召唤|XYZ召唤)', ot):
                has_overlay_effect = True
                break
            if re.search(r'升阶魔法|RUM|Rank.?Up', ot, re.IGNORECASE):
                has_overlay_effect = True
                break
        if has_overlay_effect:
            availability += 0.4

        availability = min(availability, 1.5)

    elif card.ctype & TYPE_LINK:
        # --- 链接 ---
        # 计算D中所有卡的"单卡产场值"（SS + TOKEN），取中位数
        field_values: list[float] = []
        for other in deck:
            val = 0.0
            for _, _, atoms in iter_effect_groups_full(other, ROW_MAIN):
                for a in atoms:
                    if a.type == 'SS_TOKEN':
                        val += a.quantity if hasattr(a, 'quantity') and a.quantity else 1.0
                    elif a.type and a.type.startswith('SS_'):
                        val += 1.0  # 每张特召卡至少贡献1场值
            field_values.append(val)

        if field_values:
            sorted_vals = sorted(field_values)
            n = len(sorted_vals)
            median = sorted_vals[n // 2] if n % 2 == 1 else (
                sorted_vals[n // 2 - 1] + sorted_vals[n // 2]
            ) / 2.0
            # 若中位数 ≥ 2 → +0.3；≥ 3 → +0.5
            if median >= 3.0:
                availability += 0.5
            elif median >= 2.0:
                availability += 0.3

        availability = min(availability, 1.5)

    return availability


# ===== §4.1.2.2: 素材可达性 (Material Reachability) =====
