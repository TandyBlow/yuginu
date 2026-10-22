"""_ns — 由 syn.py 拆出(含 3 巨函数手术产物)"""


from model.card import (
    ROW_MAIN,
    all_atoms, iter_effect_groups_full, meta_value,
)


from ._weights import NS_SELF_LOCK_CONFLICT, NS_RESOURCE_COMPETITION
from ._iter import iter_others


def _calc_ns(card, deck):
    """§5.4 负协同（Negative Synergy, NS）
    精确对应spec公式：
      - 自肃冲突：+NS_SELF_LOCK_CONFLICT(2.0)（C的自肃封锁了X的核心效果）
      - 资源冲突：+NS_RESOURCE_COMPETITION(1.5)（C和X竞争同一类资源）
    """
    ns = 0.0
    # 收集C的自肃（LOCK原子）
    c_locks = []
    for atom in all_atoms(card, ROW_MAIN):
        if atom.type and atom.type.startswith("LOCK"):
            c_locks.append(atom.type)

    for other in iter_others(card, deck):
        # 自肃冲突：C的LOCK封锁了X的核心效果
        if c_locks:
            for o_atom in all_atoms(other, ROW_MAIN):
                if o_atom.type and o_atom.type.startswith("SS_") and any(
                    lock_type in ("LOCK_SS_FROM_DECK", "LOCK_SS_FROM_EXTRA", "LOCK_SS_FROM_GY", "LOCK_NO_SS_AT_ALL", "LOCK_SEARCH_DECK")
                    for lock_type in c_locks
                ):
                    ns += NS_SELF_LOCK_CONFLICT  # C的自肃封锁了X的核心效果
                    break

        # 资源冲突（2026-10-02c 用户裁决收紧）：仅当双方 cost 指名同一张具体卡
        # （如都要求除外『青眼白龙』）才算抢资源；同类型代价（都除外/都送墓/都解放）
        # 不再构成冲突——除外怪兽与除外陷阱互不抢池。
        if _cost_named_targets(card) & _cost_named_targets(other):
            ns += NS_RESOURCE_COMPETITION  # 抢同一张指名卡

    return ns


def _cost_named_targets(card):
    """C 的 cost 指名的具体卡名集合（EXACT_NAME scope，含单体 scope 与列表约束）。"""
    names = set()
    for _, full, _ in iter_effect_groups_full(card, ROW_MAIN):
        for cost in meta_value(full, 'COSTS', []):
            scopes = list(getattr(cost, 'scope_constraints', None) or [])
            single = getattr(cost, 'scope', None)
            if single is not None:
                scopes.append(single)
            for sc in scopes:
                if getattr(sc, 'scope_type', None) == 'EXACT_NAME' and getattr(sc, 'value', ''):
                    names.add(sc.value)
    return names

