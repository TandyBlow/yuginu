from model.card import get_trigger_condition, get_trigger_decl

"""vul_phaseC — 由 mat.py 拆出(surgery 后切片)"""

from database.card_db import TYPE_MONSTER
from math import comb
import re

from model.card import Card, TriggerCondition, ROW_MAIN, iter_effect_groups_full, all_atoms, meta_value
from utils import clamp

def _vul_phaseC1(card, opp, profile, ctx, score):
    is_ignition_only = ctx["is_ignition_only"]
    # 7. P39-6: 零自肃概率期望阈值（排除OPPONENT_ONLY正面封锁）
    has_self_lock = any(
        lock for _, full, _ in iter_effect_groups_full(card, ROW_MAIN)
        for lock in [a.declaration_payload for a in full if a.type == 'SELF_LOCK']
        if lock.scope != 'OPPONENT_ONLY'
    )
    if not has_self_lock:
        score += 0.3  # 无自肃 = 更灵活，对手更难预测

    # 8. P39-1: VUL最优表示形式策略（IGNITION豁免：已兑现效果，不需要）
    # OCG规则 4.2.3.1: 通常召唤时可选攻击/守备表示，最优战斗值=max(ATK,DEF)
    if not is_ignition_only and card.ctype & TYPE_MONSTER:
        atk_val = card.catk or 0
        defense = card.def_value or 0
        optimal_battle_stat = max(atk_val, defense)
        optimal_is_defense = (defense > atk_val)

        # 基于最优战斗值评估战斗脆弱性
        if optimal_battle_stat < 1000:
            stat_vul_penalty = 3.0
        elif optimal_battle_stat < 1500:
            stat_vul_penalty = 2.5
        elif optimal_battle_stat < 2000:
            stat_vul_penalty = 1.5
        elif optimal_battle_stat < 2500:
            stat_vul_penalty = 0.8
        elif optimal_battle_stat < 3000:
            stat_vul_penalty = 0.3
        else:
            stat_vul_penalty = 0.0

        # 守备表示机会成本：无法反击，对手可从容处理
        if optimal_is_defense:
            stat_vul_penalty *= 0.85

        # DEF额外脆弱性：被强制转守的风险
        if not optimal_is_defense and defense > 0 and defense < 1500:
            stat_vul_penalty += min(0.8, (1500 - defense) / 1500)

        # 代破检查：有DESTROY_SUBSTITUTE原子可挡战斗破坏
        for m, full, atoms in iter_effect_groups_full(card, ROW_MAIN):
            if get_trigger_condition(full) == TriggerCondition.PASSIVE_SUBSTITUTE:
                for a in atoms:
                    if a.type and (a.type.startswith("DESTROY_SUBSTITUTE")):
                        stat_vul_penalty *= 0.3
                        break
                break

        score -= stat_vul_penalty  # 降低VUL得分（越脆弱扣分越多）

    # 9. P37: DEFENSIVE_BURDEN — 高ATK/DEF迫使对手消耗效果去除（IGNITION豁免：效果已兑现）
    if not is_ignition_only and card.ctype & TYPE_MONSTER:
        atk_val = card.catk or 0
        defense = card.def_value or 0
        optimal_burden_stat = max(atk_val, defense)
        if optimal_burden_stat >= 3000:
            defensive_burden_bonus = 2.0
        elif optimal_burden_stat >= 2500:
            defensive_burden_bonus = 1.5
        elif optimal_burden_stat >= 2000:
            defensive_burden_bonus = 0.8
        elif atk_val >= 1500:
            defensive_burden_bonus = 0.3
        else:
            defensive_burden_bonus = 0.0
        # DEF防御价值附加
        if defense >= 2500:
            defensive_burden_bonus += 0.8
        elif defense >= 2000:
            defensive_burden_bonus += 0.4
        elif defense >= 1500:
            defensive_burden_bonus += 0.1
        score += defensive_burden_bonus  # 防御负担越高C越安全

    # P29-GAP-4: 条件性保护脆弱性修正（Conditional Protection Vulnerability，完整版）
    # 当 PASSIVE 保护效果依赖于可被破坏/移除的条件（如装备卡、指示物、另一张特定卡在场）时，
    # 保护不是"始终在线"——对手可通过去除该条件来解除保护。
    # 此修正检测并折扣条件性保护的贡献。
    conditional_protection_vul_penalty = 0.0
    protection_atom_prefixes = {"IMMUNE", "DESTROY_SUBSTITUTE", "TRIBUTE_SUBSTITUTE",
                                "BATTLE_DESTROY_IMMUNE", "EFFECT_DESTROY_IMMUNE",
                                "TARGET_IMMUNE", "UNAFFECTED", "CANNOT_BE_ATTACK"}
    for m, full, atoms in iter_effect_groups_full(card, ROW_MAIN):
        if get_trigger_condition(full) in (TriggerCondition.PASSIVE, TriggerCondition.PASSIVE_SUBSTITUTE):
            has_protection_atom = any(
                a.type and (a.type.startswith("IMMUNE") or a.type.startswith("DESTROY_SUBSTITUTE")
                           or a.type in protection_atom_prefixes)
                for a in atoms
            )
            has_extra_immunities = bool(card.parameterized_protections)
            if has_protection_atom or has_extra_immunities:
                # 检测保护是否依赖外部条件
                protection_conditional = False
                conditional_fragility = 1.0
                combined_text = m.condition_text + m.effect_text

                # 检测模式1：装备状态条件——保护以"有「XX」装备"为前提
                if '有「' in combined_text and '」装备' in combined_text:
                    protection_conditional = True
                    conditional_fragility = 0.65

                # 检测模式2：指示物条件——保护以"有X个指示物"为前提
                elif '指示物' in combined_text and any(kw in combined_text for kw in ['有', '放置', '搭载']):
                    protection_conditional = True
                    if '魔力指示物' in combined_text or '武士道指示物' in combined_text:
                        conditional_fragility = 0.55
                    else:
                        conditional_fragility = 0.70

                # 检测模式3：另一张特定卡在场条件
                elif '场上有表侧表示的「' in combined_text or \
                     ('场上有「' in combined_text and '」存在' in combined_text):
                    protection_conditional = True
                    conditional_fragility = 0.50  # 更脆弱，因为依赖的另一张卡可能是怪兽

                # 检测模式4：特定怪兽卡类型在场条件
                elif '有X只以上' in combined_text or '怪兽存在的场合' in combined_text:
                    protection_conditional = True
                    conditional_fragility = 0.75

                # 检测模式5：trigger_constraint非空（通用条件性保护检测）
                elif get_trigger_decl(full).trigger_constraint is not None:
                    protection_conditional = True
                    conditional_fragility = 0.60

                if protection_conditional:
                    # 估算保护效果在ICP中的贡献（基于原子base_value）
                    prot_icp_est = sum(
                        a.base_value for a in atoms
                        if a.base_value and (a.type and (a.type.startswith("IMMUNE")
                                          or a.type.startswith("DESTROY_SUBSTITUTE")
                                          or a.type.startswith("TARGET_IMMUNE")
                                          or a.type.startswith("UNAFFECTED")))
                    ) or 1.0
                    conditional_protection_vul_penalty += (1.0 - conditional_fragility) * prot_icp_est * 2.0

                    # 特殊处理：若C有 EQUIP_TRANSFER 原子，条件可被主动解除
                    has_equip_transfer = any(
                        a.type == "EQUIP_TRANSFER" for a in all_atoms(card, ROW_MAIN)
                    )
                    if has_equip_transfer:
                        conditional_protection_vul_penalty *= 0.70

    if conditional_protection_vul_penalty > 0:
        score = max(0.0, score - conditional_protection_vul_penalty)
    return score
