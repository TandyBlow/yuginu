"""isd_extensions.summon_cost — 由 split_isd_extensions.py 从 isd_extensions.py 逐字切出。"""

from database.card_db import TYPE_MONSTER
from utils import clamp
from model.card import Card, TriggerCondition, AtomEffect, TargetOwner, ROW_MAIN, iter_effect_groups_full, meta_value, has_declaration
import re

def summon_rule_cost_feasibility(card: Card, deck: list[Card] | None = None) -> float:
    """P53-ARCH-6/P53-ARCH-9: 召唤规则成本可行性
    基于 COST_TRIBUTE_THRESHOLD 的 N_expected 使用离散层级估算
    满足阈值型解放条件的难度。
    返回值 ∈ (0, 1]，值越大表示成本越容易满足。
    用于 ISD（整合战略深度）评分中的召唤规则成本修正。

    对应 spec §4.1.1 line 8295-8301:
    - N_expected ≤ 2 → feasibility=0.90
    - N_expected ≤ 4 → feasibility=0.55
    - N_expected > 4 → feasibility=0.25
    - COST_BANISH_FROM_DECK_NAMED等→ feasibility基于D中目标卡密度
    - 文本型（无具体数值）→ feasibility=0.50
    """
    worst = 1.0
    for _m, full, _atoms in iter_effect_groups_full(card, ROW_MAIN):
        for cost in meta_value(full, 'COSTS', []):
            if cost.type == "COST_TRIBUTE_THRESHOLD" and cost.threshold_converge is not None:
                tc = cost.threshold_converge
                n_exp = max(tc.N_expected, 1)
                # spec §4.1.1: 离散层级替代连续公式
                if n_exp <= 2:
                    feasibility = 0.90
                elif n_exp <= 4:
                    feasibility = 0.55
                else:
                    feasibility = 0.25
                worst = min(worst, max(feasibility, 0.01))
            elif cost.type == "COST_BANISH_FROM_DECK_NAMED":
                # P50-FIX-10: feasibility基于D中目标卡密度
                if deck is not None and cost.scope and cost.scope.scope_type == "EXACT_NAME":
                    target_name = cost.scope.value
                    count_in_D = sum(1 for c in deck if c.cname == target_name)
                    # 密度映射：0→0.0, 1→0.33, 2→0.67, 3+→1.0
                    density_feasibility = {0: 0.0, 1: 0.33, 2: 0.67}.get(min(count_in_D, 3), 1.0)
                    feasibility = max(density_feasibility, 0.01)
                else:
                    # 无D信息时使用默认保守估计
                    feasibility = 0.50
                worst = min(worst, feasibility)
    # 若无任何匹配cost类型 → 返回默认保守估计0.50
    if worst == 1.0:
        return 0.50
    return worst


def summon_rule_cost_ease(card: Card, deck: list[Card]) -> float:
    """P53-FIX-4: SUMMON_RULE的tribute_ease修正
    
    对于SUMMON_RULE涉及场上怪兽解放的场景，D中提供祭品支援的卡
    同样可以降低实际出场难度。
    
    返回值 ∈ [0, 1)，值越大表示支援越充分。
    effective_feasibility = summon_rule_cost_feasibility × (1 + summon_rule_cost_ease × 0.3)
    """
    import re as _re
    
    # D中能增加通召权的卡数
    extra_normal_count = 0
    # D中"可以作为N只解放"的卡数
    tribute_substitute_count = 0
    # D中能产生衍生物的卡数
    token_produce_count = 0
    # D中ATK≥2500怪兽数
    high_atk_count = 0
    # D中怪兽总数
    total_monsters = sum(1 for m in deck if m.ctype & TYPE_MONSTER)
    
    for other in deck:
        effect_text = (getattr(other, 'desc', '') or other.cdesc or '')
        
        # 检测增加通召权（ADDITIONAL_NORMAL_SUMMON_GRANT 声明原子读）
        if has_declaration(other, 'ADDITIONAL_NORMAL_SUMMON_GRANT'):
            extra_normal_count += 1
        
        # 检测代替祭品
        if _re.search(r'(?:可以作为\d只解放的代替|当作\d只(?:的)?解放|可以(?:把|将).*作为解放的代替|不需要解放|可以作为\d只的数量解放|可以作为\d只的(?:数量)?(?:解放|祭品))', effect_text):
            # 检查是否已通过原子提取为TRIBUTE_SUBSTITUTE_DOUBLE
            has_sub_atom = any(
                a.type == 'TRIBUTE_SUBSTITUTE_DOUBLE'
                for _, _, atoms in iter_effect_groups_full(other, ROW_MAIN) for a in atoms
            )
            if not has_sub_atom:
                # 未提取但文本匹配，仍计入
                pass
            tribute_substitute_count += 1
        
        # 检测衍生物产量
        if _re.search(r'(?:衍生物|token|Token|TOKEN)', effect_text):
            # 检查是否有SS_TOKEN原子
            has_token_atom = any(
                a.type == 'SS_TOKEN'
                for _, _, atoms in iter_effect_groups_full(other, ROW_MAIN) for a in atoms
            )
            if has_token_atom:
                token_produce_count += 1
        
        # 高ATK怪兽
        if hasattr(other, 'catk') and other.catk is not None and other.catk >= 2500:
            high_atk_count += 1
    
    # P53-FIX-4 公式
    ease = min(1.0,
        0.15  # 基础值（比通常召唤tribute_ease的0.20更低）
        + 0.25 * (extra_normal_count / 40.0)
        + 0.45 * (tribute_substitute_count / 40.0)
        + 0.55 * (token_produce_count / 2.0)  # 平均每回合衍生物产量≈count/1
        + 0.20 * (high_atk_count / max(5, total_monsters))
    )
    return ease
