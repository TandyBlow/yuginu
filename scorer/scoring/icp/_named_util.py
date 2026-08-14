"""_named_util — 由 icp.py 拆出(含 calculate_effect_icp 手术产物)"""

import re
from typing import List, Optional, Set

from model.card import (
    Card, ROW_MAIN,
    iter_effect_groups,
)


def extract_exact_names(text: str) -> Set[str]:
    """从效果/成本文本中提取精确卡名引用（「XX」格式）

    排除字段引用模式：「XX」后跟怪兽/卡/魔法/陷阱等→字段引用而非精确卡名。

    Args:
        text: 效果或成本文本

    Returns:
        精确卡名集合
    """
    names = set()
    for m in re.finditer(r'「([^」]+)」', text):
        name = m.group(1)
        # 排除字段引用模式
        after = text[m.end():m.end()+5]
        if re.match(r'(?:怪兽|卡|魔法|陷阱|字段)', after):
            continue
        names.add(name)
    return names


def compute_base_ICP(card: Card, deck: Optional[List[Card]] = None) -> float:
    """计算C在不考虑任何指名卡依赖时的完整ICP

    与calculate_icp同义——ICP计算本身不内嵌指名卡依赖折扣
    （指名卡折扣在aggregator.score_card中外部调用）。

    Args:
        card: 待评估卡片
        deck: 卡组列表（可选，用于精准检测）

    Returns:
        ICP值（0~10）
    """
    from ._core import calculate_icp  # lazy: 避 _core↔_named_util 环
    return calculate_icp(card, deck)


def infer_required_location(card: Card, card_name: str) -> str:
    """推断指名卡在cost/effect中所需的区域位置

    基于启发式规则：
    1. 检查cost scope约束中的LOCATION类型
    2. 检查cost type推断位置
    3. 检查effect atom的source_locations
    4. 默认DECK

    Args:
        card: 当前被评估的卡片
        card_name: 指名卡名

    Returns:
        位置字符串: GY / FIELD / HAND / BANISH / DECK
    """
    for m, atoms in iter_effect_groups(card, ROW_MAIN):
        # 1. 检查cost scope指向此card_name的位置
        for cost in m.costs:
            # 检查scope_constraints中的LOCATION
            for sc in cost.scope_constraints:
                if sc.scope_type == "LOCATION":
                    val = sc.value.upper()
                    if val in ("GY", "FIELD", "HAND", "BANISH", "DECK"):
                        return val
            # 检查cost是否指向此card_name
            is_named_cost = (
                (cost.scope and cost.scope.scope_type == "EXACT_NAME" and cost.scope.value == card_name)
                or any(sc.scope_type == "EXACT_NAME" and sc.value == card_name for sc in cost.scope_constraints)
            )
            if is_named_cost:
                if cost.type in ("COST_BANISH_FROM_DECK_NAMED",):
                    return "DECK"
                elif cost.type in ("COST_BANISH", "COST_BANISH_SELF_FROM_GY",
                                   "COST_SEND_TO_GY", "COST_SEND_SELF_TO_GY",
                                   "COST_SEND_SELF_TO_GY_FROM_HAND"):
                    return "GY"
                elif cost.type in ("COST_BANISH_SELF", "COST_BANISH_SELF_FROM_FIELD",
                                   "COST_TRIBUTE_SELF", "COST_DESTROY_OWN",
                                   "COST_DESTROY_SELF", "COST_TRIBUTE"):
                    return "FIELD"
                elif cost.type == "COST_BANISH_FROM_HAND":
                    return "HAND"
                elif cost.type == "COST_DISCARD":
                    return "HAND"
                elif cost.type in ("COST_FUSION_MATERIAL_DECK", "COST_FUSION_MATERIAL_HAND",
                                   "COST_SYNCHRO_MATERIAL_FIELD", "COST_SYNCHRO_MATERIAL_HAND",
                                   "COST_XYZ_MATERIAL_FIELD", "COST_LINK_MATERIAL_FIELD"):
                    return "FIELD"
                return "GY"

        # 2. 检查effect atoms中scope指向此card_name的位置
        for atom in atoms:
            for scopes in atom.scopes_groups:
                for scope in scopes:
                    if scope.scope_type == "EXACT_NAME" and scope.value == card_name:
                        # 从atom的source_locations推断
                        if atom.source_locations:
                            first_loc = next(iter(atom.source_locations))
                            if first_loc in ("GY", "FIELD", "HAND", "BANISH", "DECK"):
                                return first_loc
                        # 从atom type推断位置
                        if atom.type and atom.type.startswith("SS_FROM"):
                            return "DECK"      # 特殊召唤→卡需在卡组
                        if atom.type and atom.type.startswith("SEARCH"):
                            return "DECK"      # 检索→卡需在卡组
                        if atom.type and atom.type.startswith("RECOVER"):
                            return "GY"        # 回收→卡需在墓地
                        if atom.type in ("DESTROY", "BOUNCE", "SPIN",
                                         "SEND_TO_GY", "BANISH", "TRIBUTE"):
                            return "FIELD"     # 去除→需在场上
                        if atom.type == "DRAW":
                            return "DECK"      # 抽卡→卡在卡组
                        if atom.type in ("LP_DAMAGE", "LP_DAMAGE_EQUAL_TO_ATK",
                                         "ATK_GAIN", "DEF_GAIN", "ATK_BECOME", "DEF_BECOME"):
                            return "FIELD"     # 数值变更→需在场上
                        break  # 使用第一个匹配的atom

    return "DECK"  # 默认
