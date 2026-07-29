"""
scoring/mat.py v3 — D₄ 对局相性（完整对手卡组分析）
含§6.1-6.3全部内容 + P39修复项
"""

import re
from math import comb

from model.card import Card, CardType, MonsterType, Effect, TriggerCondition, TrapType
from utils import clamp
from scoring.isd_extensions import toon_obb_bonus


# ===== §6.1 DB 辅助函数 =====

def get_disruption_power(card: Card) -> float:
    """get_disruption_power(O_j) — 计算对手卡O_j的干扰价值

    取O_j的ICP原子中与干扰相关的原子价值之和：
    - NEGATE* 原子: 2.0
    - DESTROY/SPIN/BANISH/BOUNCE/SEND_TO_GY 原子: 1.5
    - LOCK* 原子: 1.5
    - spell_speed ≥ 2 的Quick Effect: +0.5
    - 手坑（从手卡发动）: +1.0
    """
    disrupt_value = 0.0
    for eff in card.effects:
        for a in eff.atoms:
            at = a.type or ""
            if at.startswith("NEGATE"):
                disrupt_value += 2.0
            elif at in ("DESTROY", "DESTROY_MASS", "DESTROY_MULTI",
                        "SPIN", "SPIN_TO_BOTTOM",
                        "BANISH", "BANISH_FACEDOWN",
                        "BOUNCE", "BOUNCE_MASS",
                        "SEND_TO_GY", "TRIBUTE"):
                disrupt_value += 1.5
            if at.startswith("LOCK"):
                disrupt_value += 1.5
        if eff.spell_speed >= 2:
            disrupt_value += 0.5
        full_text = eff.condition_text + eff.cost_text + eff.effect_text
        if "从手卡" in full_text or "手卡" in full_text[:50]:
            disrupt_value += 1.0
            break
    return disrupt_value


def expected_hand_prob(count_in_deck: int, deck_size: int = 40, hand_size: int = 5) -> float:
    """§6.1: 计算对手在初始手牌中至少持有1张特定卡的概率

    expected_hand_prob = 1 - C(deck_size - count_in_deck, hand_size) / C(deck_size, hand_size)

    默认40卡构筑、先攻5张手牌。
    """
    if count_in_deck <= 0 or count_in_deck > deck_size:
        return 0.0
    if count_in_deck > deck_size - hand_size:
        return 1.0
    return 1.0 - comb(deck_size - count_in_deck, hand_size) / comb(deck_size, hand_size)


def calculate_mat(card: Card, opponent_deck: list[Card] | None) -> float | None:
    if opponent_deck is None:
        return None
    db = _calc_db(card, opponent_deck)
    obb = _calc_obb(card, opponent_deck)
    vul = _calc_vul(card, opponent_deck)
    mat = 0.35 * db + 0.35 * obb + 0.30 * vul

    # P57-FIX-5: 灵摆对局特性独立修正因子
    pendulum_factor = _calc_pendulum_matchup_factor(card, opponent_deck)
    if pendulum_factor is not None:
        mat *= pendulum_factor

    return round(clamp(mat, 0, 10), 1)


# ===== 对手卡组画像 =====

def estimate_opponent_removal_density(O: list[Card]) -> float:
    """估算对手卡组中有去除效果的卡密度
    默认值≈0.35（现代游戏王环境中约35%的卡有去除/干扰能力）
    """
    removals = sum(1 for c in O for e in c.effects
                   for a in e.atoms if a.type in ("DESTROY", "BANISH", "BANISH_FACEDOWN",
                                                  "SPIN", "BOUNCE", "TRIBUTE", "SEND_TO_GY"))
    return removals / max(len(O), 1)


def _profile_opponent(opp: list[Card]) -> dict:
    """构建对手卡组画像"""
    monsters = [c for c in opp if c.card_type == CardType.MONSTER]
    spells = [c for c in opp if c.card_type == CardType.SPELL]
    traps = [c for c in opp if c.card_type == CardType.TRAP]

    return {
        "monster_count": len(monsters),
        "spell_count": len(spells),
        "trap_count": len(traps),
        "avg_atk": sum(c.atk for c in monsters if c.atk) / max(len([c for c in monsters if c.atk]), 1),
        "max_atk": max((c.atk for c in monsters if c.atk), default=0),
        "handtraps": sum(1 for c in opp for e in c.effects
                         if e.spell_speed >= 2 and '手卡' in (e.condition_text + e.effect_text)),
        "negates": sum(1 for c in opp for e in c.effects
                       for a in e.atoms if a.type and a.type.startswith("NEGATE")),
        "removals": sum(1 for c in opp for e in c.effects
                        for a in e.atoms if a.type in ("DESTROY", "BANISH", "BANISH_FACEDOWN",
                                                       "SPIN", "BOUNCE", "TRIBUTE", "SEND_TO_GY")),
        "floodgates": sum(1 for c in opp for e in c.effects
                          for a in e.atoms if a.type and a.type.startswith("LOCK")),
        "has_counter_trap": any(c.trap_type and c.trap_type.name == "COUNTER" for c in traps),
        "destroy_count": sum(1 for c in opp for e in c.effects
                              for a in e.atoms if a.type in ("DESTROY", "DESTROY_MASS", "DESTROY_MULTI")),
        "archetypes": set().union(*(c.archetypes for c in opp)),
    }


# ===== DB: Disruption Bypass (§6.1) =====

def _calc_db(card: Card, opp: list[Card]) -> float:
    """C能否绕过对手的阻抗体系"""
    profile = _profile_opponent(opp)
    score = 5.0
    total_threats = profile["handtraps"] + profile["negates"] + profile["removals"] + profile["floodgates"]

    # 1. Spell Speed优势
    max_ss = max((e.spell_speed for e in card.effects), default=1)
    score += (max_ss - 1) * 0.8

    # SS3对SS2的绝对优势
    if max_ss == 3:
        score += 1.5

    # 2. 抗性检测 (§6.1: 免疫/抗性→bypass_value)
    immunities = 0
    for e in card.effects:
        for a in e.atoms:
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
    has_sub_trigger = any(e.trigger_condition == TriggerCondition.PASSIVE_SUBSTITUTE for e in card.effects)
    has_sub_atom = any(a.type and (a.type.startswith("DESTROY_SUBSTITUTE")) for e in card.effects for a in e.atoms)
    if (has_sub_trigger or has_sub_atom) and profile["destroy_count"] > 0:
        remaining_uses = 2  # 默认新上场代破次数=2
        for e in card.effects:
            if e.trigger_condition == TriggerCondition.PASSIVE_SUBSTITUTE:
                for c in e.costs:
                    if hasattr(c, 'quantity') and c.quantity:
                        remaining_uses = max(remaining_uses, c.quantity)
        if remaining_uses >= 1:
            score += 1.0  # spec: bypass_value = max(... , 1.0)

    # 4. 手坑检测 — C能否从手卡发动（最佳DB方式）
    has_hand_activation = any(
        '手卡' in (e.condition_text + e.effect_text) and e.spell_speed >= 2
        for e in card.effects
    )
    if has_hand_activation: score += 1.5

    # 5. 反制免疫（ANTI_CHAIN）
    has_anti_chain = any(a.type == "ANTI_CHAIN" for e in card.effects for a in e.atoms)
    if has_anti_chain: score += 2.0

    # 6. 通常怪兽 P38修复：效果无效化对此卡无意义→不加分不扣分
    # spec §6.1 P38: "没有效果可被无效"是中性非适用性，不等于获得主动免疫
    # 对局相性在§6.4 MAT环境修正因子中单独建模
    if card.monster_type == MonsterType.NORMAL:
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
        for e in card.effects:
            if e.trigger_condition in (
                TriggerCondition.ON_DESTROYED,
                TriggerCondition.ON_EFFECT_DESTROYED,
                TriggerCondition.ON_BATTLE_DESTROYED,
                TriggerCondition.ON_DESTROYED_BY_OPPONENT,
                TriggerCondition.ON_DESTROYED_BY_OPPONENT_EFFECT,
                TriggerCondition.ON_SENT_TO_GY,
            ):
                for a in e.atoms:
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
                e.trigger_condition.name in ('ON_DESTROYED','ON_SENT_TO_GY','ON_BANISHED','ON_TRIBUTED')
                and any(a.type and a.type.startswith('SS_') for a in e.atoms)
                for e in card.effects
            )
            if has_float: score += 0.6

    # === 触发条件本身的DB脆弱性（Trigger Condition Disruption, §6.1 P17修复）===
    for e in card.effects:
        tc = e.trigger_condition
        if tc in (TriggerCondition.ON_SYNCHRO_SUMMON,
                  TriggerCondition.ON_FUSION_SUMMON,
                  TriggerCondition.ON_XYZ_SUMMON,
                  TriggerCondition.ON_LINK_SUMMON,
                  TriggerCondition.ON_RITUAL_SUMMON,
                  TriggerCondition.ON_PENDULUM_SUMMON,
                  TriggerCondition.ON_SPECIAL_SUMMON):
            for o_card in opp:
                for o_eff in o_card.effects:
                    for o_a in o_eff.atoms:
                        if o_a.type == "NEGATE_SUMMON":
                            if max_ss >= 3:
                                score -= 1.0  # 触发脆弱但可连锁反击
                            else:
                                score -= 1.5  # 触发条件被阻断
                            break

    # === Spell Speed 层级压制（陷阱卡 vs 反击陷阱, §6.1）===
    if card.card_type == CardType.TRAP and profile["has_counter_trap"]:
        has_immune = any(a.type == "ANTI_CHAIN" for e in card.effects for a in e.atoms)
        has_neg_immune = any(e.is_negation_immune for e in card.effects)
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
                extra_deck_ratio = sum(1 for c in opp if c.monster_type in (
                    MonsterType.FUSION, MonsterType.SYNCHRO, MonsterType.XYZ,
                    MonsterType.LINK, MonsterType.RITUAL
                )) / max(len(opp), 1)
                score -= (1.0 - extra_deck_ratio) * 0.5
            elif prot.source_filter == "MAIN_DECK_MONSTER":
                main_deck_ratio = sum(1 for c in opp if c.monster_type and c.monster_type.name in (
                    'NORMAL', 'EFFECT', 'PENDULUM', 'TOKEN'
                )) / max(len(opp), 1)
                score -= (1.0 - main_deck_ratio) * 0.5
            elif prot.source_filter == "OPPONENT_EXTRA_DECK_MONSTER":
                # 精确覆盖对方额外卡组怪兽（spec: bypass_value=1.5）
                # 公式: DB += bypass_value × expected_hand_prob × count_in_O / 3
                bypass_value = 1.5
                # count_in_O: 对方额外卡组怪兽数量
                count_in_O = sum(1 for c in opp if c.monster_type in (
                    MonsterType.FUSION, MonsterType.SYNCHRO, MonsterType.XYZ,
                    MonsterType.LINK
                ))
                # duration 影响：若保护已过期，bypass 降低
                if prot.duration == "THIS_TURN":
                    bypass_value *= 0.5  # 仅在融合召唤回合有效
                prob = expected_hand_prob(count_in_O, 40, 5)
                score += bypass_value * prob * count_in_O / 3.0

    # P39-6: 零自肃概率期望阈值（排除OPPONENT_ONLY正面封锁）
    has_any_self_lock = any(
        lock for e in card.effects for lock in e.self_lock if lock.scope != 'OPPONENT_ONLY'
    )
    if not has_any_self_lock and profile["negates"] >= 3:
        score += 0.8  # 无自肃+对方有阻抗→C可灵活应对

    # P47-SYSFIX-GAP17: 主动干扰能力——C对对手施加阻抗的能力
    # 检测C是否具有对手回合的响应的去除/无效效果
    from probability_tables import TRIGGER_SUBJECT_SURPRISE_PREMIUM
    active_disruption = 0.0
    all_effs = list(card.effects) + list(card.pendulum_effects)
    for e in all_effs:
        if e.spell_speed >= 2:
            # P56-ARCH-2/FIX-7: 根据触发主语类型确定惊喜溢价
            if e.trigger_subject is not None:
                subj_key = e.trigger_subject.name if hasattr(e.trigger_subject, 'name') else str(e.trigger_subject)
                surprise_premium = TRIGGER_SUBJECT_SURPRISE_PREMIUM.get(subj_key, 1.0)
            else:
                surprise_premium = 1.0
            for a in e.atoms:
                at = a.type or ""
                # 对方回合响应型去除（P56-ARCH-2/FIX-7: 触发主语检测扩展—同时接受"其他卡"）
                if at in ("DESTROY", "BANISH", "BANISH_FACEDOWN", "SPIN", "BOUNCE", 
                          "TRIBUTE", "SEND_TO_GY", "DESTROY_MASS", "BOUNCE_MASS"):
                    # P56-ARCH-2: 触发文本含"对方"或"其他卡"→主动干扰+1.0
                    if ('对方' in (e.condition_text + e.effect_text) or 
                        '其他卡' in (e.condition_text + e.effect_text) or
                        '另外的' in (e.condition_text + e.effect_text)):
                        active_disruption += 1.0 * surprise_premium
                # 对方回合无效效果
                if at.startswith("NEGATE"):
                    active_disruption += 1.5 * surprise_premium
    score += min(active_disruption, 2.5)

    # === P41-11新增·仪式召唤出场前干扰窗口（Pre-Summon Disruption Window） ===
    # 仪式召唤是多阶段过程：发动仪式魔法→支付cost→仪式召唤，
    # 任一阶段被反制则C无法出场。当前DB仅评估"C在场时的贯穿力"。
    if card.monster_type == MonsterType.RITUAL and card.ritual_spell_required:
        # 对手有NEGATE_SUMMON或NEGATE_ACTIVATION效果且spell_speed≥3 → 可反制仪式召唤
        ritual_interference_count = 0
        for o_card in opp:
            for o_eff in o_card.effects:
                for o_a in o_eff.atoms:
                    if o_a.type in ("NEGATE_SUMMON", "NEGATE_ACTIVATION"):
                        if o_eff.spell_speed >= 3:
                            ritual_interference_count += 1
                            break
                    if o_a.type == "NEGATE_ACTIVATION_AND_DESTROY" and o_eff.spell_speed >= 3:
                        ritual_interference_count += 1
                        break
        if ritual_interference_count > 0:
            score = max(0.0, score - 0.15 * ritual_interference_count)

    # "不用仪式召唤不能特殊召唤" → 仪式魔法发动阶段也可被反击陷阱反制
    if hasattr(card, 'effect_text') and card.effect_text and '不用仪式召唤不能特殊召唤' in card.effect_text:
        ritual_spell_disruption_count = 0
        for o_card in opp:
            if o_card.card_type == CardType.TRAP:
                ct = getattr(o_card, 'trap_type', None)
                if ct is not None and ct.name == 'COUNTER':
                    for o_eff in o_card.effects:
                        for o_a in o_eff.atoms:
                            if o_a.type in ("NEGATE_ACTIVATION", "NEGATE_ACTIVATION_AND_DESTROY",
                                            "NEGATE_SUMMON", "NEGATE"):
                                ritual_spell_disruption_count += 1
                                break
        if ritual_spell_disruption_count > 0:
            score = max(0.0, score - 0.2 * ritual_spell_disruption_count)

    return clamp(score, 0, 10)


# ===== OBB: Opponent Board Breaking (§6.2) =====

def _calc_obb(card: Card, opp: list[Card]) -> float:
    """C能否解对手场面（§6.2）

    按spec伪代码实现核心度→去除路径→战斗去除路径的完整算法。
    """
    # ===== 1. 计算对手卡组中各卡的核心度（core_score） =====
    # spec: 先判定对手卡组 O 中各卡的"核心度"
    # for each O_j in O: score = f(O_k检索/素材需求/墓地苏生/文本提及)
    core_scores: dict[str, float] = {}
    for o_j in opp:
        cs = 0.0
        for o_k in opp:
            if o_k.name == o_j.name:
                continue
            for e in o_k.effects:
                full_text = e.condition_text + e.effect_text
                for a in e.atoms:
                    at = a.type or ""
                    # 精确检索卡名
                    if at == "SEARCH_EXACT_NAME" and a.scopes_groups:
                        for sg in (a.scopes_groups or []):
                            sv = sg.value if hasattr(sg, 'value') else str(sg)
                            if sv == o_j.name:
                                cs += 3.0
                    # 检索字段
                    if at in ("SEARCH_ARCHETYPE", "SEARCH_ANY_CARD") and o_j.archetypes:
                        for arch in o_j.archetypes:
                            if arch in full_text:
                                cs += 2.0
                                break
                    # 需要作为素材/条件
                    if at.startswith("SS_") and a.scopes_groups:
                        for sg in (a.scopes_groups or []):
                            if o_j.name in str(sg):
                                cs += 2.0
                    # 从墓地特殊召唤
                    if at in ("SS_FROM_GY", "SS_SELF_FROM_GY") and a.scopes_groups:
                        for sg in (a.scopes_groups or []):
                            if o_j.name in str(sg):
                                cs += 1.0
                # 效果文本中出现卡名
                if o_j.name in full_text:
                    cs += 1.0
        core_scores[o_j.name] = cs

    # ===== 2. 收集C的所有去除/无效原子（含scope信息）=====
    c_removal_atoms: list[tuple[str, object, object]] = []  # (type, atom, effect)
    c_negate_atoms: list[tuple[str, object, object]] = []
    c_has_non_target = False
    for e in card.effects:
        for a in e.atoms:
            at = a.type or ""
            if at in ("DESTROY", "BANISH", "BANISH_FACEDOWN", "SPIN", "SPIN_TO_BOTTOM",
                      "BOUNCE", "BOUNCE_MASS", "TRIBUTE", "SEND_TO_GY",
                      "DESTROY_MASS", "DESTROY_MULTI",
                      "TAKE_CONTROL_FROM_OPPONENT"):
                c_removal_atoms.append((at, a, e))
            if at.startswith("NEGATE"):
                c_negate_atoms.append((at, a, e))
        if hasattr(e, 'targets_how') and hasattr(e.targets_how, 'name') and e.targets_how.name == "NON_OBJECT":
            c_has_non_target = True

    # P44-GAP-3A: 对方自选去除检测
    _mat_self_select_patterns = [
        r'对方(?:必须)?从(?:自身|自己)的',
        r'对方(?:必须)?选',
        r'由对方(?:选择|挑选)',
        r'对方(?:把|将).{0,10}自身选',
    ]
    _all_text = ' '.join(e.condition_text + e.effect_text for e in card.effects)
    _mat_opponent_self_select = any(
        bool(re.search(pattern, _all_text))
        for pattern in _mat_self_select_patterns
    )

    # ===== 3. 遍历高核心对手卡，评估去除可行性 =====
    obb_score = 0.0
    for o_j in opp:
        if core_scores.get(o_j.name, 0) < 5.0:
            continue

        # 检查C是否能去除/无效 O_j
        bypass = 1.0

        # 检查O_j的免疫类型
        o_j_has_destroy_immune = any(
            a.type == "EFFECT_DESTROY_IMMUNE" for e in o_j.effects for a in e.atoms
        )
        o_j_has_target_immune = any(
            a.type in ("TARGET_IMMUNE", "TARGET_IMMUNE_CANNOT_BE_TARGETED")
            for e in o_j.effects for a in e.atoms
        )
        o_j_has_all_immune = any(
            a.type == "UNAFFECTED_BY_EFFECTS" for e in o_j.effects for a in e.atoms
        )
        o_j_has_battle_immune = any(
            a.type == "BATTLE_DESTROY_IMMUNE" for e in o_j.effects for a in e.atoms
        ) or any(
            # P49-FIX-7: DESTROY_SUBSTITUTE（代破）覆盖战斗破坏→O_j战斗免疫
            a.type and a.type.startswith("DESTROY_SUBSTITUTE") for e in o_j.effects for a in e.atoms
        )

        # 根据免疫类型调整bypass
        c_uses_destroy = any(at == "DESTROY" for at, _, _ in c_removal_atoms)
        c_uses_target = not c_has_non_target and any(
            hasattr(e, 'targets_how') and hasattr(e.targets_how, 'name') and e.targets_how.name == "OBJECT"
            for _, _, e in c_removal_atoms
        )
        c_uses_non_target_non_destroy = c_has_non_target and any(
            at not in ("DESTROY", "DESTROY_MASS", "DESTROY_MULTI")
            for at, _, _ in c_removal_atoms
        )

        if o_j_has_all_immune:
            uses_tribute = any(at == "TRIBUTE" for at, _, _ in c_removal_atoms)
            if not uses_tribute and card.card_type != CardType.MONSTER:
                bypass = 0.0
        elif o_j_has_destroy_immune and c_uses_destroy:
            bypass = 0.0
        elif o_j_has_target_immune and c_uses_target:
            bypass = 0.0
        elif c_uses_non_target_non_destroy:
            bypass = 1.5

        # ===== 去除路径可行性检查 =====
        removal_feasible = False
        for at, a, e in c_removal_atoms + c_negate_atoms:
            # 1. 检查scope卡片类型匹配
            scope_limits_monster = False
            scope_limits_spell = False
            scope_limits_trap = False
            if a.scopes_groups:
                for sg in (a.scopes_groups or []):
                    sg_str = str(sg)
                    if '怪兽' in sg_str:
                        scope_limits_monster = True
                    if '魔法' in sg_str and '魔法陷阱' not in sg_str:
                        scope_limits_spell = True
                    if '陷阱' in sg_str and '魔法陷阱' not in sg_str:
                        scope_limits_trap = True
                if scope_limits_monster and o_j.card_type != CardType.MONSTER:
                    continue
                if scope_limits_spell and o_j.card_type != CardType.SPELL:
                    continue
                if scope_limits_trap and o_j.card_type != CardType.TRAP:
                    continue

            # 2. 检查触发时机（ON_OTHER_CARD_ACTIVATE不能去除未发动的怪兽）
            if e.trigger_condition is not None:
                tc_name = e.trigger_condition.name if hasattr(e.trigger_condition, 'name') else str(e.trigger_condition)
                if tc_name == "ON_OTHER_CARD_ACTIVATE" and o_j.card_type == CardType.MONSTER:
                    # P52/ARCH-2: CHAIN_REFERENCE检查——若去除范围仅限"发动中的卡"
                    # （ScopeCondition.scope_type == "CHAIN_REFERENCE" value=="TRIGGERING_EFFECT"）
                    # 则不能用于去除未发动效果的高核心怪兽；
                    # 但若有其他scope（如"场上1张卡"），可在对方发动其他卡时连锁去除该怪兽。
                    only_chain_ref = True
                    if a.scopes_groups:
                        for sg in a.scopes_groups:
                            has_non_chain_ref = any(
                                sc.scope_type != "CHAIN_REFERENCE"
                                for sc in sg
                            )
                            if has_non_chain_ref:
                                only_chain_ref = False
                                break
                    if only_chain_ref:
                        continue

            # 3. 检查O_j的保护
            o_j_protected = False
            for pe in o_j.effects:
                for pa in pe.atoms:
                    pat = pa.type or ""
                    if pat == "UNAFFECTED_BY_EFFECTS":
                        o_j_protected = True
                        break
                    if pat == "EFFECT_DESTROY_IMMUNE" and at in ("DESTROY", "DESTROY_MASS", "DESTROY_MULTI"):
                        o_j_protected = True
                        break
                    if pat in ("TARGET_IMMUNE", "TARGET_IMMUNE_CANNOT_BE_TARGETED") and at.startswith("NEGATE"):
                        o_j_protected = True
                        break
                if o_j_protected:
                    break
            if o_j_protected:
                continue

            removal_feasible = True
            break

        if removal_feasible:
            obb_score += core_scores.get(o_j.name, 0) * bypass

        # ===== P37新增·战斗去除路径（含battle_bypass ATK压制溢价） =====
        if not removal_feasible and card.card_type == CardType.MONSTER and o_j.card_type == CardType.MONSTER:
            if card.atk is not None and card.atk != -1 and o_j.atk is not None and o_j.atk != -1:
                if card.atk >= o_j.atk and not o_j_has_battle_immune:
                    # battle_bypass: 战斗去除价值 = 效果去除的 60%
                    battle_bypass = 0.6
                    atk_diff = card.atk - o_j.atk
                    if atk_diff >= 1000:
                        battle_bypass = 0.8  # 显著 ATK 压制，战斗去除更可靠
                    elif atk_diff >= 500:
                        battle_bypass = 0.7
                    obb_score += core_scores.get(o_j.name, 0) * battle_bypass

    # ===== 4. OBB归一化（spec §6.2: OBB = min(10, OBB / max_possible_core_sum × 10)）=====
    max_possible_core_sum = sum(core_scores.values()) if core_scores else 1.0
    if max_possible_core_sum > 0:
        obb_score = min(10.0, obb_score / max_possible_core_sum * 10.0)
    else:
        obb_score = 0.0

    profile = _profile_opponent(opp)
    score = 5.0
    score += obb_score * 0.5  # OBB贡献上限5.0（归一化后×0.5保持[0,10]范围）

    # ATK lone_attacker_discount / 超高ATK
    has_attack_restriction_aura = any(
        a.type == 'NEGATIVE_AURA' and a.aura_type == 'CANNOT_ATTACK'
        for e in card.effects for a in e.atoms
    )
    atk_mult = 1.0
    if has_attack_restriction_aura:
        lone_attacker_discount = 0.75
        if card.atk and card.atk >= 3000:
            lone_attacker_discount = 0.85
        elif card.atk and card.atk >= 2500:
            lone_attacker_discount = 0.80
        atk_mult = lone_attacker_discount
    opp_max_atk = profile["max_atk"]
    if card.atk and card.atk >= opp_max_atk:
        score += 1.0 * atk_mult
        if card.atk >= 8000:
            score += 2.0
        elif card.atk >= 5000:
            score += 1.5
    elif card.atk and card.atk >= 2500:
        score += 0.5

    has_piercing = any(a.type == "PIERCING_DAMAGE" for e in card.effects for a in e.atoms)
    if has_piercing:
        score += 0.5
    if profile["floodgates"] >= 2:
        score -= 0.5
    if profile["floodgates"] >= 4:
        score -= 1.0
    has_direct = any(a.type == "DIRECT_ATTACK" for e in card.effects for a in e.atoms)
    if has_direct:
        score += 0.3
    has_multi = any(a.type == "MULTI_ATTACK" for e in card.effects for a in e.atoms)
    if has_multi:
        score += 0.5

    # Toon直接攻击溢价
    score += toon_obb_bonus(card, opp)

    return clamp(score, 0, 10)


# ===== VUL: Vulnerability (§6.3) =====

def _calc_vul(card: Card, opp: list[Card]) -> float:
    """C在对手面前的脆弱性（得分越高越安全）
    P48-FIX-4: 加入 designed_floater 检测——以"被破坏"为设计意图的浮游卡，
    其脆弱性不应被完全惩罚（脆弱=获取价值的前提）"""
    profile = _profile_opponent(opp)
    score = 5.0
    
    # P57-FIX-5: 灵摆对局特性——灵摆区卡片脆弱性与怪兽区不同
    is_pendulum = card.pendulum_scale is not None
    if is_pendulum:
        # 灵摆区卡片不受怪兽战斗/效果影响，但可被S/T去除
        # 对手S/T去除密度影响
        st_removal_density = profile.get("spell_count", 0) / max(len(opp), 1)
        score -= st_removal_density * 0.5  # S/T去除威胁
        # 灵摆怪兽离场去额外卡组→对墓地除外/封印免疫
        has_gy_hate = any(
            "墓地" in (e.effect_text + e.condition_text) and ("除外" in e.effect_text or "不能" in e.effect_text)
            for c in opp for e in c.effects
        )
        if has_gy_hate:
            score += 0.8  # 灵摆离场去额外→免疫墓地针对
        # 对手有"增殖的G"类手坑→灵摆召唤更危险
        has_maxx_c_like = any(
            "抽" in (e.effect_text + e.condition_text) and "特殊召唤" in (e.effect_text + e.condition_text)
            for c in opp for e in c.effects if e.spell_speed >= 2
        )
        if has_maxx_c_like:
            score -= 1.5  # 灵摆一次性铺场→对手抽更多

    # P48-FIX-4: designed_floater 检测
    # 触发∈{被破坏/送墓/除外/解放} + 产出正面价值(特召/检索/抽卡等) + 自身低ATK/DEF → 设计性脆弱
    # P49-FIX-7扩展：GY-watcher模式（activation_source=GY + 非自身主语触发）也属于designed_floater
    is_designed_floater = False
    for e in card.effects:
        tc_name = e.trigger_condition.name if hasattr(e.trigger_condition, 'name') else str(e.trigger_condition)
        floater_triggers = {"ON_DESTROYED", "ON_EFFECT_DESTROYED", "ON_BATTLE_DESTROYED",
                           "ON_SENT_TO_GY", "ON_BANISHED", "ON_TRIBUTED"}
        # P49-FIX-7: 检查标准离场触发 或 GY-watcher模式（非自身主语触发+GY发动源+SELF_IN_GY约束）
        gy_watcher_triggers = {"ON_BATTLE_DESTROYED_MONSTER_ALL",
                               "ON_BATTLE_DESTROYED_ARCHETYPE_MONSTER"}
        is_gy_watcher_trigger = (
            hasattr(e, 'activation_source') and e.activation_source == 'GY'
            and tc_name in gy_watcher_triggers
            and e.trigger_constraint is not None
            and ('SELF_IN_GY' in str(e.trigger_constraint)
                 or 'GY' in str(e.trigger_constraint))
        )
        if tc_name in floater_triggers or is_gy_watcher_trigger:
            positive_atoms = {"SS_FROM_DECK", "SS_FROM_GY", "SS_FROM_BANISH", "SS_SELF_FROM_GY",
                            "SS_SELF_FROM_BANISH", "SEARCH_EXACT_NAME", "SEARCH_ARCHETYPE",
                            "SEARCH_ANY_CARD", "DRAW_PURE", "RECOVER_TO_HAND", "RECOVER_TO_FIELD",
                            "SS_FROM_HAND", "SS_FROM_EXTRA_DECK", "DESTROY", "BANISH", "BOUNCE",
                            # P49-FIX-7: 烧血也是正面产出（浮游设计意图）
                            "LP_DAMAGE", "LP_DAMAGE_EQUAL_TO_ATK"}
            if any(a.type in positive_atoms for a in e.atoms):
                atk = card.atk or 0
                if atk < 1500:  # 低ATK = 易被战破，脆弱的本质是帮助触发
                    is_designed_floater = True
                    break

    # P52-FIX-4: IGNITION效果"出场即用"VUL豁免——提前检测
    # 怪兽被召唤后可立即发动效果兑现全部价值，对手即使战破它也无法阻止
    # gy_vul仅墓地脆弱性(通用0.65×2.0≈1.3的基础威胁)
    # 场上stat_vul_penalty=0，floodgate_flip_vul_penalty=0
    # 对手去除威胁值×0.20（仅反制"召唤被无效"可影响IGNITION效果）
    # 关键守卫：无视CompoundTrigger（无需存活到特定阶段）
    has_compound_trigger = any(
        e.compound_trigger is not None for e in card.effects
    )
    is_ignition_only = all(
        e.trigger_condition in (
            TriggerCondition.IGNITION, TriggerCondition.IGNITION_FROM_HAND,
            TriggerCondition.IGNITION_FROM_PENDULUM_ZONE,
            TriggerCondition.CONDITIONAL_IGNITION_FROM_HAND,
            TriggerCondition.CONDITIONAL_IGNITION_FROM_GY,
            TriggerCondition.CONDITIONAL_IGNITION_FROM_HAND_GY,
            TriggerCondition.CONDITIONAL_IGNITION_FROM_BANISH,
            TriggerCondition.CONDITIONAL_IGNITION_FROM_PENDULUM_ZONE,
            TriggerCondition.PASSIVE,
            TriggerCondition.PASSIVE_SUBSTITUTE,
        )
        for e in card.effects if e.trigger_condition != TriggerCondition.UNKNOWN
    ) and len(card.effects) > 0 and not has_compound_trigger

    # P36新增·GAP修复：出场即自毁型怪兽 VUL 豁免检测
    # 条件：ON_SUMMON/ON_NORMAL_SUMMON触发 + DESTROY+OWN原子 + is_mandatory
    # 该怪兽出场后立即离场→场上脆弱性维度失去意义
    has_self_destruct_on_summon = False
    self_destruct_is_mandatory = False
    self_destruct_has_grave_outlet = False
    for e in card.effects:
        if e.trigger_condition in (TriggerCondition.ON_SUMMON, TriggerCondition.ON_NORMAL_SUMMON):
            for a in e.atoms:
                if a.type in ("DESTROY", "DESTROY_MASS"):
                    target_own = getattr(a, 'target_owner', None)
                    if target_own == 'OWN':
                        has_self_destruct_on_summon = True
                        self_destruct_is_mandatory = getattr(e, 'is_mandatory', False)
                        break
            if has_self_destruct_on_summon:
                break
    if has_self_destruct_on_summon:
        # 检查是否有墓地触发效果作为价值的转化出口
        for e in card.effects:
            if e.trigger_condition in (
                TriggerCondition.ON_DESTROYED,
                TriggerCondition.ON_SENT_TO_GY,
                TriggerCondition.ON_DESTROYED_BY_OWN,
            ):
                self_destruct_has_grave_outlet = True
                break

    # P30-ISSUE-2: 计算有效ATK——纳入PASSIVE ATK增益（永续攻击力上升效果）
    # 当C有PASSIVE ATK_GAIN效果时，有效ATK = 基础ATK + PASSIVE增益
    # 仅考虑triggered_passive=False（真正的永续效果），排除"一次性触发→持续生效"复合模式
    effective_atk = card.atk
    if card.card_type == CardType.MONSTER and not is_ignition_only:
        for e in card.effects:
            if e.trigger_condition in (
                TriggerCondition.PASSIVE,
                TriggerCondition.PASSIVE_SUBSTITUTE,
                TriggerCondition.PASSIVE_META_GRANT,
            ) and not e.triggered_passive:
                for a in e.atoms:
                    if a.type and a.type == "ATK_GAIN_WHILE_ON_FIELD":
                        # 优先使用原子value（如素材数×每素材ATK增益的初始值）
                        if a.value is not None and a.value > 0:
                            effective_atk = (effective_atk or 0) + a.value
                        else:
                            # 降级：默认+500ATK（从base_value 0.38反推≈500/500*0.38）
                            effective_atk = (effective_atk or 0) + 500
                        break

    # P31-DISC-1: Floodgate-PASSIVE怪兽翻转连锁脆弱性检测
    # 低DEF + PASSIVE封锁卡被翻转→效果失效→战破的复合风险
    # P36豁免：出场即自毁怪兽不在场上持续存在，无LOCK效果可被翻转解除
    is_floodgate_flip_vul = False
    if card.card_type == CardType.MONSTER and not is_ignition_only and not (has_self_destruct_on_summon and self_destruct_is_mandatory):
        has_passive_lock = any(
            e.trigger_condition in (TriggerCondition.PASSIVE, TriggerCondition.PASSIVE_SUBSTITUTE)
            for e in card.effects
        )
        if has_passive_lock:
            has_lock_atom = any(
                a.type and (a.type.startswith("LOCK") or a.type in (
                    "LOCK_SEARCH_DECK", "LOCK_SS_FROM_DECK", "LOCK_SS_FROM_EXTRA",
                    "LOCK_SS_FROM_GY", "LOCK_DECK_TO_GY", "LOCK_ACTIVATE_SPELL",
                    "LOCK_ACTIVATE_TRAP", "LOCK_ACTIVATE_SPELL_TRAP", "LOCK_NO_SS_AT_ALL",
                ))
                for e in card.effects for a in e.atoms
            )
            if has_lock_atom:
                def_val = card.def_value or 0
                # P31-DISC-1: 使用spec连续公式替代离散阈值
                # flip_vul_factor = (1500 - defense) / 1500
                # P_opponent_has_flip = 0.25
                # P_survive_after_flip = max(0, 1.0 - flip_vul_factor) = max(0, def/1500)
                # floodgate_flip_vul_penalty = P_opponent_has_flip × (1.0 - P_survive_after_flip) × 2.5
                if 0 < def_val < 1500:
                    flip_vul_factor = (1500 - def_val) / 1500.0
                    is_floodgate_flip_vul = True
                    P_opponent_has_flip = 0.25
                    floodgate_flip_vul_penalty = P_opponent_has_flip * flip_vul_factor * 2.5
                    # 复合折扣×0.85：叠加在stat_vul_penalty之上防止过度惩罚
                    score -= floodgate_flip_vul_penalty * 0.85
                elif def_val <= 0:
                    # DEF=0或未知→极脆弱
                    is_floodgate_flip_vul = True
                    # 等效公式：flip_vul_factor=1.0, penalty=0.25*1.0*2.5=0.625, 复合折扣×0.85
                    score -= 0.625 * 0.85



    # 1. ATK脆弱性 —— IGNITION豁免 / P36自毁豁免：跳过
    if card.card_type == CardType.MONSTER and card.atk is not None and not is_ignition_only and not (has_self_destruct_on_summon and self_destruct_is_mandatory):
        atk = effective_atk or card.atk
        if atk >= 3000: score += 2.5
        elif atk >= 2500: score += 1.8
        elif atk >= 2000: score += 1.0
        elif atk >= 1500: score += 0.3
        elif atk < 1000:
            # P48-FIX-4: designed_floater 的低ATK不视为纯脆弱性
            if is_designed_floater:
                if atk < 500:
                    score -= 0.3  # ATK<500: 常规惩罚从 -1.5 → -0.3
                else:
                    score -= 0.75  # ATK 500~1000: 常规惩罚减半
            else:
                score -= 1.5

        # 对手有多少怪兽能战破C（使用有效ATK）
        opp_bigger = sum(1 for c in opp if c.atk and (effective_atk or card.atk) and c.atk > (effective_atk or card.atk))
        score -= opp_bigger * 0.25

    # 2. LINK不能守备 (floater豁免) —— IGNITION豁免：跳过
    is_link = (card.monster_type == MonsterType.LINK)
    if is_link:
        stat_vul_penalty = 0  # 链接怪兽跳过战斗脆弱性检查（无DEF/守备表示）
        # 链接状态对VUL的动态修正（P22新增）：互相连接/链接状态影响生存能力
        # spec: 通过atom.scope_scopes_groups含SPATIAL=LINKED_ZONE或scope含"互相连接"检测
        has_co_linked_bonus = False
        has_co_linked_battle_protect = False
        if not is_designed_floater and not is_ignition_only:
            for effect in card.effects:
                if effect.trigger_condition == TriggerCondition.PASSIVE:
                    for atom in effect.atoms:
                        # 检查scopes_groups含SPATIAL=LINKED_ZONE或LINK_STATE=MUTUAL_LINKED
                        has_link_zone_scope = False
                        for sg in (atom.scopes_groups or []):
                            for sc in sg:
                                if (sc.scope_type == "SPATIAL" and sc.value == "LINKED_ZONE") or \
                                   (sc.scope_type == "LINK_STATE" and sc.value == "MUTUAL_LINKED"):
                                    has_link_zone_scope = True
                                    break
                            if has_link_zone_scope:
                                break
                        # 也检查effect文本中的'互相连接'
                        if not has_link_zone_scope and '互相连接' in (effect.effect_text + effect.condition_text):
                            has_link_zone_scope = True
                        if has_link_zone_scope:
                            has_co_linked_bonus = True
                            # 检查atom.type == BATTLE_DESTROY_IMMUNE
                            if atom.type == "BATTLE_DESTROY_IMMUNE":
                                has_co_linked_battle_protect = True
                            # 也检查parameterized_protections中的extra_immunities
                            if not has_co_linked_battle_protect:
                                for pp in (card.parameterized_protections or []):
                                    if 'BATTLE_DESTROY_IMMUNE' in (pp.extra_immunities or set()):
                                        has_co_linked_battle_protect = True
                                        break
                            break
                    if has_co_linked_bonus:
                        break
            score -= 1.0  # LINK不能守备的基础惩罚
            if has_co_linked_bonus:
                # spec: P_co_linked = min(0.70, 0.20 + link_density * 2.0)
                from probability_tables import _count_link_monsters_in_D
                link_monsters_count = _count_link_monsters_in_D(opp)
                link_density_val = link_monsters_count / max(len(opp), 1)
                P_co_linked_val = min(0.70, 0.20 + link_density_val * 2.0)
                co_linked_survival_bonus = P_co_linked_val * 0.8
                if has_co_linked_battle_protect:
                    co_linked_survival_bonus += P_co_linked_val * 0.3
                score += co_linked_survival_bonus
    else:
        # 非链接怪兽：LINK不能守备惩罚不适用
        pass

    # 3. DEF安全度 —— IGNITION豁免：跳过（DEF不影响已兑现效果）
    if not is_ignition_only:
        if card.def_value and card.def_value >= 2500: score += 1.2
        elif card.def_value and card.def_value >= 2000: score += 0.7

    # 4. 抗性
    for e in card.effects:
        for a in e.atoms:
            at = a.type or ""
            if "IMMUNE" in at: score += 0.8

    # 5. 代破
    has_sub = any(e.trigger_condition == TriggerCondition.PASSIVE_SUBSTITUTE for e in card.effects)
    if has_sub: score += 1.0

    # P47新增·FIX-5·自愿牺牲VUL修正（self_sacrifice_vul_modifier）
    # 当C的代破动作是自身解放/送墓/除外时，C的脆弱性因自愿牺牲倾向而获得正向修正
    self_sacrifice_vul_modifier = 0.0
    sacrifice_subtypes = {"DESTROY_SUBSTITUTE_SEND_SELF", "DESTROY_SUBSTITUTE_TRIBUTE_SELF", "DESTROY_SUBSTITUTE_BANISH_SELF", "DESTROY_SUBSTITUTE_DETACH"}
    for e in card.effects:
        for a in e.atoms:
            if a.type in sacrifice_subtypes:
                # 检测因果链：代破动作 → 触发C的另一正面效果
                casual_chain_detected = False
                for other in card.effects:
                    if other is e:
                        continue
                    if a.type == "DESTROY_SUBSTITUTE_TRIBUTE_SELF" and other.trigger_condition == TriggerCondition.ON_TRIBUTED:
                        casual_chain_detected = True
                    if a.type == "DESTROY_SUBSTITUTE_SEND_SELF" and other.trigger_condition in (TriggerCondition.ON_SENT_TO_GY, TriggerCondition.ON_DESTROYED):
                        casual_chain_detected = True
                    if a.type == "DESTROY_SUBSTITUTE_BANISH_SELF" and other.trigger_condition in (TriggerCondition.ON_BANISHED, TriggerCondition.ON_BANISHED_FROM_FIELD):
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
    for e in card.effects:
        if e.trigger_condition == TriggerCondition.PASSIVE:
            for a in e.atoms:
                if a.protection_target in ("SCOPE_OTHERS", "SCOPE_ALL"):
                    # 光环怪兽战略价值高→对手优先去除→VUL降低
                    score -= 0.8  # 战略级脆弱性
                    break

    # P39-8/P60: 通用墓地脆弱性评估 + 增强版（核心效果在墓地触发的怪兽）
    # 若核心效果（最高价值atom）的trigger_condition来自GY触发集，
    # 使用增强版公式：gy_vul = max(0, 10 - gy_threat_base × 5)
    from probability_tables import GENERIC_GY_THREAT_LEVELS
    if card.card_type == CardType.MONSTER:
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
        if card.effects:
            best_val = -1.0
            best_tc = None
            for e in card.effects:
                for a in e.atoms:
                    if a.base_value > best_val:
                        best_val = a.base_value
                        best_tc = e.trigger_condition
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
            for e in card.effects:
                for a in e.atoms:
                    if a.type and (a.type.startswith("DESTROY_SUBSTITUTE") or a.type in ("BANISH_IMMUNE", "IMMUNE_ACTIVATED_EFFECTS")):
                        if hasattr(e, 'activation_source') and e.activation_source == 'GY':
                            has_gy_protection = True
                            break
                        # 墓地中也能适用的保护
                        tc_name = e.trigger_condition.name if hasattr(e.trigger_condition, 'name') else str(e.trigger_condition)
                        if tc_name in ("PASSIVE", "PASSIVE_SUBSTITUTE"):
                            has_gy_protection = True
                            break
            if has_gy_protection:
                base_gy_threat *= 0.4  # 有保护时威胁降低60%
            # 根据ATK/DEF调整——高ATK怪兽在墓地是对方苏生目标
            if card.atk and card.atk >= 2500:
                base_gy_threat += 0.3
            # 有效果在墓地中发动的怪兽→对手更谨慎
            has_grave_activate = any(
                hasattr(e, 'activation_source') and e.activation_source == 'GY'
                for e in card.effects
            )
            if has_grave_activate:
                base_gy_threat *= 0.7  # 对手不敢随意送墓
            # 灵摆怪兽特殊处理：离场去额外→免疫墓地干扰
            if card.pendulum_scale is not None:
                base_gy_threat = 0.0
            gy_vul_penalty = base_gy_threat * 0.5  # 缩放为VUL影响值
            score -= gy_vul_penalty

    # 7. P39-6: 零自肃概率期望阈值（排除OPPONENT_ONLY正面封锁）
    has_self_lock = any(
        lock for e in card.effects for lock in e.self_lock if lock.scope != 'OPPONENT_ONLY'
    )
    if not has_self_lock:
        score += 0.3  # 无自肃 = 更灵活，对手更难预测

    # 8. P39-1: VUL最优表示形式策略（IGNITION豁免：已兑现效果，不需要）
    # OCG规则§4.2.3.1: 通常召唤时可选攻击/守备表示，最优战斗值=max(ATK,DEF)
    if not is_ignition_only and card.card_type == CardType.MONSTER:
        atk_val = card.atk or 0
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
        for e in card.effects:
            if e.trigger_condition == TriggerCondition.PASSIVE_SUBSTITUTE:
                for a in e.atoms:
                    if a.type and (a.type.startswith("DESTROY_SUBSTITUTE")):
                        stat_vul_penalty *= 0.3
                        break
                break

        score -= stat_vul_penalty  # 降低VUL得分（越脆弱扣分越多）

    # 9. P37: DEFENSIVE_BURDEN — 高ATK/DEF迫使对手消耗效果去除（IGNITION豁免：效果已兑现）
    if not is_ignition_only and card.card_type == CardType.MONSTER:
        atk_val = card.atk or 0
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
    for e in card.effects:
        if e.trigger_condition in (TriggerCondition.PASSIVE, TriggerCondition.PASSIVE_SUBSTITUTE):
            has_protection_atom = any(
                a.type and (a.type.startswith("IMMUNE") or a.type.startswith("DESTROY_SUBSTITUTE")
                           or a.type in protection_atom_prefixes)
                for a in e.atoms
            )
            has_extra_immunities = bool(card.parameterized_protections)
            if has_protection_atom or has_extra_immunities:
                # 检测保护是否依赖外部条件
                protection_conditional = False
                conditional_fragility = 1.0
                combined_text = e.condition_text + e.effect_text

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
                elif e.trigger_constraint is not None:
                    protection_conditional = True
                    conditional_fragility = 0.60

                if protection_conditional:
                    # 估算保护效果在ICP中的贡献（基于原子base_value）
                    prot_icp_est = sum(
                        a.base_value for a in e.atoms
                        if a.base_value and (a.type and (a.type.startswith("IMMUNE")
                                          or a.type.startswith("DESTROY_SUBSTITUTE")
                                          or a.type.startswith("TARGET_IMMUNE")
                                          or a.type.startswith("UNAFFECTED")))
                    ) or 1.0
                    conditional_protection_vul_penalty += (1.0 - conditional_fragility) * prot_icp_est * 2.0

                    # 特殊处理：若C有 EQUIP_TRANSFER 原子，条件可被主动解除
                    has_equip_transfer = any(
                        a.type == "EQUIP_TRANSFER" for eff in card.effects for a in eff.atoms
                    )
                    if has_equip_transfer:
                        conditional_protection_vul_penalty *= 0.70

    if conditional_protection_vul_penalty > 0:
        score = max(0.0, score - conditional_protection_vul_penalty)

    # P17: 触发条件脆弱性（Trigger Condition Vulnerability）
    # 对于依赖事件触发的效果（如"同调召唤成功时从手卡特召"），
    # 该卡在手卡等待触发窗口期间可能被对手干扰（手牌破坏、丢弃、除外等）
    trigger_vul_triggers = {
        TriggerCondition.ON_SYNCHRO_SUMMON,
        TriggerCondition.ON_FUSION_SUMMON,
        TriggerCondition.ON_XYZ_SUMMON,
        TriggerCondition.ON_LINK_SUMMON,
        TriggerCondition.ON_RITUAL_SUMMON,
        TriggerCondition.ON_PENDULUM_SUMMON,
        TriggerCondition.ON_SPECIAL_SUMMON,
    }
    has_trigger_wait = any(
        e.trigger_condition in trigger_vul_triggers
        for e in card.effects
    )
    if has_trigger_wait:
        # 手牌破坏威胁估算
        hand_wait_vul = 0.0
        deck_size = max(len(opp), 40)
        for o_card in opp:
            for o_eff in o_card.effects:
                full_ot = o_eff.condition_text + o_eff.cost_text + o_eff.effect_text
                # 检测手牌破坏效果
                if any(kw in full_ot for kw in ['丢弃对方手卡', '确认对方手卡并选1张丢弃', '随机丢弃', '手卡随机丢弃', '手卡.*丢弃']):
                    threat_val = 1.0 / deck_size * 5.0
                    hand_wait_vul += threat_val
                # 检测其他手牌干扰效果
                elif any(kw in full_ot for kw in ['对方手卡.*除外', '对方手卡.*送墓', '对方手卡.*回到']):
                    threat_val = 0.8 / deck_size * 5.0
                    hand_wait_vul += threat_val

        # 窗口存活概率折扣
        window_survival = 0.85  # 默认窗口大概率能存活到事件发生
        ritual_found = any(e.trigger_condition == TriggerCondition.ON_RITUAL_SUMMON for e in card.effects)
        synchro_found = any(e.trigger_condition == TriggerCondition.ON_SYNCHRO_SUMMON for e in card.effects)
        if ritual_found:
            window_survival = 0.70  # 仪式召唤窗口最窄
        elif synchro_found:
            window_survival = 0.80

        trigger_vul_penalty = hand_wait_vul * 1.5 + (1.0 - window_survival) * 2.0
        score = max(0.0, score - trigger_vul_penalty)

    # 陷阱卡后场存活脆弱性（Trap Backrow Survival Vulnerability）
    # 陷阱卡在发动前需盖放在场上至少一个回合，此间面临被对方魔陷破坏的风险
    # spec §6.3: 逐对手卡O_j计算threat_val = O_j在O中的投入数 / deck_size × 5
    # 然后根据去除卡的类型调整威胁值
    if card.card_type == CardType.TRAP:
        backrow_threat = 0.0
        deck_size = max(len(opp), 40)
        for o_card in opp:
            for o_eff in o_card.effects:
                for o_a in o_eff.atoms:
                    if not o_a.type:
                        continue
                    full_ot = o_eff.condition_text + o_eff.effect_text
                    # 检测是否针对魔法·陷阱卡
                    if not any(kw in full_ot for kw in ['魔法·陷阱卡', '魔法＆陷阱卡', '魔法卡', '陷阱卡',
                                                         '魔法·陷阱', '魔法＆陷阱', '魔陷']):
                        continue

                    # 基础威胁值 = 投入数(默认1)/deck_size × 5
                    threat_val = 1.0 / deck_size * 5.0

                    # 根据去除卡的类型调整威胁值
                    if o_a.type == "DESTROY":
                        # 单点去除 — 选场上1张魔法·陷阱卡破坏
                        threat_val *= 1.0
                    elif o_a.type in ("DESTROY_MASS", "DESTROY_MULTI"):
                        # 群体去除 — 对方场上的魔法·陷阱卡全部破坏
                        threat_val *= 1.5
                    elif o_a.type == "BANISH_FACEDOWN":
                        # 非破坏去除 — 选场上1张卡里侧表示除外
                        threat_val *= 1.3
                    elif o_a.type == "BOUNCE":
                        # 弹回风 — 场上1张魔法·陷阱卡回到持有者手卡
                        threat_val *= 0.8  # 可重新盖放，威胁较小
                    # 其他类型（BANISH, SPIN, SEND_TO_GY等）保持基础威胁值不变

                    backrow_threat += threat_val

        # 若陷阱卡为反击陷阱（spell_speed=3），可连锁去除发动
        if card.trap_type == TrapType.COUNTER:
            backrow_threat *= 0.3
        elif card.trap_type == TrapType.CONTINUOUS:
            backrow_threat *= 0.8

        # 窄窗口陷阱（如仅伤害步骤可发动）存活概率更低
        has_narrow_window = False
        for e in card.effects:
            tc = e.trigger_constraint
            if (tc is not None and getattr(tc, 'constraint_type', '') == 'OPPONENT_TURN'
                    and e.trigger_condition == TriggerCondition.ON_DAMAGE_STEP):
                has_narrow_window = True
                break
        if has_narrow_window:
            backrow_threat *= 1.3

        # 陷阱卡盖放等待惩罚
        backrow_vul_penalty = backrow_threat * 2.0 + 1.0  # 至少1.0的盖放等待脆弱性保底
        backrow_vul_penalty = min(backrow_vul_penalty, 3.0)  # 上限3.0
        score = max(0.0, score - backrow_vul_penalty)

    # 10. P41-6: 自发离场脆弱性
    self_departure_vul = evaluate_self_departure_vulnerability(card)
    if self_departure_vul > 0:
        # 与stat_vul_penalty独立，应用复合折扣×0.80（防止过度惩罚）
        score -= self_departure_vul * 0.80
    # P36: 出场即自毁型怪兽 VUL 豁免——已在上方ATK/floodgate跳过惩罚
    # 必自发毁时，对手去除威胁值×0.15（仅召唤被无效可影响）
    if has_self_destruct_on_summon and self_destruct_is_mandatory:
        pass  # 场上stat_vul=0、floodgate_vul=0已在上面跳过

    # §9.8: 衍生物特殊脆弱性
    is_token = card.monster_type and card.monster_type.name == 'TOKEN'
    if is_token: score -= 3.0  # Token离场即消灭，不能回手/回卡组

    # P48-FIX-4: designed_floater VUL修正——浮游卡的脆弱性是设计意图
    # 被破坏后产生正面价值 → 破坏不应在VUL维度中被过度惩罚
    if is_designed_floater:
        score += 1.0  # 浮游设计命意修正：脆弱=价值前提，非纯负面

    # P49-FIX-7: GY-watcher（墓地监视者）子模式检测与额外溢价
    # 条件：activation_source=GY + 非自身主语触发 + 战斗/破坏/送墓事件 + ATK<1500
    is_gy_watcher = False
    if is_designed_floater:
        for e in card.effects:
            if hasattr(e, 'activation_source') and e.activation_source == 'GY':
                tc_name = e.trigger_condition.name if hasattr(e.trigger_condition, 'name') else str(e.trigger_condition)
                # 非自身主语触发：触发事件的主体不是C自身
                non_self_triggers = {
                    "ON_BATTLE_DESTROYED_MONSTER_ALL",
                    "ON_BATTLE_DESTROYED_ARCHETYPE_MONSTER",
                    "ON_BATTLE_DESTROYED_OPPONENT_MONSTER",
                }
                if tc_name in non_self_triggers:
                    # 检查trigger_constraint含SELF_IN_GY（墓地监视模式）
                    has_self_in_gy = False
                    if e.trigger_constraint is not None:
                        tc_str = e.trigger_constraint.name if hasattr(e.trigger_constraint, 'name') else str(e.trigger_constraint)
                        if 'SELF_IN_GY' in tc_str or 'GY' in tc_str:
                            has_self_in_gy = True
                    if has_self_in_gy or any('墓地' in (e.condition_text + e.effect_text) for e in card.effects):
                        is_gy_watcher = True
                        break
    if is_gy_watcher:
        score += 0.3  # GY-watcher子类型额外溢价（墓地监视设计优雅度）

    # P52-FIX-4: IGNITION效果"出场即用"VUL豁免（续）——去除威胁修正
    # ATK/场地区域惩罚已在前面跳过，此处仅处理去除密度修正
    # 仅反制"召唤被无效"可影响IGNITION效果→威胁×0.20
    if is_ignition_only:
        if profile["removals"] > 15:
            score -= 0.3  # 仅0.20×1.5=0.3（大幅降低）
        elif profile["removals"] > 8:
            score -= 0.1  # 仅0.20×0.5=0.1
    elif has_self_destruct_on_summon and self_destruct_is_mandatory:
        # P36: 出场即自毁→对手仅在召唤无效窗口能干扰
        # 对手去除威胁值×0.15
        removal_threat = 0.0
        if profile["removals"] > 15:
            removal_threat = 1.5
        elif profile["removals"] > 8:
            removal_threat = 0.5
        score -= removal_threat * 0.15  # 仅15%威胁生效
    else:
        # 正常：对手去除密度修正
        if profile["removals"] > 15: score -= 1.5
        elif profile["removals"] > 8: score -= 0.5

    # P55-ARCH-3: CoLinkModel——连接状态影响VUL
    if card.monster_type and card.monster_type.name == "LINK" and card.link_arrow_count > 0:
        from probability_tables import estimate_linked_probability
        diagonal_arrows = {'↙', '↗', '↖', '↘'}
        has_diag = any(a in diagonal_arrows for a in (card.link_arrows or set()))
        P_linked = estimate_linked_probability(
            card.link_arrow_count, 0.3,
            has_diagonal_arrows=has_diag
        )
        # co_linked_survival_bonus已移至Section 2（基于spec的link_density公式）
        P_not_linked = 1.0 - P_linked
        if P_not_linked > 0.3:
            score -= min(P_not_linked * 1.5, 1.5)

        # P55-FIX-1: co_link_disruption_threat——通过破坏共链接关系间接解除保护
        # 对手可通过去除与C共链接的怪兽来间接解除C的连接状态保护
        # 共链接破坏威胁 = 对手有去除能力 × 单点故障权重 × P(连接时保护有价值)
        protection_depends_on_link = False
        for effect in card.effects:
            # 检测保护效果是否依赖连接状态（效果文本中的"连接状态"+保护关键词）
            if re.search(r'连接状态', effect.effect_text) and re.search(r'(?:不会|不被)(?:战斗|效果|成为)', effect.effect_text):
                protection_depends_on_link = True
                break
            # 补充检测：PASSIVE效果的IMMUNE原子且效果提及连接状态
            if effect.trigger_condition == TriggerCondition.PASSIVE and not effect.triggered_passive:
                for atom in effect.atoms:
                    if atom.type and "IMMUNE" in atom.type and '连接' in effect.effect_text:
                        protection_depends_on_link = True
                        break
                if protection_depends_on_link:
                    break
        
        if protection_depends_on_link:
            # 估算C与几只怪兽共链接
            # 基于link_arrow_count：平均共链接怪兽数 ≈ min(arrow_count/2, 2)
            if card.link_arrow_count >= 4:
                expected_co_linked_partners = 2.0  # 4箭头→约2只共链接
            elif card.link_arrow_count >= 3:
                expected_co_linked_partners = 1.5
            elif card.link_arrow_count >= 2:
                expected_co_linked_partners = 1.0
            else:
                expected_co_linked_partners = 0.5  # LINK-1几乎不共链接
            
            # === 共链接是单点故障吗？===
            if expected_co_linked_partners <= 1.0:
                co_link_is_single_point_of_failure = True
                co_link_dependency_weight = 0.80
            else:
                co_link_is_single_point_of_failure = False
                co_link_dependency_weight = 0.50
            
            # === 对手去除能力评估 ===
            opponent_removal_density = estimate_opponent_removal_density(opp)
            
            # === 共链接破坏威胁值 ===
            # P(linked): C处于连接状态的概率
            co_link_disruption_threat = opponent_removal_density * co_link_dependency_weight * P_linked
            
            # 威胁值映射到VUL扣分
            co_link_disruption_vul_penalty = co_link_disruption_threat * 2.5  # 映射系数
            co_link_disruption_vul_penalty = min(2.0, co_link_disruption_vul_penalty)  # 上限2.0
            score -= co_link_disruption_vul_penalty  # 降低score得分（越脆弱得分越低）
            score = max(0, score)  # 下限不低0

    # P53-ARCH-8: 超高ATK/DEF反向保护
    if card.atk and card.atk >= 5000:
        score += 1.5
    elif card.atk and card.atk >= 3000:
        score += 0.3
    if card.def_value and card.def_value >= 5000:
        score += 1.0
    elif card.def_value and card.def_value >= 3000:
        score += 0.3

    # P50-FIX-2: Indirect Threat Vector——条件自毁为对手创造额外去除路径
    for e in card.effects:
        for a in e.atoms:
            if a.type == 'PASSIVE_CONDITIONAL_SELF_DESTROY':
                # 对手可通过去除条件依赖物（如场地魔法）间接消灭C
                opponent_removal_density = profile["removals"] / max(len(opp), 1)
                score -= min(opponent_removal_density * 0.5, 1.5)
                break

    return clamp(score, 1, 10)


# ===== P41-6: 自发离场时间脆弱性评估 =====

def evaluate_self_departure_vulnerability(card: Card) -> float:
    """
    检测C是否有自身效果导致自动离场（灵魂怪兽回手、自毁、自除外等），
    评估对手"等待策略"的有效性折扣。返回自发离场脆弱性惩罚值∈[0, 2.5]。
    """
    has_self_departure = False
    departure_timing = None  # END_PHASE / IMMEDIATE / STANDBY_PHASE / BATTLE_PHASE
    departure_predictability = 1.0

    # 扫描C的效果，检测自身回手/送墓/除外模式
    for effect in card.effects:
        effect_text = getattr(effect, 'effect_text', '') or ''

        # 模式1：结束阶段回手（灵魂怪兽/Spirit-like）
        if re.search(r'(?:结束阶段|エンドフェイズ).*(?:这张卡|此卡).*(?:回到持有者手卡|返回手卡)', effect_text):
            has_self_departure = True
            departure_timing = "END_PHASE"
            departure_predictability = 1.0
            break

        # 模式2：自身作为cost解放（出场后自毁型）
        if effect.trigger_condition in (TriggerCondition.ON_SUMMON, TriggerCondition.ON_NORMAL_SUMMON):
            for a in effect.atoms:
                if a.type in ("DESTROY", "DESTROY_MASS"):
                    target_own = getattr(a, 'target_owner', None)
                    if target_own == 'OWN':
                        has_self_departure = True
                        departure_timing = "IMMEDIATE"
                        departure_predictability = 1.0
                        break
            if has_self_departure:
                break

        # 模式3：特定阶段自动除外
        if re.search(r'(?:这张卡|此卡).*(?:的回合).{0,10}(?:发动).*(?:这张卡|此卡).*(?:除外)', effect_text):
            has_self_departure = True
            departure_timing = "END_PHASE"
            departure_predictability = 0.9
            break

    if not has_self_departure:
        return 0.0

    # === 量化自发离场脆弱性 ===
    avg_removal_draw_turn = 4.0  # 默认对手去除卡期望出牌回合

    if departure_timing == "END_PHASE":
        expected_survival_turns = 1.0
        wait_strategy_value = max(0.0, (avg_removal_draw_turn - expected_survival_turns) / avg_removal_draw_turn)
    elif departure_timing == "IMMEDIATE":
        expected_survival_turns = 0.0
        wait_strategy_value = 1.0
    else:
        expected_survival_turns = 2.0
        wait_strategy_value = 0.5

    # === 修正因素 ===
    # 1. 离场后是否有"死后遗产"（如衍生物）→ 降低时间脆弱性
    if departure_timing == "END_PHASE":
        token_value_sum = 0.0
        for effect in card.effects:
            for atom in effect.atoms:
                if atom.type == "SS_TOKEN":
                    token_value_sum += getattr(atom, 'base_value', 1.3)
        if token_value_sum > 0:
            discount = max(0.4, 1.0 - token_value_sum / 5.0)
            wait_strategy_value *= discount

    # 2. 高ATK加速对手的"去除需求"
    if card.atk and card.atk >= 2500:
        wait_strategy_value *= 0.75

    # 2b. 低ATK反向修正：ATK<1500时对手更倾向于直接战破而非等待
    if card.atk is not None and card.atk < 1500:
        atk_low_correction = 1.0 + (1500 - card.atk) / 1500.0 * 0.25
        wait_strategy_value *= atk_low_correction

    # 3. ISD——出场成本越低，被回手后越不亏
    isd_raw = getattr(card, 'isd_raw', None)
    if isd_raw is not None and isd_raw < 6.0:
        wait_strategy_value *= 0.85

    # === P50-FIX-2·条件自毁脆弱性（conditional_self_destruct_vul）===
    # 当C有PASSIVE_CONDITIONAL_SELF_DESTROY（如"没有场地魔法→破坏"）时，
    # 对手可通过改变游戏状态间接触发C自毁——为对手创造了额外的去除路径
    indirect_removal_vul_penalty = 0.0
    if card.conditional_self_destruct is not None:
        csd = card.conditional_self_destruct
        # 基础间接威胁：对手去除条件卡（如场地魔法）→C自毁
        if csd.required_state_type == "FIELD_SPELL_ABSENT":
            # 对手去除我方场地魔法→C自毁。对手的场地去除卡（旋风、宇宙旋风等）
            # 现同时成为对C的间接去除卡——为对手创造额外攻击面
            P_opponent_has_spell_removal = 0.40  # 默认：约40%对局中对手有场地去除
            indirect_threat_base = P_opponent_has_spell_removal * 2.0  # →约0.8威胁
            # 修正：若对方场上也有场地魔法（C不自毁，条件为"没有场地魔法"非"没有己方场地魔法"）
            # C的存活依赖于双方任意一方维持场地→部分不可控→威胁修正×1.15
            if "没有场地魔法卡" in csd.condition_desc:
                indirect_threat_base *= 1.15
        else:
            P_opponent_has_removal = 0.35
            indirect_threat_base = P_opponent_has_removal * 2.5

        # can_be_prevented_by_player折扣：若玩家可主动维持条件（如放置场地魔法），
        # 则间接威胁部分可控→惩罚减轻
        if csd.can_be_prevented_by_player:
            indirect_threat_base *= 0.75

        # is_rule_destroy标志：规则破坏→不可代破、不可免疫→威胁值×1.3
        if csd.is_rule_destroy:
            indirect_threat_base *= 1.3

        indirect_removal_vul_penalty = min(2.5, indirect_threat_base)

    # === 最终自发离场脆弱性惩罚 ===
    self_departure_vul_penalty = wait_strategy_value * 3.0 + indirect_removal_vul_penalty
    # 上限2.5（不超过一次完整去除的等效扣分）
    self_departure_vul_penalty = min(2.5, self_departure_vul_penalty)

    return self_departure_vul_penalty


# ===== P57-FIX-5: 灵摆对局特性因子 =====

def _calc_pendulum_matchup_factor(card: Card, opp: list[Card]) -> float | None:
    """P57-FIX-5: 灵摆卡对局相性独立修正系数

    由四个子因素综合计算：
    (a) 灵摆区卡片脆弱性——对手S/T去除密度
    (b) 灵摆怪兽离场去额外卡组——免疫墓地除外/封印
    (c) 灵摆召唤的场面爆发——对手有"增殖的G"等手坑时额外惩罚
    (d) 灵摆刻度被去除的连环影响——刻度存活期望

    返回: pendulum_matchup_factor ∈ [0.8, 1.2]，非灵摆卡返回None
    """
    if card.pendulum_scale is None:
        return None

    profile = _profile_opponent(opp)
    factor = 1.0

    # (a) 灵摆区卡片脆弱性
    # 灵摆区不受怪兽战斗/效果影响，但可被S/T去除
    st_removal_density = profile.get("spell_count", 0) / max(len(opp), 1)
    # target_type_factor: S/T去除类=0.7, 通用去除类=0.3
    # 对手去除中约60%为S/T可去除，40%为通用
    st_target_ratio = 0.6
    st_removal_threat = st_removal_density * st_target_ratio * 1.5
    factor -= min(st_removal_threat, 0.15)  # 最多-0.15

    # (b) 灵摆离场去额外→免疫墓地除外/封印
    has_gy_hate = any(
        ("墓地" in (e.effect_text + e.condition_text) and
         ("除外" in e.effect_text or "不能" in e.effect_text))
        for c in opp for e in c.effects
    )
    if has_gy_hate:
        factor += 0.05  # 额外免疫溢价

    # (c) 灵摆召唤场面爆发→对手有"增殖的G"类手坑
    has_maxx_c_like = any(
        "抽" in (e.effect_text + e.condition_text) and
        "特殊召唤" in (e.effect_text + e.condition_text)
        for c in opp for e in c.effects if e.spell_speed >= 2
    )
    if has_maxx_c_like:
        factor -= 0.10  # 对手有召唤响应型手坑→额外惩罚

    # (d) 灵摆刻度被去除的连环影响
    # 对手S/T去除密度高→刻度期望存活时间缩短
    if st_removal_density > 0.3:
        factor -= 0.05  # 高S/T去除环境→刻度脆弱
    elif st_removal_density > 0.15:
        factor -= 0.02

    return clamp(factor, 0.8, 1.2)
