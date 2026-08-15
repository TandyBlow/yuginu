from model.card import get_trigger_condition, get_trigger_decl

"""db — 由 mat.py 拆出(surgery 后切片)"""

from database.card_db import TYPE_TRAP
from math import comb
import re

from model.card import Card, TriggerCondition, declaration_first_name, ROW_MAIN, ROW_PENDULUM, iter_effect_groups_full, all_atoms, meta_value
from database.card_db import (TYPE_MONSTER, TYPE_NORMAL, TYPE_EFFECT, TYPE_FUSION,
                              TYPE_SYNCHRO, TYPE_XYZ, TYPE_LINK, TYPE_RITUAL, TYPE_PENDULUM,
                              TYPE_COUNTER)
from utils import clamp

from .db_phase1 import _db_phase1
from ._common import _profile_opponent, expected_hand_prob

def _calc_db(card: Card, opp: list[Card]) -> float:
    """C能否绕过对手的阻抗体系"""
    profile = _profile_opponent(opp)
    score = 5.0
    total_threats = profile["handtraps"] + profile["negates"] + profile["removals"] + profile["floodgates"]

    # 1. Spell Speed优势
    max_ss = max((meta_value(full, 'SPELL_SPEED', 1) for _, full, _ in iter_effect_groups_full(card, ROW_MAIN)), default=1)
    score += (max_ss - 1) * 0.8

    # SS3对SS2的绝对优势
    if max_ss == 3:
        score += 1.5

    ctx = {"total_threats": total_threats, "max_ss": max_ss}
    score = _db_phase1(card, opp, profile, ctx, score)
    score = _db_phase2(card, opp, profile, ctx, score)
    score = _db_phase3(card, opp, profile, ctx, score)

    return clamp(score, 0, 10)


# ===== OBB: Opponent Board Breaking (§6.2) =====


def _db_phase2(card, opp, profile, ctx, score):
    max_ss = ctx["max_ss"]
    # === 触发条件本身的DB脆弱性（Trigger Condition Disruption, §6.1 P17修复）===
    for _, full, _ in iter_effect_groups_full(card, ROW_MAIN):
        tc = get_trigger_condition(full)
        if tc in (TriggerCondition.ON_SYNCHRO_SUMMON,
                  TriggerCondition.ON_FUSION_SUMMON,
                  TriggerCondition.ON_XYZ_SUMMON,
                  TriggerCondition.ON_LINK_SUMMON,
                  TriggerCondition.ON_RITUAL_SUMMON,
                  TriggerCondition.ON_PENDULUM_SUMMON,
                  TriggerCondition.ON_SPECIAL_SUMMON):
            for o_card in opp:
                for o_a in all_atoms(o_card, ROW_MAIN):
                    if o_a.type == "NEGATE_SUMMON":
                        if max_ss >= 3:
                            score -= 1.0  # 触发脆弱但可连锁反击
                        else:
                            score -= 1.5  # 触发条件被阻断
                        break

    # === Spell Speed 层级压制（陷阱卡 vs 反击陷阱, §6.1）===
    if card.ctype & TYPE_TRAP and profile["has_counter_trap"]:
        has_immune = any(a.type == "ANTI_CHAIN" for a in all_atoms(card, ROW_MAIN))
        has_neg_immune = any(meta_value(full, 'NEGATION_IMMUNE', False) for _, full, _ in iter_effect_groups_full(card, ROW_MAIN))
        if not has_immune and not has_neg_immune:
            score -= 1.0  # 陷阱卡无法响应反击陷阱

    # === 来源敏感保护（Parameterized Protection, §6.1 P12修复）===
    # 若C的保护是参数化保护，检查source_filter是否覆盖对手卡
    if hasattr(card, 'has_parameterized_protection') and card.has_parameterized_protection:
        if card.parameterized_protections:
            prot = card.parameterized_protections[0]
            # 检查source_filter——若保护仅覆盖特定来源，且对手阻抗不属于该来源，bypass降低
            if prot.source_filter == "EXTRA_DECK_MONSTER":
                # 保护仅针对额外卡组怪兽→主卡组怪兽的阻抗不触发保护
                extra_deck_ratio = sum(1 for c in opp if c.ctype & (TYPE_FUSION | TYPE_SYNCHRO | TYPE_XYZ | TYPE_LINK | TYPE_RITUAL)) / max(len(opp), 1)
                score -= (1.0 - extra_deck_ratio) * 0.5
            elif prot.source_filter == "MAIN_DECK_MONSTER":
                main_deck_ratio = sum(1 for c in opp if (c.ctype & TYPE_MONSTER)
                                      and not (c.ctype & (TYPE_FUSION | TYPE_SYNCHRO | TYPE_XYZ | TYPE_LINK | TYPE_RITUAL))) / max(len(opp), 1)
                score -= (1.0 - main_deck_ratio) * 0.5
            elif prot.source_filter == "OPPONENT_EXTRA_DECK_MONSTER":
                # 精确覆盖对方额外卡组怪兽（spec: bypass_value=1.5）
                # 公式: DB += bypass_value × expected_hand_prob × count_in_O / 3
                bypass_value = 1.5
                # count_in_O: 对方额外卡组怪兽数量
                count_in_O = sum(1 for c in opp if c.ctype & (TYPE_FUSION | TYPE_SYNCHRO | TYPE_XYZ | TYPE_LINK))
                # duration 影响：若保护已过期，bypass 降低
                if prot.duration == "THIS_TURN":
                    bypass_value *= 0.5  # 仅在融合召唤回合有效
                prob = expected_hand_prob(count_in_O, 40, 5)
                score += bypass_value * prob * count_in_O / 3.0
    return score


def _db_phase3(card, opp, profile, ctx, score):
    # P39-6: 零自肃概率期望阈值（排除OPPONENT_ONLY正面封锁）
    has_any_self_lock = any(
        lock for _, full, _ in iter_effect_groups_full(card, ROW_MAIN)
        for lock in [a.declaration_payload for a in full if a.type == 'SELF_LOCK']
        if lock.scope != 'OPPONENT_ONLY'
    )
    if not has_any_self_lock and profile["negates"] >= 3:
        score += 0.8  # 无自肃+对方有阻抗→C可灵活应对

    # P47-SYSFIX-GAP17: 主动干扰能力——C对对手施加阻抗的能力
    # 检测C是否具有对手回合的响应的去除/无效效果
    from probability_tables import TRIGGER_SUBJECT_SURPRISE_PREMIUM
    active_disruption = 0.0
    for row in (ROW_MAIN, ROW_PENDULUM):
        for m, full, atoms in iter_effect_groups_full(card, row):
            if meta_value(full, 'SPELL_SPEED', 1) >= 2:
                # P56-ARCH-2/FIX-7: 根据触发主语类型确定惊喜溢价
                if get_trigger_decl(full).trigger_subject is not None:
                    subj_key = get_trigger_decl(full).trigger_subject.name if hasattr(get_trigger_decl(full).trigger_subject, 'name') else str(get_trigger_decl(full).trigger_subject)
                    surprise_premium = TRIGGER_SUBJECT_SURPRISE_PREMIUM.get(subj_key, 1.0)
                else:
                    surprise_premium = 1.0
                for a in atoms:
                    at = a.type or ""
                    # 对方回合响应型去除（P56-ARCH-2/FIX-7: 触发主语检测扩展—同时接受"其他卡"）
                    if at in ("DESTROY", "BANISH", "BANISH_FACEDOWN", "SPIN", "BOUNCE",
                              "TRIBUTE", "SEND_TO_GY", "DESTROY_MASS", "BOUNCE_MASS"):
                        # P56-ARCH-2: 触发文本含"对方"或"其他卡"→主动干扰+1.0
                        if ('对方' in (m.condition_text + m.effect_text) or
                            '其他卡' in (m.condition_text + m.effect_text) or
                            '另外的' in (m.condition_text + m.effect_text)):
                            active_disruption += 1.0 * surprise_premium
                    # 对方回合无效效果
                    if at.startswith("NEGATE"):
                        active_disruption += 1.5 * surprise_premium
    score += min(active_disruption, 2.5)

    # === P41-11新增·仪式召唤出场前干扰窗口（Pre-Summon Disruption Window） ===
    # 仪式召唤是多阶段过程：发动仪式魔法→支付cost→仪式召唤，
    # 任一阶段被反制则C无法出场。当前DB仅评估"C在场时的贯穿力"。
    if card.ctype & TYPE_RITUAL and declaration_first_name(card, "RITUAL_SPELL_REQUIRED"):
        # 对手有NEGATE_SUMMON或NEGATE_ACTIVATION效果且spell_speed≥3 → 可反制仪式召唤
        ritual_interference_count = 0
        for o_card in opp:
            for o_m, o_full, o_atoms in iter_effect_groups_full(o_card, ROW_MAIN):
                for o_a in o_atoms:
                    if o_a.type in ("NEGATE_SUMMON", "NEGATE_ACTIVATION"):
                        if meta_value(o_full, 'SPELL_SPEED', 1) >= 3:
                            ritual_interference_count += 1
                            break
                    if o_a.type == "NEGATE_ACTIVATION_AND_DESTROY" and meta_value(o_full, 'SPELL_SPEED', 1) >= 3:
                        ritual_interference_count += 1
                        break
        if ritual_interference_count > 0:
            score = max(0.0, score - 0.15 * ritual_interference_count)

    # "不用仪式召唤不能特殊召唤" → 仪式魔法发动阶段也可被反击陷阱反制
    if hasattr(card, 'cdesc') and card.cdesc and '不用仪式召唤不能特殊召唤' in card.cdesc:
        ritual_spell_disruption_count = 0
        for o_card in opp:
            if o_card.ctype & TYPE_TRAP:
                if o_card.ctype & TYPE_COUNTER:
                    for o_m, _, o_atoms in iter_effect_groups_full(o_card, ROW_MAIN):
                        for o_a in o_atoms:
                            if o_a.type in ("NEGATE_ACTIVATION", "NEGATE_ACTIVATION_AND_DESTROY",
                                            "NEGATE_SUMMON", "NEGATE"):
                                ritual_spell_disruption_count += 1
                                break
        if ritual_spell_disruption_count > 0:
            score = max(0.0, score - 0.2 * ritual_spell_disruption_count)
    return score
