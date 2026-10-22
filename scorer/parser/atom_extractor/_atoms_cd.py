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
            # 2026-10-02 quantity 折叠恢复（P52-FIX-2 同批裁决）：解析出的具体数量折进 base——
            # 链模型主动作路径不乘 atom.quantity，折叠前"滤N张"与"滤1张"同分。
            # 占位估计型（如"全部"→3）不折，沿用 P48 扁平口径。
            atoms.append(AtomEffect(type="MILL_OPPONENT_DECK", base_value=1.8 * qty, quantity=qty, source_locations={"DECK"}, scopes_groups=mill_scopes))
        elif re.search(r'(?:对方|对手)手卡.{0,50}(?:丢弃|舍弃)', text):
            qty_m = re.search(r'(\d+)张', text); qty = int(qty_m.group(1)) if qty_m else 1
            atoms.append(AtomEffect(type="MILL_HAND", base_value=0.3 * qty, quantity=qty, source_locations={"HAND"}, scopes_groups=mill_scopes))
        elif re.search(r'(?:丢弃|舍弃).{0,30}手卡', text):
            qty_m = re.search(r'(\d+)张', text); qty = int(qty_m.group(1)) if qty_m else 1
            atoms.append(AtomEffect(type="MILL_HAND", base_value=0.3 * qty, quantity=qty, source_locations={"HAND"}, scopes_groups=mill_scopes))
        elif re.search(r'(?:丢弃|舍弃).{0,10}去墓地', text):
            qty_m = re.search(r'(\d+)张', text); qty = int(qty_m.group(1)) if qty_m else 1
            if '全部' in text: qty = max(qty, 3)
            atoms.append(AtomEffect(type="MILL_HAND", base_value=0.3 * qty, quantity=qty, source_locations={"HAND"}, scopes_groups=mill_scopes))
        elif re.search(r'手卡.{0,20}(?:丢弃|舍弃)', text):
            qty_m = re.search(r'(\d+)张', text); qty = int(qty_m.group(1)) if qty_m else 1
            if '全部' in text: qty = max(qty, 3)
            atoms.append(AtomEffect(type="MILL_HAND", base_value=0.3 * qty, quantity=qty, source_locations={"HAND"}, scopes_groups=mill_scopes))
        elif re.search(r'从手卡.{0,50}(?:送去墓地|送入墓地|送墓)', text):
            qty_m = re.search(r'(\d+)张', text); qty = int(qty_m.group(1)) if qty_m else 1
            atoms.append(AtomEffect(type="MILL_HAND", base_value=0.3 * qty, quantity=qty, source_locations={"HAND"}, scopes_groups=mill_scopes))
        elif re.search(r'(?:(?:从|把)(?:自己)?的?额外卡组).{0,50}(?:送去墓地|送入墓地|送墓)', text):
            qty_m = re.search(r'(\d+)张', text); qty = int(qty_m.group(1)) if qty_m else 1
            atoms.append(AtomEffect(type="SEND_TO_GY", base_value=2.0 * qty, quantity=qty, source_locations={"EXTRA_DECK"}, scopes_groups=mill_scopes))
        elif re.search(r'(?:自己)?卡组.{0,10}从上面.{0,30}(?:丢弃|舍弃).{0,50}去墓地', text):
            qty_m = re.search(r'(\d+)张', text); qty = int(qty_m.group(1)) if qty_m else 1
            atoms.append(AtomEffect(type='MILL_DECK_TOP', base_value=0.6 * qty, quantity=qty, source_locations={'DECK'}, scopes_groups=mill_scopes))
        elif re.search(r'(?:自己)?卡组.{0,10}(?:最上[方边]|上面).{0,40}(?:送去墓地|送入墓地|送墓)', text):
            qty_m = re.search(r'(\d+)张', text); qty = int(qty_m.group(1)) if qty_m else 1
            atoms.append(AtomEffect(type="MILL_DECK_TOP", base_value=0.6 * qty, quantity=qty, source_locations={"DECK"}, scopes_groups=mill_scopes))
        elif re.search(r'(?:从(?:自己)?卡组).{0,50}(?:送去墓地|送入墓地|送墓)', text):
            qty_m = re.search(r'(\d+)张', text); qty = int(qty_m.group(1)) if qty_m else 1
            if re.search(r'卡组.{0,4}(?:最上[方边]|上面)', text):
                atoms.append(AtomEffect(type="MILL_DECK_TOP", base_value=0.6 * qty, quantity=qty, source_locations={"DECK"}, scopes_groups=mill_scopes))
            elif re.search(r'「[^」]+」.{0,10}(?:送去墓地|送入墓地|送墓)', text):
                atoms.append(AtomEffect(type="MILL_DECK_EXACT", base_value=1.5 * qty, quantity=qty, source_locations={"DECK"}, scopes_groups=mill_scopes))
            elif re.search(r'(?:种族|属性|等级|阶级|攻[击]?[力]?|守[备]?[力]?|怪兽|魔法|陷阱|灵摆|融合|同调|超量|链接|仪式).{0,10}(?:送去墓地|送入墓地|送墓)', text):
                atoms.append(AtomEffect(type="MILL_DECK_RANGE", base_value=1.2 * qty, quantity=qty, source_locations={"DECK"}, scopes_groups=mill_scopes))
            else:
                atoms.append(AtomEffect(type="MILL_DECK_TOP", base_value=0.6 * qty, quantity=qty, source_locations={"DECK"}, scopes_groups=mill_scopes))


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
        m = re.search(pattern, text)
        if m:
            # 数量在回收子句局部提取，两档优先级：
            # ① 动词后置（"特殊召唤2只"式，span+6字窗）；
            # ② 动词前最近数量，句界回看（到最近句号，最多20字）——隔离代价子句
            #    （极炎舞"7张除外"）但保留同句前置（海皇"选择的3只怪兽从墓地特殊召唤"）、
            #    且取最近以免吃到同句其他动作的数量（超胜负"选1只…回到额外卡组，从墓地选4只特殊召唤"）。
            _head = text.rfind('。', 0, m.start())
            _lb = max(m.start() - 20, _head + 1)
            _after = re.search(r'(\d+)[张只]', text[m.start():m.end() + 6])
            _before = re.findall(r'(\d+)[张只]', text[_lb:m.start()])
            if _after:
                qty = int(_after.group(1))
            elif _before:
                qty = int(_before[-1])
            else:
                qty = 1
            atoms.append(AtomEffect(type=rtype, base_value=rvalue, quantity=qty, source_locations=rsrc))
    if condition_text and re.search(r'(?:回到墓地|返回墓地|弹回墓地)', text) and not any(a.type == 'RECOVER_BANISH_TO_GY' for a in atoms):
        if re.search(r'除外.{0,30}为对象', condition_text):
            # 同上：数量局部提取（回墓动词前20字/后6字窗），不吃全局首捕
            _m_ret = re.search(r'(?:回到墓地|返回墓地|弹回墓地)', text)
            _local = text[max(0, _m_ret.start() - 20):_m_ret.end() + 6] if _m_ret else text
            qty_m = re.search(r'(\d+)张', _local); qty = int(qty_m.group(1)) if qty_m else 1
            atoms.append(AtomEffect(type='RECOVER_BANISH_TO_GY', base_value=1.2, quantity=qty, source_locations={'BANISH'}))
