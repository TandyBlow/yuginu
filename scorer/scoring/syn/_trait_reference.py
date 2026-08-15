from model.card import get_trigger_condition

"""_trait_reference — 由 syn.py 拆出(含 3 巨函数手术产物)"""

from typing import Dict, List, Optional, Set, Tuple

from model.card import (
    Card, TriggerCondition, AtomEffect, ROW_MAIN,
    CostAtom, CostEvent, ScopeCondition, TriggerConstraint,
    TargetType, TimingWord,
    declaration_names, iter_effect_groups_full, meta_value,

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
                (X for X in deck if X.cname == target_name),
                None
            )
            if target_card is not None and target_card.cname != card.cname:
                named_reference_synergy += weight * 0.5  # 直接指名关联
    else:
        # 极端回退：从named_references字段（仅覆盖NAMED_REF）
        for ref_name in declaration_names(card, "NAME_REFERENCE"):
            target_card = next(
                (X for X in deck if X.cname == ref_name),
                None
            )
            if target_card is not None:
                named_reference_synergy += 0.6 * 0.5  # 默认weight=0.6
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
    for _, full, atoms in iter_effect_groups_full(card, ROW_MAIN):
        for atom in atoms:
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
                            and scope.value != card.cname):
                        key = (scope.value, "TO")
                        if key not in seen_targets:
                            seen_targets.add(key)
                            edges.append((scope.value, "TO", 1.0))

        # 2. TI 方向：trigger_condition为SELF_SPECIAL_SUMMONS_EXACT_NAME时，
        #    从 MENTIONS_CARD_NAME 原子取 cond_or_effect 首名（替代原文「」读）
        if get_trigger_condition(full) == TriggerCondition.SELF_SPECIAL_SUMMONS_EXACT_NAME:
            _mentions = meta_value(full, 'MENTIONS_CARD_NAME', None)
            _names = _mentions.get('cond_or_effect') if _mentions else None
            if _names:
                _name = _names[0]
                if _name and _name != card.cname:
                    key = (_name, "TI")
                    if key not in seen_targets:
                        seen_targets.add(key)
                        edges.append((_name, "TI", 0.8))

    # 3. NAMED_REF 方向：从named_references（已在card_db.py中从「」扫描获得）
    for ref_name in declaration_names(card, "NAME_REFERENCE"):
        key = (ref_name, "NAMED_REF")
        if key not in seen_targets:
            seen_targets.add(key)
            edges.append((ref_name, "NAMED_REF", 0.6))

    card.reference_graph_edges = edges


# ===== P51-ARCH-5: 字段协同不对称性（Synergy Asymmetry） =====
