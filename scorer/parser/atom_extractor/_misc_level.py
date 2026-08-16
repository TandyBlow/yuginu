"""_misc_level — 由 _misc_atoms.py 拆出: 等级/属性/种族变更"""

import re
from model.card import AtomEffect

def _extract_misc_level(atoms: list[AtomEffect], text: str, card):
    """提取等级变更、属性赋予/变更、种族赋予/变更原子"""
    # LEVEL_CHANGE（等级变更）
    level_change_self = re.search(
        r'(?:这张卡的)?(?:等级|星级)[^。\n]{0,20}(?:变成|变为)(\d+)星|'
        r'(?:这张卡的)?(?:等级|星级)[^。\n]{0,20}(?:上升|下降)(\d+)|'
        r'(?:把)?(?:这张卡的)?(?:等级|星级).{0,15}当作(\d+)星|'
        r"(?:this card's )?[Ll]evel becomes (\d+)|"
        r'(?:このカードの)?レベルは(\d+)になる',
        text
    )
    level_mod = re.search(r'等级变成(?:1~\d+的任意等级|任意等级)', text)
    if level_mod:
        is_temp = bool(re.search(r'直到回合结束|直到结束阶段|这个回合内|这回合|until the end|エンドフェイズまで', text))
        base_val = 0.6 * (0.7 if is_temp else 1.0)
        atoms.append(AtomEffect(type='LEVEL_MODULATION', base_value=base_val))
    elif level_change_self:
        is_temp = bool(re.search(r'直到回合结束|直到结束阶段|这个回合内|这回合|until the end|エンドフェイズまで', text))
        base_val = 0.5 * (0.7 if is_temp else 1.0)
        atoms.append(AtomEffect(type='LEVEL_CHANGE_SELF', base_value=base_val))
    elif re.search(r'当作(\d+)星', text):
        is_temp = bool(re.search(r'直到回合结束|直到结束阶段|这个回合内|这回合|until the end|エンドフェイズまで', text))
        base_val = 0.5 * (0.7 if is_temp else 1.0)
        atoms.append(AtomEffect(type='LEVEL_CHANGE', base_value=base_val))
    elif re.search(r'(?:选择|选).{0,10}(?:等级|星级)(?:变成|变为|上升|下降)(\d+)', text):
        atoms.append(AtomEffect(type='LEVEL_CHANGE_OTHER', base_value=0.3))
    elif re.search(r'(?:等级|星级)[^。\n]{0,20}(?:变成|上升|下降|变化|变更)', text) or \
         re.search(r'(?:变成|变为)[^。\n]{0,20}(?:等级|星级)', text):
        atoms.append(AtomEffect(type='LEVEL_CHANGE', base_value=0.5))

    # ATTRIBUTE_GRANT（属性赋予/变更）
    if not any(a.type in ('ATTRIBUTE_GRANT', 'ATTRIBUTE_GRANT_ALL') for a in atoms):
        attr_self_m = re.search(
            r'(?:这张卡的)?属性(?:也?)(?:变成|变为|当作|也当作|视为)(?:「)?([光暗地水炎风神])(?:」)?(?:属性|使用)|'
            r'这张卡(?:也?)(?:有|拥有).*属性|'
            r"(?:this card's )?[Aa]ttribute (?:also )?(?:becomes|is also treated as)",
            text
        )
        if attr_self_m:
            atoms.append(AtomEffect(type='ATTRIBUTE_GRANT', base_value=0.4))
        elif re.search(r'(?:自己场上|场上)的怪兽(?:也?)当作([光暗地水炎风神])属性', text):
            atoms.append(AtomEffect(type='ATTRIBUTE_GRANT_ALL', base_value=0.6))
        elif re.search(r'(?:选择|选).{0,10}属性(?:变成|变为)([光暗地水炎风神])属性', text):
            atoms.append(AtomEffect(type='ATTRIBUTE_GRANT', base_value=0.4))
        elif re.search(r'(?:当作|变成)(?:宣言的|自己选择的)?属性', text):
            atoms.append(AtomEffect(type='ATTRIBUTE_GRANT', base_value=0.4))

    # RACE_GRANT（种族赋予/变更）
    if not any(a.type in ('RACE_GRANT', 'RACE_GRANT_ALL') for a in atoms):
        race_self_m = re.search(
            r'(?:这张卡的)?种族(?:也?)(?:变成|变为|当作|也当作|视为)([一-鿿]+)族|'
            r"(?:this card's )?[Tt]ype (?:also )?(?:becomes|is also treated as)",
            text
        )
        if race_self_m:
            atoms.append(AtomEffect(type='RACE_GRANT', base_value=0.4))
        elif re.search(r'(?:自己场上|场上)的怪兽(?:也?)当作([一-鿿]+)族', text):
            atoms.append(AtomEffect(type='RACE_GRANT_ALL', base_value=1.2))
        elif re.search(r'(?:场上|自己场上)[^，。\n]{0,30}(?:变成|变为)([一-鿿]+)族', text):
            atoms.append(AtomEffect(type='RACE_GRANT_ALL', base_value=1.2))
        elif re.search(r'(?:选择|选).{0,10}种族(?:变成|变为)([一-鿿]+)族', text):
            atoms.append(AtomEffect(type='RACE_GRANT', base_value=0.4))

    # ATTRIBUTE_CHANGE — 纯属性变更（非"当作/视为"）
    if not any(a.type in ('ATTRIBUTE_CHANGE', 'ATTRIBUTE_GRANT', 'ATTRIBUTE_GRANT_ALL') for a in atoms):
        if re.search(r'(?:变成|变为)([光暗地水炎风神])属性', text) and not re.search(r'(?:也|当作|视为)', text):
            atoms.append(AtomEffect(type='ATTRIBUTE_CHANGE', base_value=0.3))

    # RACE_CHANGE — 纯种族变更（非"当作/视为"）
    if not any(a.type in ('RACE_CHANGE', 'RACE_GRANT', 'RACE_GRANT_ALL') for a in atoms):
        if re.search(r'(?:变成|变为)([一-鿿]+)族', text) and not re.search(r'(?:也|当作|视为)', text):
            atoms.append(AtomEffect(type='RACE_CHANGE', base_value=0.3))
