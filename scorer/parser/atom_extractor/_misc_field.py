"""_misc_field — 由 _misc_atoms.py 拆出: 场上操作类杂项原子"""

import re
from model.card import AtomEffect

def _extract_misc_field(atoms: list[AtomEffect], text: str, card):
    """提取盖放、返回额外、骰子/硬币、表示形式、指示物、超量素材取除"""
    # SET_FACEDOWN
    if re.search(r'变成里侧', text):
        atoms.append(AtomEffect(type='SET_FACEDOWN', base_value=1.2))
    # RETURN_TO_EXTRA_DECK
    if re.search(r'回到(?:持有者)?(?:的)?额外卡组', text):
        atoms.append(AtomEffect(type='RETURN_TO_EXTRA_DECK', base_value=1.5))
    # DICE_ROLL / COIN_TOSS
    if re.search(r'(?:掷|丢出).*?骰子', text):
        atoms.append(AtomEffect(type='DICE_ROLL', base_value=0.4))
    if re.search(r'(?:猜|投|掷|丢).*?硬币', text):
        atoms.append(AtomEffect(type='COIN_TOSS', base_value=0.4))
    # BATTLE_POSITION_CHANGE（表示形式变更）
    pos_patterns = [
        r'(?:变成|变为|变更)(?:守备表示|攻击表示|里侧守备表示|表侧攻击表示|表侧守备表示)',
        r'(?:攻击表示|守备表示)的怪兽(?:变成|变为)(?:守备表示|攻击表示)',
        r'(?:全部|所有).*变成(?:守备表示|攻击表示)',
        r'change.*to (?:Attack|Defense) Position',
        r'change.*to face-down Defense Position',
        r'(?:守備表示|攻撃表示)にする',
        r'裏側守備表示にする',
        r'表示形式(?:を)?(?:変更|变更|变)',
    ]
    if any(re.search(p, text) for p in pos_patterns):
        atoms.append(AtomEffect(type='BATTLE_POSITION_CHANGE', base_value=0.6))
    # COUNTER_PLACE
    if (re.search(r'放置.*?指示物', text) or re.search(r'指示物.*?放置', text)) and not any(a.type == 'COUNTER_PLACE' for a in atoms):
        qty = int(m.group(1)) if (m := re.search(r'(\d+)个', text)) else 1
        atoms.append(AtomEffect(type='COUNTER_PLACE', base_value=0.3 * qty, quantity=qty))
    # COUNTER_REMOVE — 上下文感知（对方/双方→正收益，仅自身→负收益）
    if re.search(r'(?:取除.*?指示物|指示物.*?取除|除去.*?指示物|指示物.*?除去)', text):
        _qty_m = re.search(r'(\d+)个', text)
        qty = int(_qty_m.group(1)) if _qty_m else (3 if '全部' in text else 1)
        _has_opponent = '对方' in text or '对手' in text or '双方' in text or '各自' in text
        _base_val = 0.5 if _has_opponent else -0.3
        atoms.append(AtomEffect(type='COUNTER_REMOVE', base_value=_base_val * qty, quantity=qty))
    # DETACH_XYZ_MATERIAL: 超量素材取除（作为效果动作，非cost）
    if re.search(r'超量素材.{0,20}取除', text) and 'DETACH_XYZ_MATERIAL' not in {a.type for a in atoms}:
        if not re.search(r'(?:代替).{0,10}取除', text):
            _m_qty = re.search(r'(?:最多)?(\d+)个(?:超量|XYZ|エクシーズ)素材|(?:超量|XYZ|エクシーズ)素材(?:最多)?(\d+)个', text)
            _qty = int(_m_qty.group(1) or _m_qty.group(2)) if _m_qty else 1
            atoms.append(AtomEffect(type='DETACH_XYZ_MATERIAL', base_value=1.2 * _qty, quantity=_qty,
                                    data_source_layer='L0_TEXT_EXTRACTABLE'))
