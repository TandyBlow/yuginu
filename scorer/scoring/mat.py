"""
scoring/mat.py v3 — D₄ 对局相性（完整对手卡组分析）
含§6.1-6.3全部内容 + P39修复项
"""

import re
from math import comb

from model.card import Card, CardType, MonsterType, Effect, TriggerCondition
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

    # 3. 代破 = 软阻抗绕过 (§6.1: DESTROY_SUBSTITUTE)
    # spec: 仅当对手干扰是"破坏"类时代破才贡献DB值
    has_sub_trigger = any(e.trigger_condition == TriggerCondition.PASSIVE_SUBSTITUTE for e in card.effects)
    has_sub_atom = any(a.type == "DESTROY_SUBSTITUTE" for e in card.effects for a in e.atoms)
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
            a.type == "DESTROY_SUBSTITUTE" for e in o_j.effects for a in e.atoms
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
    effective_atk = card.atk
    if card.card_type == CardType.MONSTER and not is_ignition_only:
        for e in card.effects:
            if e.trigger_condition in (
                TriggerCondition.PASSIVE,
                TriggerCondition.PASSIVE_SUBSTITUTE,
                TriggerCondition.PASSIVE_META_GRANT,
            ):
                for a in e.atoms:
                    if a.type and a.type.startswith("ATK_GAIN"):
                        # 估算PASSIVE ATK增益：默认+500ATK（从base_value 0.38反推≈500/500*0.38）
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
                if def_val < 2000:
                    # 低DEF + 封锁→翻转即失效，战破风险高
                    is_floodgate_flip_vul = True
                    score -= 1.2  # 复合风险惩罚
                elif def_val < 2500:
                    # 中DEF→有一定生存力但翻转仍危险
                    score -= 0.5

    # P29-GAP-4: VUL条件性保护动态脆弱性折扣
    # 保护效果有触发条件（非始终生效）→保护不完整→脆弱性增加
    for e in card.effects:
        for a in e.atoms:
            if a.type and a.type.startswith("IMMUNE"):
                # 免疫/保护有触发条件约束
                if e.trigger_constraint is not None:
                    score -= 0.6  # 条件性保护→部分脆弱
                elif e.trigger_condition in (
                    TriggerCondition.ON_ACTIVATION,
                    TriggerCondition.ON_ACTIVATION_CONDITIONAL,
                ):
                    score -= 0.4  # 仅发动回合保护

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
    if card.monster_type == MonsterType.LINK and not is_designed_floater and not is_ignition_only:
        score -= 1.0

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

    # P47-SYSFIX-GAP13: 光环怪兽死亡连锁反应——C是光环怪兽时，死亡影响全队
    for e in card.effects:
        if e.trigger_condition == TriggerCondition.PASSIVE:
            for a in e.atoms:
                if a.protection_target in ("SCOPE_OTHERS", "SCOPE_ALL"):
                    # 光环怪兽战略价值高→对手优先去除→VUL降低
                    score -= 0.8  # 战略级脆弱性
                    break

    # P39-8: 通用墓地脆弱性评估（全怪兽覆盖）
    # 对手可通过D.D.乌鸦、墓穴的指名者、王家之谷、屋敷童等手段干扰墓地中的任何怪兽
    # spec: P_any_gy_threat = 1 - ∏(1-p) → ~0.69
    from probability_tables import GENERIC_GY_THREAT_LEVELS
    if card.card_type == CardType.MONSTER:
        # 计算对手有至少1张墓地干扰卡的概率（使用乘积公式，spec §P39-8）
        P_none = 1.0
        for p in GENERIC_GY_THREAT_LEVELS.values():
            P_none *= (1.0 - p)
        P_any_gy_threat = 1.0 - P_none  # ≈ 0.69
        base_gy_threat = P_any_gy_threat
        # 检查C在墓地中是否有保护效果
        has_gy_protection = False
        for e in card.effects:
            for a in e.atoms:
                if a.type in ("DESTROY_SUBSTITUTE", "BANISH_IMMUNE", "IMMUNE_ACTIVATED_EFFECTS"):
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

    # 8. P39-1: VUL最优表示形式策略
    # 高DEF卡可守备表示规避战斗破坏（IGNITION豁免：已兑现效果，不需要）
    if not is_ignition_only:
        if card.def_value and card.def_value >= 2000 and card.atk and card.atk < 2000:
            score += 0.5  # 守备表示策略价值

    # 9. P37: DEFENSIVE_BURDEN — 高ATK带来的防御负担（IGNITION豁免：效果已兑现）
    if not is_ignition_only and card.atk and card.atk >= 3000:
        score -= 0.3  # 高ATK = 高价值目标，对手优先去除

    # 10. P41-6: 自发离场脆弱性
    has_self_return = any(a.type == "SELF_RETURN_TO_HAND" for e in card.effects for a in e.atoms)
    if has_self_return: score += 0.5  # 回手=避免被去除
    # P36: 出场即自毁型怪兽 VUL 豁免——已在上方ATK/floodgate跳过惩罚
    # 必发自毁时，对手去除威胁值×0.15（仅召唤被无效可影响）
    if has_self_destruct_on_summon:
        if self_destruct_is_mandatory:
            pass  # 场上stat_vul=0、floodgate_vul=0已在上面跳过
            # 保留的脆弱性维度：仅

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
        if P_linked > 0.5:
            score += min((P_linked - 0.5) * 2.0, 1.0)
        P_not_linked = 1.0 - P_linked
        if P_not_linked > 0.3:
            score -= min(P_not_linked * 1.5, 1.5)

        # P55-FIX-1: co_link_disruption_threat——通过破坏共链接关系间接解除保护
        # 对手可通过去除与C共链接的怪兽来间接解除C的连接状态保护
        # 威胁值 = opponent_removal_density × P(co_link_is_single_point_of_failure) × (1 - P_linked)
        # 若C仅与1只怪兽共链接→去除那一只即可解除保护→权重=0.8
        # 若与2只以上共链接→需去除至少ceil(N/2)+1只→权重=0.5
        has_link_state_protection = any(
            re.search(r'连接状态', e.effect_text) and re.search(r'(?:不会|不被)(?:战斗|效果|成为)', e.effect_text)
            for e in card.effects
        )
        if has_link_state_protection:
            # 估算C的共链接怪兽数量
            est_co_linked = max(1, int(card.link_arrow_count * 0.5))  # 箭头指向自身的怪兽≈箭头数/2
            # co_link_dependency权重
            if est_co_linked == 1:
                co_link_weight = 0.8  # 仅1只共链接→去除即可解除
            else:
                co_link_weight = 0.5  # 多只→需去除半数以上
            
            opponent_removal_density = profile["removals"] / max(len(opp), 1)
            co_link_threat = opponent_removal_density * co_link_weight * (1.0 - P_linked) * 3.0
            score -= min(co_link_threat, 2.5)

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
