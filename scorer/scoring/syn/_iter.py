"""_iter — SYN 组件共用的"卡组内其他卡"遍历惯用法（2026-10-02 整理包收拢）。

统一"排除 C 自身"的判断（全线语义按 cname 排除），替代各组件手写的
`for X in deck: if X.cname == card.cname: continue` 四行模式。
"""

from model.card import ROW_MAIN, iter_effect_groups, iter_effect_groups_full


def iter_others(card, deck):
    """D 中除 C 外的其他卡（按 cname 排除，与全线既有语义一致）。"""
    for other in deck:
        if other.cname != card.cname:
            yield other


def iter_other_groups(card, deck, row=ROW_MAIN):
    """(other, effect_id, atoms)：卡组内其他卡的每个效果组（轻量版，无 EffectMeta）。"""
    for other in iter_others(card, deck):
        for eid, atoms in iter_effect_groups(other, row):
            yield other, eid, atoms


def iter_other_groups_full(card, deck, row=ROW_MAIN):
    """(other, effect_id, full, atoms)：卡组内其他卡的每个效果组（含 EffectMeta）。"""
    for other in iter_others(card, deck):
        for eid, full, atoms in iter_effect_groups_full(other, row):
            yield other, eid, full, atoms
