"""_atoms_cd — 由 _atoms_a_n.py 拆出: MILL + RECOVER"""

import re
from model.card import AtomEffect
from parser.scope_extractor import extract_scope

def _extract_atoms_c(atoms, text, card, is_negate, condition_text='', _original_text='', _anaphoric_pos=-1):
    # C. 堆墓（§3.2.1 C MILL 判定边界）
    _mill_negation = bool(re.search(r'(?:不能|无法|不可).{0,40}(?:从卡组|从自己卡组|从对手卡组|从对方卡组|从手卡).{0,40}(?:送去墓地|送入墓地|送墓)', text))
    if not _mill_negation:
        mill_scopes = extract_scope(text, card)
        if re.search(r'从(?:对方|对手)卡组.{0,50}(?:送去墓地|送入墓地|送墓)', text):
            qty_m = re.search(r'(\d+)张', text); qty = int(qty_m.group(1)) if qty_m else 1
            atoms.append(AtomEffect(type="MILL_OPPONENT_DECK", base_value=1.8, quantity=qty, source_locations={"DECK"}, scopes_groups=mill_scopes))
        elif re.search(r'(?:对方|对手)手卡.{0,50}(?:丢弃|舍弃)', text):
            qty_m = re.search(r'(\d+)张', text); qty = int(qty_m.group(1)) if qty_m else 1
            atoms.append(AtomEffect(type="MILL_HAND", base_value=0.3, quantity=qty, source_locations={"HAND"}, scopes_groups=mill_scopes))
        elif re.search(r'(?:丢弃|舍弃).{0,30}手卡', text):
            qty_m = re.search(r'(\d+)张', text); qty = int(qty_m.group(1)) if qty_m else 1
            atoms.append(AtomEffect(type="MILL_HAND", base_value=0.3, quantity=qty, source_locations={"HAND"}, scopes_groups=mill_scopes))
        elif re.search(r'(?:丢弃|舍弃).{0,10}去墓地', text):
            qty_m = re.search(r'(\d+)张', text); qty = int(qty_m.group(1)) if qty_m else 1
            if '全部' in text: qty = max(qty, 3)
            atoms.append(AtomEffect(type="MILL_HAND", base_value=0.3, quantity=qty, source_locations={"HAND"}, scopes_groups=mill_scopes))
        elif re.search(r'手卡.{0,20}(?:丢弃|舍弃)', text):
            qty_m = re.search(r'(\d+)张', text); qty = int(qty_m.group(1)) if qty_m else 1
            if '全部' in text: qty = max(qty, 3)
            atoms.append(AtomEffect(type="MILL_HAND", base_value=0.3, quantity=qty, source_locations={"HAND"}, scopes_groups=mill_scopes))
        elif re.search(r'从手卡.{0,50}(?:送去墓地|送入墓地|送墓)', text):
            qty_m = re.search(r'(\d+)张', text); qty = int(qty_m.group(1)) if qty_m else 1
            atoms.append(AtomEffect(type="MILL_HAND", base_value=0.3, quantity=qty, source_locations={"HAND"}, scopes_groups=mill_scopes))
        elif re.search(r'(?:(?:从|把)(?:自己)?的?额外卡组).{0,50}(?:送去墓地|送入墓地|送墓)', text):
            qty_m = re.search(r'(\d+)张', text); qty = int(qty_m.group(1)) if qty_m else 1
            atoms.append(AtomEffect(type="SEND_TO_GY", base_value=2.0, quantity=qty, source_locations={"EXTRA_DECK"}, scopes_groups=mill_scopes))
        elif re.search(r'(?:自己)?卡组.{0,10}从上面.{0,30}(?:丢弃|舍弃).{0,50}去墓地', text):
            qty_m = re.search(r'(\d+)张', text); qty = int(qty_m.group(1)) if qty_m else 1
            atoms.append(AtomEffect(type='MILL_DECK_TOP', base_value=0.6, quantity=qty, source_locations={'DECK'}, scopes_groups=mill_scopes))
        elif re.search(r'(?:自己)?卡组.{0,10}(?:最上[方边]|上面).{0,40}(?:送去墓地|送入墓地|送墓)', text):
            qty_m = re.search(r'(\d+)张', text); qty = int(qty_m.group(1)) if qty_m else 1
            atoms.append(AtomEffect(type="MILL_DECK_TOP", base_value=0.6, quantity=qty, source_locations={"DECK"}, scopes_groups=mill_scopes))
        elif re.search(r'(?:从(?:自己)?卡组).{0,50}(?:送去墓地|送入墓地|送墓)', text):
            qty_m = re.search(r'(\d+)张', text); qty = int(qty_m.group(1)) if qty_m else 1
            if re.search(r'卡组.{0,4}(?:最上[方边]|上面)', text):
                atoms.append(AtomEffect(type="MILL_DECK_TOP", base_value=0.6, quantity=qty, source_locations={"DECK"}, scopes_groups=mill_scopes))
            elif re.search(r'「[^」]+」.{0,10}(?:送去墓地|送入墓地|送墓)', text):
                atoms.append(AtomEffect(type="MILL_DECK_EXACT", base_value=1.5, quantity=qty, source_locations={"DECK"}, scopes_groups=mill_scopes))
            elif re.search(r'(?:种族|属性|等级|阶级|攻[击]?[力]?|守[备]?[力]?|怪兽|魔法|陷阱|灵摆|融合|同调|超量|链接|仪式).{0,10}(?:送去墓地|送入墓地|送墓)', text):
                atoms.append(AtomEffect(type="MILL_DECK_RANGE", base_value=1.2, quantity=qty, source_locations={"DECK"}, scopes_groups=mill_scopes))
            else:
                atoms.append(AtomEffect(type="MILL_DECK_TOP", base_value=0.6, quantity=qty, source_locations={"DECK"}, scopes_groups=mill_scopes))


def _extract_atoms_d(atoms, text, card, is_negate, condition_text='', _original_text='', _anaphoric_pos=-1):
    # D. 回收（§3.2.1 D RECOVER 判定边界）
    _recover_matches = [
        (r'从(?:自己)?墓地.{0,40}(?:加入手卡|回到(?:自己|对方|持有者)?(?:的)?手卡)', 'RECOVER_TO_HAND', 1.5, {'GY'}),
        (r'从除外(?:状态)?.{0,40}(?:加入手卡|回到(?:自己|对方|持有者)?(?:的)?手卡)', 'RECOVER_TO_HAND', 1.5, {'BANISH'}),
        (r'从(?:.{0,20})?(?:自己)?墓地.{0,40}(?:回到(?:自己|对方|持有者)?(?:的)?卡组|返回(?:自己|对方|持有者)?(?:的)?卡组|放回(?:自己|对方|持有者)?(?:的)?卡组|弹回(?:自己|对方|持有者)?(?:的)?卡组最?(?:上面|上方)?|加入(?:到)?(?:自己|对方|持有者)?(?:的)?卡组)', 'RECOVER_TO_DECK', 0.8, {'GY'}),
        (r'从除外(?:状态)?.{0,40}(?:回到(?:自己|对方|持有者)?(?:的)?卡组|返回(?:自己|对方|持有者)?(?:的)?卡组|放回(?:自己|对方|持有者)?(?:的)?卡组|弹回(?:自己|对方|持有者)?(?:的)?卡组最?(?:上面|上方)?)', 'RECOVER_TO_DECK', 0.8, {'BANISH'}),
        (r'从(?:自己)?墓地.{0,40}(?:回到(?:自己|对方|持有者)?(?:的)?额外卡组|返回(?:自己|对方|持有者)?(?:的)?额外卡组)', 'RECOVER_TO_EXTRA', 1.0, {'GY'}),
        (r'从除外(?:状态)?.{0,40}(?:回到(?:自己|对方|持有者)?(?:的)?额外卡组|返回(?:自己|对方|持有者)?(?:的)?额外卡组)', 'RECOVER_TO_EXTRA', 1.0, {'BANISH'}),
        (r'从(?:自己)?墓地.{0,40}(?:特殊召唤)', 'RECOVER_TO_FIELD', 2.0, {'GY'}),
        (r'从除外(?:状态)?.{0,40}(?:特殊召唤)', 'RECOVER_TO_FIELD', 2.0, {'BANISH'}),
        (r'从除外(?:状态)?.{0,40}(?:回到(?:自己|对方|持有者)?(?:的)?墓地|返回(?:自己|对方|持有者)?(?:的)?墓地|送去墓地|送入墓地)', 'RECOVER_BANISH_TO_GY', 1.2, {'BANISH'}),
        (r'(?:送去墓地|送入墓地).{0,60}(?:加入手卡|回到(?:自己|对方|持有者)?(?:的)?手卡)', 'RECOVER_TO_HAND', 1.5, {'GY'}),
        (r'以.{0,40}墓地.{0,50}为对象.{0,70}(?:加入手卡|回到(?:自己|对方|持有者)?(?:的)?手卡)', 'RECOVER_TO_HAND', 1.5, {'GY'}),
        (r'(?:自己)?墓地存在的[^。，\n]{0,30}(?:特殊召唤)', 'RECOVER_TO_FIELD', 2.0, {'GY'}),
        (r'(?:自己)?墓地存在的[^。，\n]{0,40}(?:加入手卡|回到(?:自己|对方|持有者)?(?:的)?手卡)', 'RECOVER_TO_HAND', 1.5, {'GY'}),
        (r'(?:自己)?(?:墓地里的|墓地存在的)[^。\n]{0,50}(?:加入(?:到)?(?:自己|对方|持有者)?(?:的)?卡组|回到(?:自己|对方|持有者)?(?:的)?卡组|返回(?:自己|对方|持有者)?(?:的)?卡组|放回(?:自己|对方|持有者)?(?:的)?卡组|弹回(?:自己)?(?:的)?卡组最?(?:上面|上方)?)', 'RECOVER_TO_DECK', 0.8, {'GY'}),
        (r'除外[^。，\n]{0,60}(?:回到场上)', 'RECOVER_TO_FIELD', 2.0, {'BANISH'}),
    ]
    for pattern, rtype, rvalue, rsrc in _recover_matches:
        if re.search(pattern, text):
            qty_m = re.search(r'(\d+)[张只]', text); qty = int(qty_m.group(1)) if qty_m else 1
            atoms.append(AtomEffect(type=rtype, base_value=rvalue, quantity=qty, source_locations=rsrc))
    if condition_text and re.search(r'(?:回到墓地|返回墓地|弹回墓地)', text) and not any(a.type == 'RECOVER_BANISH_TO_GY' for a in atoms):
        if re.search(r'除外.{0,30}为对象', condition_text):
            qty_m = re.search(r'(\d+)张', text); qty = int(qty_m.group(1)) if qty_m else 1
            atoms.append(AtomEffect(type='RECOVER_BANISH_TO_GY', base_value=1.2, quantity=qty, source_locations={'BANISH'}))
