"""_atoms_ab — 由 _atoms_a_n.py 拆出: DRAW + SEARCH"""

import re
from model.card import AtomEffect
from parser.scope_extractor import extract_scope

def _extract_atoms_a(atoms, text, card, is_negate, condition_text='', _original_text='', _anaphoric_pos=-1):
    # A. 抽卡（§3.2.1 DRAW 判定边界 + 子类型提取）
    m = re.search(r'(?:从(?:自己)?卡组)?(?:抽|抽出|抽取)(\d+)张', text)
    if m and not is_negate:
        qty = int(m.group(1))
        scopes = extract_scope(text, card)
        is_search_not_draw = bool(re.search(r'翻看.*从中选.*加入手卡', text))
        if is_search_not_draw:
            pass
        else:
            draw_type = "DRAW_PURE"
            base_val = 2.5  # 2026-08-16 用户：抽卡动作价值 2.5
            if re.search(r'抽.*后.*(?:丢弃|舍弃)', text):
                draw_type = "DRAW_THEN_DISCARD"; base_val = 1.2
            elif re.search(r'抽.*后.*(?:回到|返回)卡组', text):
                draw_type = "DRAW_THEN_RETURN"; base_val = 0.8
            elif re.search(r'抽.*后.*除外', text):
                draw_type = "DRAW_THEN_BANISH"; base_val = 0.9
            elif re.search(r'抽.*(?:展示|给双方确认)', text):
                draw_type = "DRAW_THEN_REVEAL"; base_val = 1.5
            elif re.search(r'(?:每次|每回合|准备阶段).*抽', text):
                draw_type = "DRAW_PER_TURN"; base_val = 2.5  # 2026-08-16 用户：抽卡动作价值 2.5
            max_m = re.search(r'最多(\d+)张', text)
            if max_m:
                max_q = int(max_m.group(1)); qty = max(max_q // 2, 1)
            until_m = re.search(r'直到手卡变成(\d+)张', text)
            if until_m:
                target = int(until_m.group(1)); assume_hand_size = 4; qty = max(target - assume_hand_size, 1)
            atoms.append(AtomEffect(type=draw_type, base_value=base_val * qty, quantity=qty, scopes_groups=scopes))
    # A2. 非数字抽卡
    if not m and not is_negate:
        if re.search(r'抽.{0,15}数目.{0,5}卡', text):
            scopes = extract_scope(text, card)
            atoms.append(AtomEffect(type='DRAW_PURE', base_value=2.5 * 3, quantity=3, scopes_groups=scopes))
    # A2b. 抽卡数量参照型（A2 已发 DRAW_PURE 则跳过——两兜底对同一文本双发会重复计分，搅乱作战）
    if not m and not is_negate and not any(a.type == 'DRAW_PURE' for a in atoms):
        if re.search(r'抽出[^。]{0,60}(?:数量|数目)', text):
            scopes = extract_scope(text, card)
            atoms.append(AtomEffect(type='DRAW_PURE', base_value=2.5 * 2, quantity=2, scopes_groups=scopes))
    # A3. 抽卡阶段通常抽卡修改
    if not m and not is_negate:
        m2 = re.search(r'抽卡阶段的?通常抽卡变[成]?(\d+)张', text)
        if m2 and not is_negate:
            extra_qty = int(m2.group(1)) - 1
            if extra_qty > 0:
                scopes = extract_scope(text, card)
                atoms.append(AtomEffect(type='DRAW_PER_TURN', base_value=2.5 * extra_qty, quantity=extra_qty, scopes_groups=scopes))


def _extract_atoms_b(atoms, text, card, is_negate, condition_text='', _original_text='', _anaphoric_pos=-1):
    # B. 检索（§3.2.1 B SEARCH 判定边界）
    _search_re = re.search(r'(?:从(?:自己)?卡组).{0,50}(?:加入手卡|加手|加入手牌|加入手中)', text)
    if _search_re and not is_negate:
        # 2026-08-16 阶段C: "不能从卡组把卡加入手卡" 是锁定行为（LOCK_SEARCH_DECK），
        # 非自身检索（小丑与锁鸟"双方不能从卡组把卡加入手卡"被误提取 SEARCH_ANY_CARD）。
        _before = text[max(0, _search_re.start() - 15):_search_re.start()]
        if re.search(r'不能[^。，；\n]{0,8}$', _before):
            _search_re = None
    if _search_re and not is_negate:
        st = "SEARCH_ANY_CARD"; base = 1.6
        if re.search(r'「[^」]+」.{0,10}(?:字段|卡[^名]|怪兽|魔法|陷阱)', text):
            st = "SEARCH_ARCHETYPE"; base = 1.8
        elif re.search(r'「[^」]+」', text):
            st = "SEARCH_EXACT_NAME"; base = 1.5
        elif re.search(r'(?:灵摆|融合|同调|超量|链接|仪式).{0,4}怪兽.{0,10}(?:加入手卡|加手)', text):
            st = "SEARCH_BY_MONSTER_CARD_TYPE"; base = 1.55
        elif re.search(r'(?:种族|族).{0,4}[^将].{0,10}(?:加入手卡|加手)', text):
            st = "SEARCH_RACE"; base = 1.3
        elif re.search(r'(?:属性).{0,4}[^将].{0,10}(?:加入手卡|加手)', text):
            st = "SEARCH_ATTRIBUTE"; base = 1.3
        elif re.search(r'(?:等级|阶级).{0,4}[^将].{0,10}(?:加入手卡|加手)', text):
            st = "SEARCH_LEVEL"; base = 1.2
        elif re.search(r'(?:攻击力|守备力|ATK|DEF).{0,4}[^将].{0,10}(?:加入手卡|加手)', text):
            st = "SEARCH_ATK_DEF"; base = 1.0
        elif re.search(r'把1[张只]怪兽.{0,10}(?:加入手卡|加手)', text):
            st = "SEARCH_ANY_MONSTER"; base = 1.5
        qty_m = re.search(r'(\d+)张', text)
        qty = int(qty_m.group(1)) if qty_m else 1
        _orig_st = st
        max_m = re.search(r'最多(\d+)张', text)
        if max_m:
            max_q = int(max_m.group(1))
            cautious_estimate = max(1, max_q // 2); ceil_estimate = max_q
            qty = min(max_q, 2); st = "SEARCH_MULTI"
        scopes = extract_scope(text, card)
        atom = AtomEffect(type=st, base_value=base, quantity=qty, source_locations={"DECK"}, scopes_groups=scopes)
        if max_m:
            atom.quantity_lower_bound = cautious_estimate; atom.quantity_upper_bound = ceil_estimate
            if max_q >= 6: _ceil_weight = 0.15
            elif max_q >= 5: _ceil_weight = 0.20
            elif max_q >= 4: _ceil_weight = 0.25
            else: _ceil_weight = 0.30
            atom.quantity_estimate = (1 - _ceil_weight) * cautious_estimate + _ceil_weight * ceil_estimate
        if _orig_st == "SEARCH_EXACT_NAME":
            name_m = re.search(r'「([^」]+)」', text)
            if name_m and name_m.group(1) == card.cname:
                atom.is_self_search = True
        atom.search_precision_multiplier = base / 1.5
        atoms.append(atom)
    # B1b. 检索到额外卡组
    _search_ed_re = re.search(r'(?:从(?:自己)?卡组).{0,50}表侧加入额外卡组', text)
    if _search_ed_re and not is_negate:
        search_ed_scopes = extract_scope(text, card)
        atoms.append(AtomEffect(type='SEARCH_TO_EXTRA_DECK', base_value=1.2, source_locations={'DECK'}, scopes_groups=search_ed_scopes))
    # B2. 卡组最上面放置
    _place_top_re = re.search(r'选.{0,60}(?:在(?:自己)?卡组最上面放置|放在(?:自己)?卡组最上面)', text)
    if _place_top_re and not is_negate:
        place_deck_scopes = extract_scope(text, card)
        place_source_locs = set()
        if '从手卡' in text: place_source_locs.add('HAND')
        if '从手卡·卡组' in text or '·卡组' in text or '从卡组' in text: place_source_locs.add('DECK')
        if not place_source_locs: place_source_locs = {'DECK'}
        atoms.append(AtomEffect(type='PLACE_ON_DECK_TOP', base_value=1.2, quantity=1,
                                 source_locations=place_source_locs, scopes_groups=place_deck_scopes))
