"""_effect_access — 消费方统一访问契约：效果组（EffectMeta + 原子列表）遍历。

去 Effect 包装后的统一入口。Phase 4 起 ceffects 行 = 平铺 AtomEffect（effect_id/seq 归组），
本模块按 effect_id groupby 供给效果组 + 对齐 effect_meta。消费方禁止直接遍历 ceffects 行。
"""


def iter_effect_groups(card, row_idx):
    """按效果组遍历：yield (EffectMeta, atoms 列表)。row_idx 为 ROW_MAIN/ROW_PENDULUM/ROW_DECLARATION。

    effect_meta 驱动切分平铺原子行：按 meta.id 顺序切连续段（平铺行 effect_id 单调非降）；
    空原子效果组 → 空列表（平铺行丢失空组信息，靠 meta 恢复）。
    """
    row = card.ceffects[row_idx]
    metas = card.effect_meta[row_idx]
    idx = 0
    for meta in metas:
        start = idx
        while idx < len(row) and row[idx].effect_id == meta.id:
            idx += 1
        if idx > start and row[start].effect_id != meta.id:
            raise AssertionError(f'row {row_idx}: 原子 effect_id {row[start].effect_id} 与 meta.id {meta.id} 不对齐')
        yield meta, row[start:idx]
    if idx < len(row):
        raise AssertionError(f'row {row_idx}: 平铺行有未归属原子 effect_id={row[idx].effect_id}（meta 缺项）')


def all_atoms(card, row_idx):
    """行内全部原子（平铺，跨效果组）。"""
    for _, atoms in iter_effect_groups(card, row_idx):
        yield from atoms


def meta_rows(card):
    """全部效果组元数据（3 行，与 ceffects 行对齐）。"""
    return card.effect_meta
