"""_effect_access — 消费方统一访问契约：效果组（EffectMeta + 原子列表）遍历。

去 Effect 包装后的统一入口。ceffects 行 = 平铺 AtomEffect，每效果组以 EFFECT_HEAD 原子
开头（payload=EffectMeta 结构体），其后为该组的粒度原子，effect_id 归组。本模块按
EFFECT_HEAD 切分供给效果组。消费方禁止直接遍历 ceffects 行。
"""


_EFFECT_HEAD = "EFFECT_HEAD"


def iter_effect_groups(card, row_idx):
    """按效果组遍历：yield (EffectMeta, atoms 列表)。row_idx 为 ROW_MAIN/ROW_PENDULUM/ROW_DECLARATION。

    以 EFFECT_HEAD 原子为组边界切分：head 的 payload 即组元数据，组内原子不含 head 本身；
    无 head 的行（空效果行）不 yield。
    """
    row = card.ceffects[row_idx]
    meta = None
    start = 0
    for i, a in enumerate(row):
        if a.type == _EFFECT_HEAD:
            if meta is not None:
                yield meta, row[start:i]
            meta = a.declaration_payload
            start = i + 1
    if meta is None and row:
        raise AssertionError(f'row {row_idx}: 平铺行有原子但无 EFFECT_HEAD 组头')
    if meta is not None:
        yield meta, row[start:]


def effect_heads(card, row_idx):
    """该行全部 EFFECT_HEAD payload（效果组元数据），顺序即效果组顺序。"""
    return [a.declaration_payload for a in card.ceffects[row_idx] if a.type == _EFFECT_HEAD]


def all_atoms(card, row_idx):
    """行内全部粒度原子（平铺，跨效果组；不含 EFFECT_HEAD 组头）。"""
    for _, atoms in iter_effect_groups(card, row_idx):
        yield from atoms


def meta_rows(card):
    """全部效果组元数据（3 行，与 ceffects 行对齐）。"""
    return [effect_heads(card, i) for i in range(3)]
