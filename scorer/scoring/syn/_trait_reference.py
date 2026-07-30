"""_trait_reference — 由 syn.py 拆出(含 3 巨函数手术产物)"""

import re
from typing import Dict, List, Optional, Set, Tuple

from model.card import (
    Card, CardType, MonsterType, Effect, TriggerCondition, AtomEffect,
    CostAtom, CostEvent, ScopeCondition, TriggerConstraint,
    TargetType, TimingWord,
)


def _trait_named_reference_synergy(card, deck, trait_synergy, D_size):
    # ==================== P23-G6: Named Reference Graph（指名关联参考图） ====================
    # 若reference_graph_edges未填充，从C的已解析效果中构建TO/TI/NAMED_REF三方向边
    if not getattr(card, 'reference_graph_edges', None):
        _populate_reference_graph_edges(card)
    # 对D中每张与C有指名关联的卡，计算named_reference_synergy
    named_reference_synergy = 0.0
    if hasattr(card, 'reference_graph_edges') and card.reference_graph_edges:
        for edge in card.reference_graph_edges:
            # edge: (target_name, edge_type, weight)
            if isinstance(edge, (list, tuple)) and len(edge) >= 3:
                target_name, edge_type, weight = edge[0], edge[1], edge[2]
            elif isinstance(edge, (list, tuple)) and len(edge) == 2:
                target_name, weight = edge[0], edge[1]
                edge_type = "TO"
            else:
                continue
            target_card = next(
                (X for X in deck if X.name == target_name),
                None
            )
            if target_card is not None and target_card.name != card.name:
                named_reference_synergy += weight * 0.5  # 直接指名关联
                # P23-G6: 间接字段协同 —— A 间接获得 target_card 所属字段的协同通路
                for arch in target_card.archetypes:
                    for X in deck:
                        if arch in X.archetypes and X.name != card.name:
                            named_reference_synergy += weight * 0.3  # 间接字段协同
    else:
        # 极端回退：从named_references字段（仅覆盖NAMED_REF）
        for ref_name in card.named_references:
            target_card = next(
                (X for X in deck if X.name == ref_name),
                None
            )
            if target_card is not None:
                named_reference_synergy += 0.6 * 0.5  # 默认weight=0.6
    # 归一化
    if D_size > 1:
        named_reference_synergy = named_reference_synergy / (D_size - 1)
    trait_synergy += named_reference_synergy
    return trait_synergy


def _populate_reference_graph_edges(card):
    """P23-G6: 从卡C的已解析效果中构建reference_graph_edges（TO/TI/NAMED_REF三方向）

    spec §5.6.1:
    - TO方向：从C的效果atom中指向其他卡精确卡名的引用（weight=1.0）
    - TI方向：C的trigger condition中指向精确卡名的引用（weight=0.8）
    - NAMED_REF方向：从「」包围的卡名文本引用（weight=0.6）
    """
    edges = []
    seen_targets: Set[Tuple[str, str]] = set()  # (target_name, edge_type)

    # 1. TO 方向：遍历所有effect的atom，寻找SEARCH/SS/RECOVER/PLACE/MILL类atom中的EXACT_NAME scope
    for eff in card.effects:
        for atom in eff.atoms:
            _is_ref_type = (
                atom.type.startswith("SEARCH")
                or atom.type.startswith("SS_")
                or atom.type.startswith("RECOVER")
                or atom.type.startswith("PLACE")
                or atom.type.startswith("MILL")
            )
            if not _is_ref_type:
                continue
            for scope_group in atom.scopes_groups:
                for scope in scope_group:
                    if (getattr(scope, 'scope_type', None) == "EXACT_NAME"
                            and scope.value
                            and scope.value != card.name):
                        key = (scope.value, "TO")
                        if key not in seen_targets:
                            seen_targets.add(key)
                            edges.append((scope.value, "TO", 1.0))

        # 2. TI 方向：trigger_condition为SELF_SPECIAL_SUMMONS_EXACT_NAME时，
        #    从效果文本中提取精确卡名
        if eff.trigger_condition == TriggerCondition.SELF_SPECIAL_SUMMONS_EXACT_NAME:
            _ti_text = eff.condition_text or eff.effect_text or ""
            _ti_m = re.search(r'「([^」]+)」', _ti_text)
            if _ti_m and _ti_m.group(1) and _ti_m.group(1) != card.name:
                key = (_ti_m.group(1), "TI")
                if key not in seen_targets:
                    seen_targets.add(key)
                    edges.append((_ti_m.group(1), "TI", 0.8))

    # 3. NAMED_REF 方向：从named_references（已在card_db.py中从「」扫描获得）
    for ref_name in card.named_references:
        key = (ref_name, "NAMED_REF")
        if key not in seen_targets:
            seen_targets.add(key)
            edges.append((ref_name, "NAMED_REF", 0.6))

    card.reference_graph_edges = edges


# ===== P51-ARCH-5: 字段协同不对称性（Synergy Asymmetry） =====
