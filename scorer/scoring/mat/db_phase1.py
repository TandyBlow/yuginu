from model.card import effect_heads
from model.card import get_trigger_condition

"""db_phase1 — 由 mat.py 拆出(surgery 后切片)"""

from math import comb
import re

from model.card import Card, TriggerCondition, ROW_MAIN, iter_effect_groups_full, all_atoms, meta_value
from database.card_db import TYPE_NORMAL
from utils import clamp

def _db_phase1(card, opp, profile, ctx, score):
    total_threats = ctx["total_threats"]
    # 2. 抗性检测 (§6.1: 免疫/抗性→bypass_value)
    immunities = 0
    for a in all_atoms(card, ROW_MAIN):
        at = a.type or ""
        if at == "UNAFFECTED_BY_EFFECTS":
            immunities += 1
            score += 2.0  # spec: IMMUNE_ALL_EFFECTS → 2.0
        elif at == "IMMUNE_ACTIVATED_EFFECTS":
            immunities += 1
            score += 1.5  # spec: IMMUNE_ACTIVATED_EFFECTS → 1.5
        elif at == "TARGET_IMMUNE" or at == "TARGET_IMMUNE_CANNOT_BE_TARGETED":
            immunities += 1
            score += 1.5  # spec: TARGET_IMMUNE → 1.5 (fix: was 1.2)
        elif at == "EFFECT_DESTROY_IMMUNE":
            immunities += 1
            score += 1.0  # spec: DESTROY_IMMUNE_EFFECT → 1.0 (fix: was 1.5)
        elif at == "BANISH_IMMUNE":
            immunities += 1
            score += 1.0  # spec: BANISH_IMMUNE → 1.0
        elif at == "BATTLE_DESTROY_IMMUNE":
            immunities += 1
            score += 0.8
        elif at == "UNAFFECTED_BY_SPECIFIC_CARD":
            immunities += 1
            score += 0.6
        elif at == "TRIBUTE_IMMUNE":
            immunities += 1
            score += 0.5
        elif at == "CONTROL_IMMUNE":
            immunities += 1
            score += 0.25

    # 3. 代破 = 软阻抗绕过 (§6.1: DESTROY_SUBSTITUTE)
    # spec: 仅当对手干扰是"破坏"类时代破才贡献DB值
    has_sub_trigger = any(get_trigger_condition(m) == TriggerCondition.PASSIVE_SUBSTITUTE for m in effect_heads(card, ROW_MAIN))
    has_sub_atom = any(a.type and (a.type.startswith("DESTROY_SUBSTITUTE")) for a in all_atoms(card, ROW_MAIN))
    if (has_sub_trigger or has_sub_atom) and profile["destroy_count"] > 0:
        remaining_uses = 2  # 默认新上场代破次数=2
        for m, full, _ in iter_effect_groups_full(card, ROW_MAIN):
            if get_trigger_condition(full) == TriggerCondition.PASSIVE_SUBSTITUTE:
                for c in meta_value(full, 'COSTS', []):
                    if hasattr(c, 'quantity') and c.quantity:
                        remaining_uses = max(remaining_uses, c.quantity)
        if remaining_uses >= 1:
            score += 1.0  # spec: bypass_value = max(... , 1.0)

    # 4. 手坑检测 — C能否从手卡发动（最佳DB方式）
    has_hand_activation = any(
        (meta_value(full, 'FROM_HAND_ACTIVATION', None) or {}).get('mentions_hand')
        and meta_value(full, 'SPELL_SPEED', 1) >= 2
        for m, full, _ in iter_effect_groups_full(card, ROW_MAIN)
    )
    if has_hand_activation: score += 1.5

    # 5. 反制免疫（ANTI_CHAIN）
    has_anti_chain = any(a.type == "ANTI_CHAIN" for a in all_atoms(card, ROW_MAIN))
    if has_anti_chain: score += 2.0

    # 6. 通常怪兽 P38修复：效果无效化对此卡无意义→不加分不扣分
    # spec §6.1 P38: "没有效果可被无效"是中性非适用性，不等于获得主动免疫
    # 对局相性在§6.4 MAT环境修正因子中单独建模
    if card.ctype & TYPE_NORMAL:
        pass  # 中性处理

    # 7. 对手威胁密度修正
    if total_threats > 20: score -= 1.5
    elif total_threats > 10: score -= 0.5
    elif total_threats < 5: score += 1.0

    # 8. 对手有反击陷阱→更难绕过
    if profile["has_counter_trap"]:
        score -= 0.5

    # P28-ISSUE-4: 死后拉怪补偿威慑（§6.1 On-Destruction Compensation）
    # spec: 仅当对手有破坏类干扰时，死后补偿才贡献DB值
    compensation_value = 0.0
    found_on_destruction_compensation = False
    has_destroy_threat = profile["destroy_count"] > 0
    if has_destroy_threat:
        for m, full, atoms in iter_effect_groups_full(card, ROW_MAIN):
            if get_trigger_condition(full) in (
                TriggerCondition.ON_DESTROYED,
                TriggerCondition.ON_EFFECT_DESTROYED,
                TriggerCondition.ON_BATTLE_DESTROYED,
                TriggerCondition.ON_DESTROYED_BY_OPPONENT,
                TriggerCondition.ON_DESTROYED_BY_OPPONENT_EFFECT,
                TriggerCondition.ON_SENT_TO_GY,
            ):
                for a in atoms:
                    if a.type and a.type in (
                        "SS_FROM_DECK", "SS_SELF_FROM_DECK",
                        "SS_FROM_GY", "SS_SELF_FROM_GY",
                        "SS_FROM_BANISH", "SS_SELF_FROM_BANISH",
                        "SS_FROM_HAND", "SS_SELF_FROM_HAND",
                        "SEARCH_EXACT_NAME", "SEARCH_ARCHETYPE", "SEARCH_ANY_CARD",
                    ):
                        found_on_destruction_compensation = True
                        val = (a.base_value or 0) * (a.quality_multiplier or 1.0) * 0.30
                        compensation_value += val
                        break
        if found_on_destruction_compensation:
            card.has_on_destruction_compensation = True
        if compensation_value > 0:
            score += min(compensation_value, 2.0)  # 上限2.0
        else:
            # fallback: 使用旧版简单检测（仅当对手有破坏威胁时）
            has_float = any(
                get_trigger_condition(full).name in ('ON_DESTROYED','ON_SENT_TO_GY','ON_BANISHED','ON_TRIBUTED')
                and any(a.type and a.type.startswith('SS_') for a in atoms)
                for m, full, atoms in iter_effect_groups_full(card, ROW_MAIN)
            )
            if has_float: score += 0.6
    return score
