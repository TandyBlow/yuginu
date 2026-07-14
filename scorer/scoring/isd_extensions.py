"""
scoring/isd_extensions.py — ISD扩展：仪式双通道、Token闭环、二重/同盟双态
"""

import re

from model.card import Card, CardType, MonsterType, Effect, TriggerCondition, AtomEffect
from utils import clamp


def ritual_isd_adjustment(card: Card, deck: list[Card]) -> float:
    """
    仪式召唤ISD修正 (P41-5, P45-GAP-RITUAL):
    - 双通道：场上解放 OR 墓地除外替代解放
    - Token可用于仪式解放 (P41-10)
    """
    if card.monster_type != MonsterType.RITUAL:
        return 0.0
    
    bonus = 0.0
    
    # 检查是否有墓地除外替代解放的路径
    has_alt_route = any(
        "从墓地" in (e.condition_text + e.effect_text) and "除外" in (e.condition_text + e.effect_text)
        for e in card.effects
    )
    if has_alt_route:
        bonus += 1.2  # 双通道使ISD提升
    
    # D中Token供给
    token_providers = sum(
        1 for other in deck
        if other.name != card.name
        for eff in other.effects
        for a in eff.atoms
        if a.type == "SS_TOKEN"
    )
    if token_providers:
        bonus += min(token_providers * 0.4, 1.5)  # Token可用于仪式解放
    
    # D中是否有对应仪式魔法
    if card.ritual_spell_required:
        ritual_spell_in_deck = any(
            card.ritual_spell_required in other.name
            for other in deck
        )
        if ritual_spell_in_deck:
            bonus += 1.0
        else:
            bonus -= 2.0  # 无仪式魔法→大幅降ISD
    
    return bonus


def ritual_source_restriction_multiplier(card: Card) -> float:
    """仪式素材来源受限ISD乘数 (P45-DIV-4)

    当仪式召唤的素材来源被限定为"仅场上"（而非标准"手卡·场上"）时，
    ISD额外×0.85（需场上先有怪 vs 手卡+场上双来源的标准仪式路径）。

    此修正在 ISD 计算中应用，而非在ICP的base_value中——
    素材来源限制影响的是"出场难度"而非"出场后的价值"。
    """
    if card.monster_type != MonsterType.RITUAL:
        return 1.0
    has_field_only = any(
        "只有场上" in (e.condition_text + e.effect_text) or
        re.search(r"只用自己场上", (e.condition_text + e.effect_text))
        for e in card.effects
    )
    if has_field_only:
        return 0.85  # spec: ISD额外×0.85
    return 1.0


def token_closed_loop_bonus(card: Card, deck: list[Card]) -> float:
    """
    Token→仪式解放闭环建模 (P41-10):
    如果D中有Token生成卡 + C需要解放 → 形成闭环
    """
    if card.card_type != CardType.MONSTER:
        return 0.0
    
    bonus = 0.0
    
    # C是否需要解放（上级召唤、仪式等）
    needs_tribute = (
        (card.level and card.level >= 5) or
        card.monster_type == MonsterType.RITUAL
    )
    
    if needs_tribute:
        token_count = sum(
            1 for other in deck if other.name != card.name
            for eff in other.effects
            for a in eff.atoms
            if a.type == "SS_TOKEN"
        )
        if token_count >= 2:
            bonus += 0.8  # 稳定Token供给
    
    # C自身是否生成Token（闭环：C→Token→仪式解放→C）
    generates_tokens = any(
        a.type == "SS_TOKEN"
        for eff in card.effects
        for a in eff.atoms
    )
    if generates_tokens and card.monster_type == MonsterType.RITUAL:
        bonus += 1.5  # 自产Token→自我解放→循环
    
    return bonus


def gemini_dual_state_isd(card: Card, deck: list[Card]) -> float:
    """
    二重怪兽双态ISD建模 (P45-GAP-GEMINI):
    - 通常态: 作为通常怪兽出场，低门槛
    - 效果态: 需要再度召唤（额外通召权消耗）
    """
    if not card.is_gemini:
        return 0.0
    
    # 通常态ISD基本同等级通常怪兽
    level = card.level or 4
    if level <= 4:
        normal_isd = 8.5
    elif level <= 6:
        normal_isd = 6.5
    else:
        normal_isd = 4.5
    
    # 效果态ISD = 通常态 - 再度召唤成本
    effect_isd = normal_isd - 2.0  # 额外通召权消耗
    
    # 双态取max（玩家可选择性停留于通常态）
    return max(normal_isd, effect_isd)


def union_equip_state_vul(card: Card, deck: list[Card]) -> float:
    """
    同盟怪兽装备态VUL修正 (P45-GAP-UNION):
    - 装备态留在魔陷区→不被怪兽攻击
    - 但可被魔陷去除
    """
    if not card.is_union:
        return 0.0
    
    vul_bonus = 0.0
    
    # 装备态: 免疫战斗破坏
    has_equip_ability = any(
        re.search(r"(?:当作装备卡|给.*装备|可以装备)", e.effect_text)
        for e in card.effects
    )
    if has_equip_ability:
        vul_bonus += 0.5  # 战斗免疫
        vul_bonus -= 0.3  # 魔陷区更易被风除去
    
    # 代破能力
    has_substitute = any(
        e.trigger_condition == TriggerCondition.PASSIVE_SUBSTITUTE
        for e in card.effects
    )
    if has_substitute:
        vul_bonus += 0.8  # 代破 = 双倍生存
    
    return vul_bonus


def trap_monster_dual_type_icp(card: Card, deck: list[Card]) -> float:
    """
    陷阱怪兽双重卡片类型ICP修正 (P45-GAP-TRAPMON):
    - 既是陷阱卡也是怪兽卡
    - 免疫针对怪兽/陷阱的单类型去除
    """
    if not card.is_trap_monster:
        return 0.0
    
    bonus = 0.0
    
    # 双类型免疫
    # 不会被"选场上1只效果怪兽"类效果选取（陷阱状态下不算怪兽）
    # 但会被"选场上1张魔法·陷阱卡"类效果选取
    # 净效果：略正向（对手需要更泛用的去除）
    bonus += 0.4
    
    # 陷阱态ATK/DEF
    if card.atk and card.atk >= 2000:
        bonus += 0.3
    
    return bonus

# P45-GAP-TOON: Toon怪兽ISD/OBB机制
def toon_isd_adjustment(card: Card, deck: list[Card]) -> float:
    if not card.is_toon: return 0.0
    bonus = 0.0
    has_toon_world = any('卡通世界' in c.name for c in deck)
    if has_toon_world: bonus += 2.0  # 有卡通世界 = 直接攻击
    else: bonus -= 1.0  # 无卡通世界 = 出场受限
    # Toon不能攻击的回合
    for e in card.effects:
        if '不能攻击' in e.effect_text:
            bonus -= 0.5
    return bonus

# P45-GAP-XYZCHANGE: 超量叠放替代ISD路径
def xyz_change_path_bonus(card: Card, deck: list[Card]) -> float:
    if card.monster_type and card.monster_type.name != 'XYZ': return 0.0
    bonus = 0.0
    # 检查是否有USE_RESTRICTION（"不能作为超量素材"）
    # P54-FIX-4: USE_RESTRICTION不阻止XYZ_CHANGE_PATH（叠放召唤不经过标准超量召唤流程）
    # 若C有XYZ_CHANGE_PATH且use_restriction类型为"不能作为XYZ素材"→该restriction不降低ISD
    has_xyz_material_restriction = any(
        e.trigger_condition.name == 'USE_RESTRICTION' and ('超量素材' in e.effect_text or 'XYZ素材' in e.effect_text)
        for e in card.effects
    )
    # 检查D中是否有可叠放的同阶级怪兽
    has_same_rank_xyz = False
    for other in deck:
        if other.monster_type and other.monster_type.name == 'XYZ' and other.rank == card.rank:
            has_same_rank_xyz = True
            break
    if has_same_rank_xyz:
        if has_xyz_material_restriction:
            # XYZ_CHANGE_PATH豁免："不能作为超量素材"不影响叠放召唤
            bonus += 0.8  # 叠放路径仍可用，不降低
        else:
            bonus += 0.8  # 可叠放 = ISD降低
    return bonus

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
def grave_vulnerability_bonus(card: Card, deck: list[Card]) -> float:
    """所有怪兽在墓地都可能被对方利用→墓地脆弱性建模"""
    if card.card_type.name != 'MONSTER': return 0.0
    bonus = 0.0
    # 高价值怪兽在墓地更危险(对方可能苏生)
    if card.atk and card.atk >= 2500:
        bonus -= 0.3  # 高ATK在墓地是对方苏生目标
    # 有效果的怪兽在墓地仍有价值
    has_grave_effect = any(
        e.trigger_condition.name in ('ON_SENT_TO_GY','ON_DESTROYED','ON_BANISHED')
        for e in card.effects
    )
    if has_grave_effect: bonus += 0.5  # 墓地效果=对手不敢随意送墓
    return bonus

# §4.2 P39-7: demand_driven_accessibility
def find_synchro_combinations(card: Card, deck: list[Card]) -> float:
    """§2.4.1.5b: MATERIAL_ROLE_FLEX — 同调素材角色翻转供给修正
    若D中有怪兽具有MATERIAL_ROLE_FLEX原子（可当作非调整使用），
    则为同调怪兽提供等效非调整素材供给，降低出场难度。
    """
    if not (card.monster_type and card.monster_type.name == 'SYNCHRO'):
        return 0.0
    # 查找D中具有MATERIAL_ROLE_FLEX的怪兽
    flex_providers = [
        other for other in deck
        if other.name != card.name
        for eff in other.effects
        for a in eff.atoms
        if a.type == 'MATERIAL_ROLE_FLEX'
    ]
    if not flex_providers:
        return 0.0
    # 每个提供者提供约0.3~0.5的等效非调整供给价值，上限1.2
    return min(len(flex_providers) * 0.4, 1.2)


def demand_driven_accessibility_bonus(card: Card, deck: list[Card]) -> float:
    """ACC需求驱动可达性: D中卡是否需要C?"""
    bonus = 0.0
    for other in deck:
        if other.name == card.name: continue
        # other的召唤条件需要card的字段/种族/属性/等级
        for e in other.effects:
            for a in e.atoms:
                for sg in (a.scopes_groups or []):
                    for s in sg:
                        st = s.scope_type if hasattr(s,'scope_type') else ''
                        sv = s.value if hasattr(s,'value') else ''
                        if st == 'ARCHETYPE' and sv in card.archetypes: bonus += 0.2
                        if st == 'RACE' and sv == card.race: bonus += 0.1
                        if st == 'LEVEL_EXACT' and sv == str(card.level or 0): bonus += 0.1
    return min(bonus, 2.0)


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
    for eff in card.effects:
        tc = eff.trigger_condition
        if tc in (
            TriggerCondition.ON_BANISHED,
            TriggerCondition.ON_BANISHED_FROM_HAND,
            TriggerCondition.ON_BANISHED_FROM_GY,
            TriggerCondition.ON_BANISHED_FROM_HAND_GY,
            TriggerCondition.ON_BANISHED_FROM_FIELD,
        ):
            has_ss_self_from_banish = any(a.type == 'SS_SELF_FROM_BANISH' for a in eff.atoms)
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
                    for eff2 in card.effects for a in eff2.atoms
                )
                has_self_banish_cost = any(
                    c.type in ('COST_BANISH_SELF', 'COST_BANISH_SELF_FROM_FIELD', 'COST_BANISH_SELF_FROM_GY')
                    for eff2 in card.effects for c in eff2.costs
                )
                if has_destroy_sub_banish_self or has_self_banish_cost:
                    banished_isd = min(10.0, banished_isd * 1.5)
                max_banished_isd = max(max_banished_isd, banished_isd)
    return max_banished_isd


def summon_rule_cost_feasibility(card: Card) -> float:
    """P53-ARCH-6/P53-ARCH-9: 召唤规则成本可行性
    基于 COST_TRIBUTE_THRESHOLD 的 N_expected 和 availability_factor
    计算满足阈值型解放条件的难度。
    返回值 ∈ (0, 1]，值越大表示成本越容易满足。
    用于 ISD（整合战略深度）评分中的召唤规则成本修正。

    对应 spec §3.4.5 SUMMON_RULE 应用项 4:
    "ISD中：N_expected和availability_factor用于计算summon_rule_cost_feasibility"
    """
    worst = 1.0
    for eff in card.effects:
        for cost in eff.costs:
            if cost.type == "COST_TRIBUTE_THRESHOLD" and cost.threshold_converge is not None:
                tc = cost.threshold_converge
                n_exp = max(tc.N_expected, 1)
                # 核心公式: feasibility = availability_factor / N_expected
                # availability_factor ∈ [0,1]: cost载体可得性越高越容易
                # N_expected: 需要消耗的怪兽数量越多越难
                base_feasibility = cost.availability_factor / n_exp
                # 阈值收敛惩罚：阈值越高，边际越难"刚好达标"
                converge = 1.0 + 0.1 * (tc.threshold_value // 2500)
                feasibility = base_feasibility / converge
                worst = min(worst, max(feasibility, 0.01))
    return worst


def poisson_cdf(k: int, lambda_: float) -> float:
    """
    泊松分布CDF：P(X ≤ k)
    spec P51新增·ARCH-4·ISD条件性出场成本因子
    """
    import math
    cdf = 0.0
    for i in range(k + 1):
        cdf += (lambda_ ** i) * math.exp(-lambda_) / math.factorial(i)
    return min(cdf, 1.0)


def calculate_conditional_ISD(card: Card, deck: list[Card]) -> float:
    """
    P51-ARCH-4: 计算包含自身祭品减免效果的怪兽的条件性ISD路径值。
    返回条件性出场路径的ISD（不含tribute_ease，由调用方与标准ISD取max）。
    与tribute_ease（D中他者提供的支援）正交。

    spec §4.1.1 P51新增·ARCH-4·ISD条件性出场成本因子:
    当卡片自身的效果文本声明"在条件X下可以不用解放作召唤"时
    （即包含CONDITIONAL_NORMAL_SUMMON_MODIFICATION触发条件），
    引入条件概率路径：ISD_conditional = conditional_isd_value × P(condition_met | D)。
    """
    # 标准ISD（纯静态等级→基础分）
    level = card.level or 0
    if 5 <= level <= 6:
        base_isd = 7.0
    elif level >= 7:
        base_isd = 4.0
    else:
        base_isd = 10.0  # Lv1-4无需祭品，不受影响

    # 检测是否有条件性祭品减免
    has_conditional_bypass = False
    conditional_isd_value = base_isd
    p_condition_met = 0.0

    for effect in card.effects:
        if effect.trigger_condition == TriggerCondition.CONDITIONAL_NORMAL_SUMMON_MODIFICATION:
            has_conditional_bypass = True

            # 提取减免后的等效ISD（免祭品→等同Lv4的10.0）
            # 对于双祭品减免（Lv7+）→等效ISD=7.0（仅需1祭品，而非2只）
            if level >= 7:
                effect_text = effect.effect_text or ''
                if '不用解放' in effect_text:
                    idx = effect_text.index('不用解放')
                    if '解放' not in effect_text[idx + 4:]:
                        conditional_isd_value = 10.0  # 完全免祭品
                    else:
                        conditional_isd_value = 7.0   # 减免1只，仍需1只
                else:
                    conditional_isd_value = 7.0
            elif 5 <= level <= 6:
                conditional_isd_value = 10.0  # 原本1祭品→免祭品
            else:
                conditional_isd_value = base_isd  # Lv1-4无需祭品，不受影响

            # === 条件满足概率 P(condition_met | D) ===
            condition_text = effect.condition_text or ''

            # 模式1：场上有N张以上字段卡（如"自己场上有「娱乐伙伴」卡2张以上存在"）
            if '场上有' in condition_text and '以上' in condition_text:
                import re as _re
                # 提取字段名（位于「」内）
                archetype_match = _re.search(r'「([^」]+)」', condition_text)
                threshold_match = _re.search(r'(\d+)张以上', condition_text)
                archetype = archetype_match.group(1) if archetype_match else ''
                threshold = int(threshold_match.group(1)) if threshold_match else 2

                # P(条件满足) = P(D中该字段卡铺开≥threshold张)
                field_card_count = sum(
                    1 for other in deck
                    if archetype and archetype in other.archetypes
                )
                # 简化估算：假设D中每3张该字段卡≈能铺开1张在场
                expected_on_field = field_card_count / 3.0
                # 用泊松分布近似估算 P(X ≥ threshold) = 1 - P(X ≤ threshold - 1)
                p_condition_met = 1.0 - poisson_cdf(threshold - 1, expected_on_field)
                # 范围限制
                p_condition_met = max(0.05, min(0.95, p_condition_met))

            # 模式2：通用条件（如"对方场上有怪兽存在"）
            elif '对方场上有' in condition_text:
                p_condition_met = 0.85
            elif '自己场上没有怪兽' in condition_text:
                p_condition_met = 0.60
            else:
                # 通用估计
                p_condition_met = 0.50

            break  # 只处理第一个CONDITIONAL_NORMAL_SUMMON_MODIFICATION效果

    if has_conditional_bypass:
        # === 条件性ISD公式 ===
        # ISD_conditional = conditional_isd_value × P(condition_met)
        isd_conditional = conditional_isd_value * p_condition_met
        return max(base_isd, isd_conditional)
    else:
        # 无条件减免路径→返回0（由调用方使用标准ISD）
        return 0.0