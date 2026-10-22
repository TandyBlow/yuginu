"""_ti_value — TI 的价值/概率查询（2026-10-02 整理包自 _ti_matching.py 按语义边界拆出）。

匹配判定（atom_matches_trigger / 监听折扣）留在 _ti_matching.py；
本文件承载"被触发效果值多少、多大概率被触发"的估算查询。
"""

from typing import Optional

from model.card import (
    Card, ScopeCondition,
    get_trigger_condition, get_trigger_decl, meta_value,
)


def get_effect_value(target_card: Card, atoms) -> float:
    """估算触发效果的ICP价值（spec TI_score公式中的trigger_value）

    取该效果所有原子的base_value绝对值之和作为触发后的价值。
    若效果无有效原子，返回默认值0.5。

    Args:
        target_card: 被触发卡X（用于上下文，暂未使用）
        atoms: 被触发效果的原子列表（去 Effect 包装后由调用方传入）

    Returns:
        trigger_value: 该触发效果的ICP价值估值
    """
    # 2026-08-11: 跳过 is_meta（TRIGGER 触发原子，base=0 不应按 0.5 计入）与 is_multiplier（freq 乘数原子）
    value = sum(abs(a.base_value) if a.base_value != 0.0 else 0.5
                for a in atoms if a.type and not a.is_meta and not a.is_multiplier)
    if value == 0.0:
        return 0.5
    return value


def get_trigger_probability(atom_type: str, full: Optional[list] = None) -> float:
    """获取触发概率（spec §2.4.2 触发概率表）

    基于C的产出性质和效果类型估算触发概率。

    Args:
        atom_type: 产出原子类型
        full: 效果组原子全列表（读 MANDATORY/SPELL_SPEED/OPPONENT_TURN_MENTION/TRIGGER_* 原子）

    Returns:
        触发概率 ∈ [0.0, 1.0]
    """
    from probability_tables import TI_TRIGGER_PROBABILITY

    if full is None:
        return TI_TRIGGER_PROBABILITY["OPTIONAL_CONDITIONAL"]

    # 必发效果
    if meta_value(full, 'MANDATORY', False):
        return TI_TRIGGER_PROBABILITY["MANDATORY"]

    # 主动发动且激活后必然产生该产出
    tc_name = get_trigger_condition(full).name if hasattr(get_trigger_condition(full), 'name') else ''
    ignition_types = {'IGNITION', 'IGNITION_FROM_HAND', 'IGNITION_FROM_PENDULUM_ZONE',
                      'CONDITIONAL_IGNITION_FROM_HAND', 'CONDITIONAL_IGNITION_FROM_GY',
                      'CONDITIONAL_IGNITION_FROM_HAND_GY', 'CONDITIONAL_IGNITION_FROM_BANISH'}
    if tc_name in ignition_types:
        return TI_TRIGGER_PROBABILITY["ACTIVE_CERTAIN"]

    # 需要在对手回合发动的效果（保留 spell_speed>=2 门控：SPELL_SPEED 原子仅 !=1 发射，缺省回退 1）
    if meta_value(full, 'SPELL_SPEED', 1) >= 2:
        if meta_value(full, 'OPPONENT_TURN_MENTION', None) is not None:
            return TI_TRIGGER_PROBABILITY["OPPONENT_TURN"]

    # 2026-08-16 阶段B: 触发三元组——响应对象玩家侧（替代旧 constraint 误判）
    _decl = get_trigger_decl(full)
    if _decl.player_side == 'OPPONENT':
        return TI_TRIGGER_PROBABILITY["OPPONENT_COOPERATION"]
    # 响应型触发 + 内容约束（灰流丽型：响应任意玩家的检索/特召/送墓类效果）→ 窗口收窄
    if _decl.content_filters:
        return TI_TRIGGER_PROBABILITY["RESPONSIVE_CONTENT"]

    # 需要对手配合（约束型，非三元组路径）
    if get_trigger_decl(full).trigger_constraint:
        ct = get_trigger_decl(full).trigger_constraint.constraint_type if hasattr(get_trigger_decl(full).trigger_constraint, 'constraint_type') else ''
        if ct and 'OPPONENT' in ct:
            return TI_TRIGGER_PROBABILITY["OPPONENT_COOPERATION"]

    # 选发但有明确条件
    return TI_TRIGGER_PROBABILITY["OPTIONAL_CONDITIONAL"]


def get_effect_raw_value(target_card: Card, atoms) -> float:
    """
    spec §补充7: 获取效果的原始ICP价值（get_effect_value的spec别名）

    委托给 get_effect_value，保持spec命名一致性。
    取该效果所有原子的base_value绝对值之和作为触发后的价值。
    """
    return get_effect_value(target_card, atoms)


def scope_matches_card(scope_cond: ScopeCondition, card: Card) -> bool:
    """
    spec §补充7: 检查卡card是否匹配单个scope条件。

    委托给 icp.match_single_scope，保持spec命名一致性。
    """
    from scoring.icp import match_single_scope
    return match_single_scope(scope_cond, card)
