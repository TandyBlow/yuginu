from model.card import get_trigger_condition

"""vul_phaseB — 由 mat.py 拆出(surgery 后切片)"""

from database.card_db import TYPE_MONSTER, TYPE_PENDULUM
from math import comb
import re

from model.card import Card, TriggerCondition, ROW_MAIN, iter_effect_groups_full, all_atoms, meta_value
from utils import clamp

def _vul_phaseB(card, opp, profile, ctx, score):
    is_ignition_only = ctx["is_ignition_only"]
    # 3. DEF安全度 —— IGNITION豁免：跳过（DEF不影响已兑现效果）
    if not is_ignition_only:
        if card.def_value and card.def_value >= 2500: score += 1.2
        elif card.def_value and card.def_value >= 2000: score += 0.7

    # 4. 抗性
    for a in all_atoms(card, ROW_MAIN):
        at = a.type or ""
        if "IMMUNE" in at: score += 0.8

    # 5. 代破
    has_sub = any(get_trigger_condition(full) == TriggerCondition.PASSIVE_SUBSTITUTE for _, full, _ in iter_effect_groups_full(card, ROW_MAIN))
    if has_sub: score += 1.0

    # P47新增·FIX-5·自愿牺牲VUL修正（self_sacrifice_vul_modifier）
    # 当C的代破动作是自身解放/送墓/除外时，C的脆弱性因自愿牺牲倾向而获得正向修正
    self_sacrifice_vul_modifier = 0.0
    sacrifice_subtypes = {"DESTROY_SUBSTITUTE_SEND_SELF", "DESTROY_SUBSTITUTE_TRIBUTE_SELF", "DESTROY_SUBSTITUTE_BANISH_SELF", "DESTROY_SUBSTITUTE_DETACH"}
    metas_main = [full for _, full, _ in iter_effect_groups_full(card, ROW_MAIN)]
    for _, full, atoms in iter_effect_groups_full(card, ROW_MAIN):
        for a in atoms:
            if a.type in sacrifice_subtypes:
                # 检测因果链：代破动作 → 触发C的另一正面效果
                casual_chain_detected = False
                for other_full in metas_main:
                    if other_full is full:
                        continue
                    if a.type == "DESTROY_SUBSTITUTE_TRIBUTE_SELF" and get_trigger_condition(other_full) == TriggerCondition.ON_TRIBUTED:
                        casual_chain_detected = True
                    if a.type == "DESTROY_SUBSTITUTE_SEND_SELF" and get_trigger_condition(other_full) in (TriggerCondition.ON_SENT_TO_GY, TriggerCondition.ON_DESTROYED):
                        casual_chain_detected = True
                    if a.type == "DESTROY_SUBSTITUTE_BANISH_SELF" and get_trigger_condition(other_full) in (TriggerCondition.ON_BANISHED, TriggerCondition.ON_BANISHED_FROM_FIELD):
                        casual_chain_detected = True
                self_sacrifice_vul_modifier = 0.30
                if casual_chain_detected:
                    self_sacrifice_vul_modifier += 0.20
                break
        if self_sacrifice_vul_modifier > 0:
            break
    if self_sacrifice_vul_modifier > 0:
        score += self_sacrifice_vul_modifier
        score = min(10.0, score)

    # P47-SYSFIX-GAP13: 光环怪兽死亡连锁反应——C是光环怪兽时，死亡影响全队
    for m, full, atoms in iter_effect_groups_full(card, ROW_MAIN):
        if get_trigger_condition(full) == TriggerCondition.PASSIVE:
            for a in atoms:
                if a.protection_target in ("SCOPE_OTHERS", "SCOPE_ALL"):
                    # 光环怪兽战略价值高→对手优先去除→VUL降低
                    score -= 0.8  # 战略级脆弱性
                    break

    # P39-8/P60: 通用墓地脆弱性评估 + 增强版（核心效果在墓地触发的怪兽）
    # 若核心效果（最高价值atom）的trigger_condition来自GY触发集，
    # 使用增强版公式：gy_vul = max(0, 10 - gy_threat_base × 5)
    from probability_tables import GENERIC_GY_THREAT_LEVELS
    if card.ctype & TYPE_MONSTER:
        # 计算对手有至少1张墓地干扰卡的概率（使用乘积公式，spec §P39-8）
        P_none = 1.0
        for p in GENERIC_GY_THREAT_LEVELS.values():
            P_none *= (1.0 - p)
        P_any_gy_threat = 1.0 - P_none  # ≈ 0.69

        # 增强版（P60）：检测核心效果是否在墓地触发
        # 核心效果 = 所有效果中base_value最高的atom所在effect
        gy_core_triggers = {TriggerCondition.ON_DESTROYED, TriggerCondition.ON_EFFECT_DESTROYED,
                            TriggerCondition.ON_SENT_TO_GY, TriggerCondition.ON_BANISHED}
        has_gy_core_effect = False
        if any(card.ceffects):
            best_val = -1.0
            best_tc = None
            for m, full, atoms in iter_effect_groups_full(card, ROW_MAIN):
                for a in atoms:
                    if a.is_multiplier:
                        continue  # 乘数原子非真实动作价值
                    if a.base_value > best_val:
                        best_val = a.base_value
                        best_tc = get_trigger_condition(full)
            if best_tc is not None and best_tc in gy_core_triggers:
                has_gy_core_effect = True

        base_gy_threat = P_any_gy_threat

        if has_gy_core_effect:
            # 增强版：核心效果在墓地触发 → 使用spec公式
            # gy_threat_base = 0.3 × P(对手有墓地干扰卡)
            gy_threat_base = 0.3 * P_any_gy_threat
            gy_vul = max(0.0, 10.0 - gy_threat_base * 5.0)
            # 将score对齐到增强版公式结果
            # 当前score已含ATK/抗性/代破等调整，取其与gy_vul的加权：
            # 场上VUL≈10（几乎无脆弱性），最终VUL = min(场上VUL, 墓地VUL) ≈ gy_vul
            # 保守：以gy_vul为主，保留score中抗性/代破等正面调整的50%
            pos_adjustments = max(0.0, score - 5.0) if score > 5.0 else 0.0
            score = gy_vul + pos_adjustments * 0.5
            # 跳过后续通用gy脆弱性（已通过增强公式处理）
        else:
            # 检查C在墓地中是否有保护效果
            has_gy_protection = False
            for m, full, atoms in iter_effect_groups_full(card, ROW_MAIN):
                for a in atoms:
                    if a.type and (a.type.startswith("DESTROY_SUBSTITUTE") or a.type in ("BANISH_IMMUNE", "IMMUNE_ACTIVATED_EFFECTS")):
                        if meta_value(full, 'ACTIVATION_SOURCE', None) == 'GY':
                            has_gy_protection = True
                            break
                        # 墓地中也能适用的保护
                        tc_name = get_trigger_condition(full).name if hasattr(get_trigger_condition(full), 'name') else str(get_trigger_condition(full))
                        if tc_name in ("PASSIVE", "PASSIVE_SUBSTITUTE"):
                            has_gy_protection = True
                            break
            if has_gy_protection:
                base_gy_threat *= 0.4  # 有保护时威胁降低60%
            # 根据ATK/DEF调整——高ATK怪兽在墓地是对方苏生目标
            if card.catk and card.catk >= 2500:
                base_gy_threat += 0.3
            # 有效果在墓地中发动的怪兽→对手更谨慎
            has_grave_activate = any(
                meta_value(full, 'ACTIVATION_SOURCE', None) == 'GY'
                for _, full, _ in iter_effect_groups_full(card, ROW_MAIN)
            )
            if has_grave_activate:
                base_gy_threat *= 0.7  # 对手不敢随意送墓
            # 灵摆怪兽特殊处理：离场去额外→免疫墓地干扰
            if card.ctype & TYPE_PENDULUM:
                base_gy_threat = 0.0
            # spec §6.3 P39-8: base_gy_vul = P_any_gy_threat × 2.0（≈1.3）——无保护泛用路径
            gy_vul_penalty = base_gy_threat * 2.0  # 缩放为VUL影响值
            score -= gy_vul_penalty
    return score
