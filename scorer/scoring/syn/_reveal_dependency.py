"""_reveal_dependency — reveal 观看成本依赖协同（蛟龙② 观看炎属性怪兽类）

C 的效果发动依赖观看手卡中某属性怪兽（COST_REVEAL_WITH_ATTRIBUTE）。
D 中存在该属性怪兽 → 依赖可满足，每张该属性队友提供小协同（效果有发动基础）；
D 中无该属性怪兽 → 依赖落空（效果无法发动），负协同。
同一属性去重：choose 组（●炎/●炎·炎）共享同一 reveal 需求，只计一次。
"""

from model.card import ROW_MAIN, iter_effect_groups_full, meta_value

from ._weights import REVEAL_MISSING_PENALTY, REVEAL_PER_ALLY_BONUS, REVEAL_ALLY_CAP
from ._iter import iter_others


def _calc_reveal_dependency_synergy(card, deck):
    total = 0.0
    seen_attrs = set()
    for _, full, _ in iter_effect_groups_full(card, ROW_MAIN):
        for cost in meta_value(full, 'COSTS', []):
            if cost.type != 'COST_REVEAL_WITH_ATTRIBUTE':
                continue
            for sc in cost.scope_constraints:
                if sc.scope_type != 'ATTRIBUTE' or not sc.value:
                    continue
                if sc.value in seen_attrs:
                    continue
                seen_attrs.add(sc.value)
                n = sum(1 for c in iter_others(card, deck) if sc.value in c.cattr)
                if n == 0:
                    total += REVEAL_MISSING_PENALTY  # 卡组无该属性 → 效果空转
                else:
                    total += min(n, REVEAL_ALLY_CAP) * REVEAL_PER_ALLY_BONUS  # 有该属性队友 → 效果有发动基础
    return total
