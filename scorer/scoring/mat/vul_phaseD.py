from model.card import get_trigger_condition, get_trigger_decl

"""vul_phaseD — 由 mat.py 拆出(surgery 后切片)"""

from database.card_db import TYPE_MONSTER
from math import comb

from model.card import Card, TriggerCondition, ROW_MAIN, iter_effect_groups_full, all_atoms, meta_value
from database.card_db import TYPE_TOKEN, TYPE_LINK
from utils import clamp

from ._common import estimate_opponent_removal_density
from .vul_helpers import evaluate_self_departure_vulnerability

def _vul_phaseD(card, opp, profile, ctx, score):
    is_designed_floater = ctx["is_designed_floater"]
    is_ignition_only = ctx["is_ignition_only"]
    has_self_destruct_on_summon = ctx["has_self_destruct_on_summon"]
    self_destruct_is_mandatory = ctx["self_destruct_is_mandatory"]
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
    is_token = bool(card.ctype & TYPE_TOKEN)
    if is_token: score -= 3.0  # Token离场即消灭，不能回手/回卡组

    # P48-FIX-4: designed_floater VUL修正——浮游卡的脆弱性是设计意图
    # 被破坏后产生正面价值 → 破坏不应在VUL维度中被过度惩罚
    if is_designed_floater:
        score += 1.0  # 浮游设计命意修正：脆弱=价值前提，非纯负面

    # P49-FIX-7: GY-watcher（墓地监视者）子模式检测与额外溢价
    # 条件：activation_source=GY + 非自身主语触发 + 战斗/破坏/送墓事件 + ATK<1500
    is_gy_watcher = False
    if is_designed_floater:
        for m, full, _ in iter_effect_groups_full(card, ROW_MAIN):
            if meta_value(full, 'ACTIVATION_SOURCE', None) == 'GY':
                tc_name = get_trigger_condition(full).name if hasattr(get_trigger_condition(full), 'name') else str(get_trigger_condition(full))
                # 非自身主语触发：触发事件的主体不是C自身
                non_self_triggers = {
                    "ON_BATTLE_DESTROYED_MONSTER_ALL",
                    "ON_BATTLE_DESTROYED_ARCHETYPE_MONSTER",
                    "ON_BATTLE_DESTROYED_OPPONENT_MONSTER",
                }
                if tc_name in non_self_triggers:
                    # 检查trigger_constraint含SELF_IN_GY（墓地监视模式）
                    has_self_in_gy = False
                    if get_trigger_decl(full).trigger_constraint is not None:
                        tc_str = get_trigger_decl(full).trigger_constraint.name if hasattr(get_trigger_decl(full).trigger_constraint, 'name') else str(get_trigger_decl(full).trigger_constraint)
                        if 'SELF_IN_GY' in tc_str or 'GY' in tc_str:
                            has_self_in_gy = True
                    if has_self_in_gy or any(meta_value(full2, 'GY_INVOLVED', False) for _, full2, _ in iter_effect_groups_full(card, ROW_MAIN)):
                        is_gy_watcher = True
                        break
    if is_gy_watcher:
        score += 0.3  # GY-watcher子类型额外溢价（墓地监视设计优雅度）

    # P52-FIX-4: IGNITION效果"出场即用"VUL豁免（续）——去除威胁修正
    # ATK/场地区域惩罚已在前面跳过，此处仅处理去除密度修正
    # 仅反制"召唤被无效"可影响IGNITION效果→威胁×0.20
    # 注：框架 §6.3 P48 的"全IGNITION怪兽按整体分数替换为 VUL = gy_vul ≈ 1.3"规则
    # 有意不实现——它与 P1-5 离散架构决策（逐子维度加减分）相矛盾；
    # 本处去除密度桶 ×0.20 折扣即为对齐部分，其余维持离散式累加，不整体替换分数。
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
    if card.ctype & TYPE_LINK and card.link_arrow_count > 0:
        from probability_tables import estimate_linked_probability
        diagonal_arrows = {'↙', '↗', '↖', '↘'}
        has_diag = any(a in diagonal_arrows for a in (card.carrows or set()))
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
        for m, full, atoms in iter_effect_groups_full(card, ROW_MAIN):
            # 检测保护效果是否依赖连接状态（LINK_CONDITIONED_PROTECTION 原子读）
            _lcp = meta_value(full, 'LINK_CONDITIONED_PROTECTION', None) or {}
            if _lcp.get('link_state_immune'):
                protection_depends_on_link = True
                break
            # 补充检测：PASSIVE效果的IMMUNE原子且效果提及连接状态
            if get_trigger_condition(full) == TriggerCondition.PASSIVE and not meta_value(full, 'TRIGGERED_PASSIVE', False):
                if _lcp.get('link_mention'):
                    for atom in atoms:
                        if atom.type and "IMMUNE" in atom.type:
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
    if card.catk and card.catk >= 5000:
        score += 1.5
    elif card.catk and card.catk >= 3000:
        score += 0.3
    if card.def_value and card.def_value >= 5000:
        score += 1.0
    elif card.def_value and card.def_value >= 3000:
        score += 0.3

    # P50-FIX-2: Indirect Threat Vector——条件自毁为对手创造额外去除路径
    for a in all_atoms(card, ROW_MAIN):
        if a.type == 'PASSIVE_CONDITIONAL_SELF_DESTROY':
            # 对手可通过去除条件依赖物（如场地魔法）间接消灭C
            opponent_removal_density = profile["removals"] / max(len(opp), 1)
            score -= min(opponent_removal_density * 0.5, 1.5)
            break
    return score
