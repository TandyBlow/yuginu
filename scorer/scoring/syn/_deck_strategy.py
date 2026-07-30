"""_deck_strategy — 由 syn.py 拆出(含 3 巨函数手术产物)"""

from typing import Dict, List, Optional, Set, Tuple

from model.card import (
    Card, CardType, MonsterType, Effect, TriggerCondition, AtomEffect,
    CostAtom, CostEvent, ScopeCondition, TriggerConstraint,
    TargetType, TimingWord,
)


from ._deck_density import _compute_density_metrics

def classify_deck_strategy(deck: List[Card]) -> str:
    """§5.1 卡组策略类型判定。

    基于D的7项密度指标，按优先级判定策略类型。
    若符合多条 → 选择指标最极端的那条。

    返回: COMBO / CONTROL / AGGRO / BURN / MILL_STRATEGY / MIDRANGE
    """
    metrics = _compute_density_metrics(deck)

    ss = metrics['ss_density']
    search = metrics['search_density']
    negation = metrics['negation_density']
    mill = metrics['mill_density']
    protection = metrics['protection_density']
    burn = metrics['burn_density']
    atk = metrics['median_atk']

    matching: List[Tuple[str, float]] = []

    # COMBO（展开型）
    if ss > 1.0 and search > 0.3 and negation > 0.2:
        matching.append(('COMBO', ss))

    # CONTROL（控制型）
    if negation > 0.8 and protection > 0.3:
        matching.append(('CONTROL', negation))

    # AGGRO（强攻型）
    if atk > 2000 and ss < 1.0:
        matching.append(('AGGRO', atk))

    # BURN（烧血型）
    if burn > 0.5:
        matching.append(('BURN', burn))

    # MILL_STRATEGY（削卡型）
    if mill > 0.3:
        matching.append(('MILL_STRATEGY', mill))

    if not matching:
        return 'MIDRANGE'

    # 若符合多条 → 选择指标最极端的那条
    # 对每个匹配的策略，使用其触发条件的指标值作为极端性度量
    matching.sort(key=lambda x: -x[1])
    return matching[0][0]


# ===== P60-TI-ALIGN: atom_matches_trigger =====
# spec §2.4.2 核心判定：效果产出（atom）与触发条件（trigger_condition）的匹配

# atom→trigger条件映射表（反向：从atom type到可匹配的TriggerCondition）
