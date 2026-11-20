"""_atoms_kn — 由 _atoms_a_n.py 拆出: DESTROY_SUBSTITUTE+PROTECTION+CONTROL+NAME"""

import re
from model.card import AtomEffect

from ._protection import _extract_protection

def _extract_atoms_k(atoms, text, card, is_negate, condition_text='', _original_text='', _anaphoric_pos=-1):
    # K. 代破（DESTROY_SUBSTITUTE）
    if re.search(r'(?:可以作为代替|代替)', text) and '才能发动' not in text:
        detach_m = re.search(
            r'(?:可以|能)(?:作为代替|代替)(?:把|将)这张卡(\d+)个超量素材取除|'
            r'(?:可以|能)(?:把|将)这张卡(\d+)个超量素材取除(?:作为代替|代替)',
            text
        )
        if detach_m:
            qty = int((detach_m.group(1) or detach_m.group(2) or '1'))
            atoms.append(AtomEffect(type='DESTROY_SUBSTITUTE_DETACH', base_value=2.0 * qty, quantity=qty))
        elif re.search(r'(?:可以|能)(?:作为代替|代替)(?:把|将)这张卡送去墓地', text):
            atoms.append(AtomEffect(type='DESTROY_SUBSTITUTE_SEND_SELF', base_value=2.0))
        elif re.search(r'(?:可以|能)(?:作为代替|代替)(?:把|将).*这张卡除外', text):
            src_locs = set()
            if re.search(r'手卡·墓地', text): src_locs = {'HAND', 'GY'}
            elif re.search(r'手卡', text): src_locs = {'HAND'}
            elif re.search(r'墓地', text): src_locs = {'GY'}
            elif re.search(r'场上|自己场上', text): src_locs = {'FIELD'}
            else: src_locs = {'FIELD'}
            atoms.append(AtomEffect(type='DESTROY_SUBSTITUTE_BANISH_SELF', base_value=2.2, source_locations=src_locs))
        elif re.search(r'(?:可以作为代替|作为代替|的代替)', text):
            atoms.append(AtomEffect(type='DESTROY_SUBSTITUTE', base_value=1.8))


def _extract_atoms_l(atoms, text, card, is_negate, condition_text='', _original_text='', _anaphoric_pos=-1):
    # L. 保护
    _extract_protection(atoms, text, card)
    if (re.search(r'把那个效果的对象[转换变为]', _original_text)
        or re.search(r'那个对象转移[为]', text)):
        atoms.append(AtomEffect(type="TARGET_REDIRECT", base_value=1.5, data_source_layer='L0_TEXT_EXTRACTABLE'))
    if re.search(r'攻击对象转移[为]', text) or re.search(r'攻击对象由.{0,30}选择', text):
        atoms.append(AtomEffect(type="ATTACK_REDIRECT", base_value=1.5, data_source_layer='L0_TEXT_EXTRACTABLE'))
    if not any(a.type == 'ATTACK_REDIRECT' for a in atoms):
        if re.search(r'向[^。\n]{0,40}(?:作出|进行)攻击[^。\n]{0,40}进行伤害计算', text):
            atoms.append(AtomEffect(type="ATTACK_REDIRECT", base_value=1.5, data_source_layer='L0_TEXT_EXTRACTABLE'))
        elif re.search(r'(?:必须|只能)[^。\n]{0,40}(?:为|作为)攻击对象', text):
            atoms.append(AtomEffect(type="ATTACK_REDIRECT", base_value=1.5, data_source_layer='L0_TEXT_EXTRACTABLE'))


def _extract_atoms_m(atoms, text, card, is_negate, condition_text='', _original_text='', _anaphoric_pos=-1):
    # M. 控制权
    # 全池审计#7: 3a 去掉"对方"硬门——"得到...控制权"即从对方夺取，无"对方"词
    # （截获/来自惑星的物体A）；3b 新增无"控制权"关键词的"得到对方场上的...怪兽"句式
    if re.search(r'控制权回归', text):
        atoms.append(AtomEffect(type="TAKE_CONTROL_FROM_OPPONENT", base_value=2.5))
    elif re.search(r'(?:得到|获得).{0,30}控制权|控制权.{0,30}(?:得到|获得)', text) and not re.search(r'对方(?:得到|获得).{0,20}控制权', text):
        atoms.append(AtomEffect(type="TAKE_CONTROL_FROM_OPPONENT", base_value=2.5))
    elif re.search(r'(?:得到|获得)对方场上的[^。，\n]{0,30}?(?:怪兽|卡)(?=[。，\n]|$)', text) and '控制权' not in text:
        atoms.append(AtomEffect(type="TAKE_CONTROL_FROM_OPPONENT", base_value=2.5))
    elif re.search(r'(?:控制权|得到这张卡).{0,30}对方', text):
        if re.search(r'直到.{0,30}(?:结束阶段|回合结束|回合的|结束)', text):
            atoms.append(AtomEffect(type="GIVE_CONTROL_TO_OPPONENT", base_value=1.5))
        else:
            atoms.append(AtomEffect(type="GIVE_CONTROL_TO_OPPONENT", base_value=-0.5))
    elif re.search(r'控制权交换', text):
        atoms.append(AtomEffect(type="TAKE_CONTROL_FROM_OPPONENT", base_value=2.5))


def _extract_atoms_n(atoms, text, card, is_negate, condition_text='', _original_text='', _anaphoric_pos=-1):
    # N. 卡名变更
    if re.search(r'卡名[^。，\n]*?当作[^。，\n]*?「([^」]+)」[^。，\n]*?使用', text):
        atoms.append(AtomEffect(type="NAME_CHANGE", base_value=1.0))
    elif re.search(r'卡名变成[^。\n]*?「[^」]+」', text):
        atoms.append(AtomEffect(type="NAME_CHANGE", base_value=1.0))
    elif re.search(r'当作[^。，\n]*?同名卡使用', text):
        atoms.append(AtomEffect(type="NAME_CHANGE", base_value=1.0))
    # N2. 手卡窥视（HAND_INSPECT）
    if re.search(r'指定.{0,30}手卡.{0,30}(?:进行)?观看|确认.{0,15}手卡|窥视.{0,15}手卡|确认.{0,30}(?:对方|对手).{0,20}抽.{0,10}卡', text):
        atoms.append(AtomEffect(type="HAND_INSPECT", base_value=0.8))
    # N3. 卡组顶侦察（DECK_TOP_SCOUT）
    if not any(a.type == 'DECK_TOP_SCOUT' for a in atoms):
        if re.search(r'翻开[^。\n]{0,30}卡组最上面[^。\n]{0,10}\d+张[^。\n]{0,50}放回', text):
            atoms.append(AtomEffect(type='DECK_TOP_SCOUT', base_value=0.6, quantity=1, data_source_layer='L0_TEXT_EXTRACTABLE'))
