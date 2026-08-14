"""_effect_access — 消费方统一访问契约：效果组（EffectMeta + 原子列表）遍历。

去 Effect 包装后的统一入口。Phase 2-3 从 Effect 行 + 对齐 meta 供给；Phase 4 换源平铺原子。
消费方禁止直接遍历 card.ceffects[row] 的 Effect，一律经本模块读。
"""


def iter_effect_groups(card, row_idx):
    """按效果组遍历：yield (EffectMeta, atoms 列表)。row_idx 为 ROW_MAIN/ROW_PENDULUM/ROW_DECLARATION。

    每组 = 一个效果的原子列表 + 其 EffectMeta（效果级字段）。meta 与效果组对齐。
    """
    row = card.ceffects[row_idx]
    metas = card.effect_meta[row_idx]
    assert len(metas) == len(row), f'row {row_idx}: effect_meta 与效果组不对齐 {len(metas)} vs {len(row)}'
    for meta, eff in zip(metas, row):
        yield meta, eff.atoms


def all_atoms(card, row_idx):
    """行内全部原子（平铺，跨效果组）。"""
    for _, atoms in iter_effect_groups(card, row_idx):
        yield from atoms


def meta_rows(card):
    """全部效果组元数据（3 行，与 ceffects 行对齐）。"""
    return card.effect_meta
