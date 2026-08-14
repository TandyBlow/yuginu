"""_atoms_j — 由 _atoms_a_n.py 拆出: ATK/DEF 变化"""

import re
from model.card import AtomEffect, TargetOwner

def _extract_atoms_j(atoms, text, card, is_negate, condition_text='', _original_text='', _anaphoric_pos=-1):
    # J. ATK/DEF
    atk_become = re.search(r'(?:攻击力|ATK).{0,10}(?:变成|变为)(\d+)', text)
    atk_gain_match = re.search(r'(?:攻击力|ATK).{0,20}(?:上升|提升|增加|下降|降低|变成|变为|成为)', text) or \
                     re.search(r'(?:上升|提升|增加|下降|降低|变成|变为|成为).{0,20}(?:攻击力|ATK)', text)
    if atk_become:
        target_val = int(atk_become.group(1))
        if card.catk is None:
            base = 2500 / 500 * 0.4 if target_val == 0 else target_val / 500 * 0.4
        else:
            base = abs(target_val - card.catk) / 500 * 0.4
        qty = 3 if '全部' in text else 1
        _atk_to = TargetOwner.OPPONENT
        if re.search(r'自己场上|自己的|自己怪兽', text): _atk_to = TargetOwner.OWN
        elif re.search(r'对方场上|对手场上|对手怪兽', text): _atk_to = TargetOwner.OPPONENT
        if '双方' in text or '各自' in text: _atk_to = TargetOwner.BOTH
        atoms.append(AtomEffect(type="ATK_BECOME", base_value=base, quantity=qty, target_owner=_atk_to))
    elif atk_gain_match:
        temp_kw = (r'直到回合结束|直到结束阶段|直到这个回合的结束|这个回合内|这回合|本次战斗中|直到结束流程'
                   r'|until the end of this turn|until the End Phase'
                   r'|ターン終了時まで|エンドフェイズまで')
        is_temp = re.search(temp_kw, text)
        is_decrease = bool(re.search(r'(?:下降|降低)', text))
        _atk_self_only = (
            bool(re.search(r'自己场上', text)) or
            (bool(re.search(r'(?:这张卡|此卡)', text)) and
             not bool(re.search(r'以外的|以外|之外|其他卡|其他的', text)))
        ) and not bool(re.search(r'选择场上|对方场上', text))
        is_permanent = bool(re.search(r'只要这张卡在场上(?:表侧表示)?存在.*攻击力(?:上升|提升|增加)', text))
        _atk_to = TargetOwner.OPPONENT
        if re.search(r'对方场上|对手场上|对手怪兽', text): _atk_to = TargetOwner.OPPONENT
        elif re.search(r'自己场上|自己的|自己怪兽', text): _atk_to = TargetOwner.OWN
        if '双方' in text or '各自' in text: _atk_to = TargetOwner.BOTH
        if is_temp:
            if re.search(r'守备力数值', text): base_val = 1.5
            elif re.search(r'变[成位][^。]{0,20}倍', text): base_val = 1.5
            elif is_decrease and _atk_self_only: base_val = -0.25
            else: base_val = 0.25
            atoms.append(AtomEffect(type="ATK_GAIN_TEMPORARY", base_value=base_val, target_owner=_atk_to))
        elif is_permanent:
            base_val = -0.38 if (is_decrease and _atk_self_only) else 0.38
            atoms.append(AtomEffect(type="ATK_GAIN", base_value=base_val, target_owner=_atk_to))
        else:
            if is_decrease and _atk_self_only: base_val = -0.35
            elif re.search(r'基本分.{0,10}(?:差|不同|差異)', text): base_val = 1.5
            else: base_val = 0.35
            _atk_qty = 1
            if re.search(r'对方场上[^。，\n]*?怪兽的(?:攻击力|守备力)', text) and not re.search(r'对方场上[^。，\n]*?\d+只', text):
                _atk_qty = 3
            atoms.append(AtomEffect(type="ATK_GAIN_WHILE_ON_FIELD", base_value=base_val, quantity=_atk_qty, target_owner=_atk_to))

    def_become = re.search(r'(?:守备力|DEF).{0,10}(?:变成|变为)(\d+)', text)
    def_gain_match = re.search(r'(?:守备力|DEF).{0,20}(?:上升|提升|增加|下降|降低|变成|变为|成为)', text) or \
                     re.search(r'(?:上升|提升|增加|下降|降低|变成|变为|成为).{0,20}(?:守备力|DEF)', text)
    if def_become:
        target_val = int(def_become.group(1))
        if card.def_value is None:
            base = 2500 / 500 * 0.4 if target_val == 0 else target_val / 500 * 0.4
        else:
            base = abs(target_val - card.def_value) / 500 * 0.4
        qty = 3 if '全部' in text else 1
        _def_to = TargetOwner.OPPONENT
        if re.search(r'自己场上|自己的|自己怪兽', text): _def_to = TargetOwner.OWN
        elif re.search(r'对方场上|对手场上|对手怪兽', text): _def_to = TargetOwner.OPPONENT
        if '双方' in text or '各自' in text: _def_to = TargetOwner.BOTH
        atoms.append(AtomEffect(type="DEF_BECOME", base_value=base, quantity=qty, target_owner=_def_to))
    elif def_gain_match:
        if re.search(r'攻击力.{0,40}(?:上升|提升|增加).{0,15}守备力数值', text):
            pass
        else:
            is_decrease = bool(re.search(r'(?:下降|降低)', text))
            base = 0.20 if re.search(r'直到(?:回合|结束阶段)', text) else 0.30
            _def_self_only = (
                bool(re.search(r'自己场上', text)) or
                (bool(re.search(r'(?:这张卡|此卡)', text)) and
                 not bool(re.search(r'以外的|以外|之外|其他卡|其他的', text)))
            ) and not bool(re.search(r'选择场上|对方场上', text))
            if is_decrease and _def_self_only: base = -base
            if re.search(r'变[成位][^。]{0,20}倍', text): base = 1.0
            atoms.append(AtomEffect(type="DEF_GAIN", base_value=base))

    _atk_def_formula = re.search(r'(?:这张卡.*)?攻击力[·・].{0,3}守备力.{0,30}(?:是|为).{0,80}的数值', text)
    if _atk_def_formula and not atk_become and not atk_gain_match and not def_become and not def_gain_match:
        atoms.append(AtomEffect(type="ATK_GAIN_WHILE_ON_FIELD", base_value=0.5, target_owner=TargetOwner.OWN))
        atoms.append(AtomEffect(type="DEF_GAIN", base_value=0.5))

    atk_def_swap = bool(re.search(r'(?:攻击力|ATK).{0,20}交换', text) and re.search(r'(?:守备力|DEF)', text))
    if atk_def_swap:
        _swap_to = TargetOwner.BOTH if '场上' in text else TargetOwner.OPPONENT
        atoms.append(AtomEffect(type="ATK_DEF_SWAP", base_value=2.0, quantity=1, target_owner=_swap_to))
    if not atk_def_swap and re.search(r'(?:原本)?攻击力.{0,10}相互交换', text):
        atoms.append(AtomEffect(type="ATK_GAIN_TEMPORARY", base_value=0.5, target_owner=TargetOwner.BOTH))
