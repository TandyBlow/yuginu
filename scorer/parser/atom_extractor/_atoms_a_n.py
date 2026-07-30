"""_atoms_a_n — 由 atom_extractor.py 拆出"""

import re
from model.card import (
    Card, CardType, AtomEffect, ScopeCondition, Rider, BattlePosition, TargetOwner,
)
from parser.scope_extractor import extract_scope
from parser.anaphoric_resolver import resolve_anaphoric_references, extract_antecedent_scope

from ._ss import _extract_ss
from ._place import _extract_place
from ._removal import _extract_removal
from ._negate import _extract_negate
from ._lock import _extract_lock
from ._protection import _extract_protection
from ._bare_atoms import _extract_bare_atoms

def _extract_atoms_a(atoms, text, card, is_negate, condition_text='', _original_text='', _anaphoric_pos=-1):
    # A. 抽卡（§3.2.1 DRAW 判定边界 + 子类型提取）
    m = re.search(r'(?:从(?:自己)?卡组)?(?:抽|抽出|抽取)(\d+)张', text)
    if m and not is_negate:
        qty = int(m.group(1))
        scopes = extract_scope(text, card)
        # 区分 DRAW 与"翻看后加入"（SEARCH）
        is_search_not_draw = bool(re.search(r'翻看.*从中选.*加入手卡', text))
        if is_search_not_draw:
            # 归入 SEARCH，不由 DRAW 处理
            pass
        else:
            # 抽卡子类型判定
            draw_type = "DRAW_PURE"
            base_val = 2.0  # DRAW_PURE 每张
            # 抽卡后丢弃（如暗之诱惑）
            if re.search(r'抽.*后.*(?:丢弃|舍弃)', text):
                draw_type = "DRAW_THEN_DISCARD"
                base_val = 1.2
            # 抽卡后回卡组（如强欲而谦虚之壶）
            elif re.search(r'抽.*后.*(?:回到|返回)卡组', text):
                draw_type = "DRAW_THEN_RETURN"
                base_val = 0.8
            # 抽卡后除外（如金满之壶）
            elif re.search(r'抽.*后.*除外', text):
                draw_type = "DRAW_THEN_BANISH"
                base_val = 0.9
            # 抽卡后展示并决定
            elif re.search(r'抽.*(?:展示|给双方确认)', text):
                draw_type = "DRAW_THEN_REVEAL"
                base_val = 1.5
            # 每回合持续抽卡（如每次准备阶段抽1张）
            elif re.search(r'(?:每次|每回合|准备阶段).*抽', text):
                draw_type = "DRAW_PER_TURN"
                base_val = 1.8
            # -- 数量提取增强 --
            # 最多N张
            max_m = re.search(r'最多(\d+)张', text)
            if max_m:
                max_q = int(max_m.group(1))
                qty = max(max_q // 2, 1)  # floor(第1捕获组/2)
            # 直到手卡变成N张
            until_m = re.search(r'直到手卡变成(\d+)张', text)
            if until_m:
                target = int(until_m.group(1))
                assume_hand_size = 4
                qty = max(target - assume_hand_size, 1)
            atoms.append(AtomEffect(type=draw_type, base_value=base_val * qty,
                                    quantity=qty, scopes_groups=scopes))

    # A2. 非数字抽卡（如"抽相等数目"——骰子相关变量数量）
    if not m and not is_negate:
        if re.search(r'抽.{0,15}数目.{0,5}卡', text):
            scopes = extract_scope(text, card)
            atoms.append(AtomEffect(type='DRAW_PURE', base_value=2.0, quantity=3, scopes_groups=scopes))

    # A2b. 抽卡数量参照型（"抽出XX的数量/数目"——无显式数字，以"数量"/"数目"结尾的变数抽卡）
    if not m and not is_negate:
        if re.search(r'抽出[^。]{0,60}(?:数量|数目)', text):
            scopes = extract_scope(text, card)
            # Variable-count draw (e.g., draw = number of copies in GY)
            # Estimate quantity=2 as average for GY-count-based draws
            atoms.append(AtomEffect(type='DRAW_PURE', base_value=2.0, quantity=2, scopes_groups=scopes))

    # A3. 抽卡阶段通常抽卡修改（如「通常抽卡变成2张」——每回合持续抽卡）
    if not m and not is_negate:
        m2 = re.search(r'抽卡阶段的?通常抽卡变[成]?(\d+)张', text)
        if m2 and not is_negate:
            extra_qty = int(m2.group(1)) - 1  # 额外卡数(超出通常1张的部分)
            if extra_qty > 0:
                scopes = extract_scope(text, card)
                atoms.append(AtomEffect(type='DRAW_PER_TURN', base_value=1.8, quantity=extra_qty, scopes_groups=scopes))


def _extract_atoms_b(atoms, text, card, is_negate, condition_text='', _original_text='', _anaphoric_pos=-1):
    # B. 检索（§3.2.1 B SEARCH 判定边界）
    # 提取模式：(从卡组|从自己卡组).{0,40}(加入手卡|加手|加入手牌|加入手中)
    # 若无 "抽" 字出现，或出现 "把.*加入"（非"抽"动作）→ SEARCH
    # 注：.{0,40} 支持复合检索如"从卡组把1张「风灵术」卡或「凭依」魔法·陷阱卡加入手卡"（gap=20）
    #     扩展至40因「维萨斯-阿密哩多罗」：从卡组把有「维萨斯-斯塔弗罗斯特」的卡名记述的1张魔法·陷阱卡加入手卡（gap=28）
    #     P??-FIX: 扩展至50因「道化一座『排练』」：从卡组把1张「道化一座『排练』」以外的「道化一座」魔法·陷阱卡和1只「道化一座 白脸小丑」加入手卡（gap=42）
    _search_re = re.search(r'(?:从(?:自己)?卡组).{0,50}(?:加入手卡|加手|加入手牌|加入手中)', text)
    if _search_re and not is_negate:
        # 子类型判定：先检测窄范围（ARCHETYPE/EXACT_NAME等），最后fallback到ANY_CARD
        st = "SEARCH_ANY_CARD"; base = 1.6
        # 按确定性从高到低检测：
        # 1) ARCHETYPE：带「字段」关键词或「XXX」后跟"卡"/"怪兽"（非精确卡名）
        if re.search(r'\u300c[^\u300d]+\u300d.{0,10}(?:字段|卡[^名]|怪兽|魔法|陷阱)', text):
            st = "SEARCH_ARCHETYPE"; base = 1.8
        # 2) EXACT_NAME：精确指定卡名的「XXX」，且未被ARCHETYPE匹配
        elif re.search(r'\u300c[^\u300d]+\u300d', text):
            st = "SEARCH_EXACT_NAME"; base = 1.5
        # 3) BY_MONSTER_CARD_TYPE
        elif re.search(r'(?:灵摆|融合|同调|超量|链接|仪式).{0,4}怪兽.{0,10}(?:加入手卡|加手)', text):
            st = "SEARCH_BY_MONSTER_CARD_TYPE"; base = 1.55
        # 4) RACE
        elif re.search(r'(?:种族|族).{0,4}[^将].{0,10}(?:加入手卡|加手)', text):
            st = "SEARCH_RACE"; base = 1.3
        # 5) ATTRIBUTE
        elif re.search(r'(?:属性).{0,4}[^将].{0,10}(?:加入手卡|加手)', text):
            st = "SEARCH_ATTRIBUTE"; base = 1.3
        # 6) LEVEL/RANK
        elif re.search(r'(?:等级|阶级).{0,4}[^将].{0,10}(?:加入手卡|加手)', text):
            st = "SEARCH_LEVEL"; base = 1.2
        # 7) ATK/DEF
        elif re.search(r'(?:攻击力|守备力|ATK|DEF).{0,4}[^将].{0,10}(?:加入手卡|加手)', text):
            st = "SEARCH_ATK_DEF"; base = 1.0
        # 8) ANY_MONSTER
        elif re.search(r'把1[张只]怪兽.{0,10}(?:加入手卡|加手)', text):
            st = "SEARCH_ANY_MONSTER"; base = 1.5
        qty_m = re.search(r'(\d+)张', text)
        qty = int(qty_m.group(1)) if qty_m else 1
        # 最多N张处理（P41-7上下界评分 + SEARCH_MULTI min(N,2) 上限）
        _orig_st = st  # 保存原始子类型（SEARCH_MULTI覆写前）
        max_m = re.search(r'最多(\d+)张', text)
        if max_m:
            max_q = int(max_m.group(1))
            # P41-7: 记录上下界
            cautious_estimate = max(1, max_q // 2)
            ceil_estimate = max_q
            qty = min(max_q, 2)  # SEARCH_MULTI: 乘数 × min(N, 2)
            st = "SEARCH_MULTI"
        scopes = extract_scope(text, card)
        atom = AtomEffect(type=st, base_value=base, quantity=qty, source_locations={"DECK"}, scopes_groups=scopes)
        # P41-7新增·上下界评分字段（供ICP聚合使用）
        if max_m:
            atom.quantity_lower_bound = cautious_estimate
            atom.quantity_upper_bound = ceil_estimate
            # P41-7: 天花板评分的边际递减（N越大同时弹回全部的概率越低）
            if max_q >= 6:
                _ceil_weight = 0.15
            elif max_q >= 5:
                _ceil_weight = 0.20
            elif max_q >= 4:
                _ceil_weight = 0.25
            else:
                _ceil_weight = 0.30
            atom.quantity_estimate = (1 - _ceil_weight) * cautious_estimate + _ceil_weight * ceil_estimate
        # P20修复·自我检索/自指循环检测
        if _orig_st == "SEARCH_EXACT_NAME":
            name_m = re.search(r'\u300c([^\u300d]+)\u300d', text)
            if name_m and name_m.group(1) == card.name:
                atom.is_self_search = True
        # P20修复·SEARCH precision multiplier替代quality_multiplier
        # 使用实际的subtype base计算precision（而非SEARCH_MULTI的固定值1.6）
        atom.search_precision_multiplier = base / 1.5
        atoms.append(atom)

    # B1b. 检索到额外卡组（从卡组搜索並表侧加入额外卡组）
    # 模式: 从(自己)?卡组[条件]表侧加入额外卡组
    # 典型: 「从卡组把1只「恶魔」灵摆怪兽表侧加入额外卡组」（卡90764871）
    _search_ed_re = re.search(r'(?:从(?:自己)?卡组).{0,50}表侧加入额外卡组', text)
    if _search_ed_re and not is_negate:
        search_ed_scopes = extract_scope(text, card)
        atoms.append(AtomEffect(type='SEARCH_TO_EXTRA_DECK', base_value=1.2,
                                 source_locations={'DECK'}, scopes_groups=search_ed_scopes))

    # B2. 卡组最上面放置（从手卡·卡组搜索→放置到卡组顶）
    # 模式: 选[条件]在卡组最上面放置 / 选[条件]放在卡组最上面
    _place_top_re = re.search(r'选.{0,60}(?:在(?:自己)?卡组最上面放置|放在(?:自己)?卡组最上面)', text)
    if _place_top_re and not is_negate:
        place_deck_scopes = extract_scope(text, card)
        place_source_locs = set()
        if '从手卡' in text:
            place_source_locs.add('HAND')
        if '从手卡·卡组' in text or '·卡组' in text or '从卡组' in text:
            place_source_locs.add('DECK')
        if not place_source_locs:
            place_source_locs = {'DECK'}
        atoms.append(AtomEffect(type='PLACE_ON_DECK_TOP', base_value=1.2, quantity=1,
                                 source_locations=place_source_locs,
                                 scopes_groups=place_deck_scopes))


def _extract_atoms_c(atoms, text, card, is_negate, condition_text='', _original_text='', _anaphoric_pos=-1):
    # C. 堆墓（§3.2.1 C MILL 判定边界）
    # ⚠️ 否定词前置检测（P31新增·RISK-1）：在MILL正则匹配前先检查否定词
    _mill_negation = bool(re.search(r'(?:不能|无法|不可).{0,40}(?:从卡组|从自己卡组|从对手卡组|从对方卡组|从手卡).{0,40}(?:送去墓地|送入墓地|送墓)', text))
    if not _mill_negation:
        # 提取scope（供scopes_groups使用，区分ARCHETYPE_CARD/ARCHETYPE_MONSTER及源位置）
        mill_scopes = extract_scope(text, card)
        # 对手卡组堆墓（削卡）
        if re.search(r'从(?:对方|对手)卡组.{0,50}(?:送去墓地|送入墓地|送墓)', text):
            qty_m = re.search(r'(\d+)张', text)
            qty = int(qty_m.group(1)) if qty_m else 1
            atoms.append(AtomEffect(type="MILL_OPPONENT_DECK", base_value=1.8, quantity=qty,
                                    source_locations={"DECK"}, scopes_groups=mill_scopes))
        # 手札破坏（对手手卡丢弃）
        elif re.search(r'(?:对方|对手)手卡.{0,50}(?:丢弃|舍弃)', text):
            qty_m = re.search(r'(\d+)张', text)
            qty = int(qty_m.group(1)) if qty_m else 1
            atoms.append(AtomEffect(type="MILL_HAND", base_value=0.3, quantity=qty,
                                    source_locations={"HAND"}, scopes_groups=mill_scopes))
        # 通用手卡丢弃（如"随机丢弃自己的1张手卡"）
        elif re.search(r'(?:丢弃|舍弃).{0,30}手卡', text):
            qty_m = re.search(r'(\d+)张', text)
            qty = int(qty_m.group(1)) if qty_m else 1
            atoms.append(AtomEffect(type="MILL_HAND", base_value=0.3, quantity=qty,
                                    source_locations={"HAND"}, scopes_groups=mill_scopes))
        # 丢弃去墓地（无显式"手卡"关键词，但"丢弃"暗示来源为手卡）
        # 如「无效」(80863132): "全部丢弃去墓地"
        elif re.search(r'(?:丢弃|舍弃).{0,10}去墓地', text):
            qty_m = re.search(r'(\d+)张', text)
            qty = int(qty_m.group(1)) if qty_m else 1
            if '全部' in text:
                qty = max(qty, 3)
            atoms.append(AtomEffect(type="MILL_HAND", base_value=0.3, quantity=qty,
                                    source_locations={"HAND"}, scopes_groups=mill_scopes))
        # 自身手卡丢弃（如"自己手卡全部丢弃"）
        elif re.search(r'手卡.{0,20}(?:丢弃|舍弃)', text):
            qty_m = re.search(r'(\d+)张', text)
            qty = int(qty_m.group(1)) if qty_m else 1
            # "全部"丢弃则估算为3张（平均手牌数）
            if '全部' in text:
                qty = max(qty, 3)
            atoms.append(AtomEffect(type="MILL_HAND", base_value=0.3, quantity=qty,
                                    source_locations={"HAND"}, scopes_groups=mill_scopes))
        # 从手卡堆墓
        elif re.search(r'从手卡.{0,50}(?:送去墓地|送入墓地|送墓)', text):
            qty_m = re.search(r'(\d+)张', text)
            qty = int(qty_m.group(1)) if qty_m else 1
            atoms.append(AtomEffect(type="MILL_HAND", base_value=0.3, quantity=qty,
                                    source_locations={"HAND"}, scopes_groups=mill_scopes))
        # 从额外卡组堆墓（从额外卡组选择怪兽送去墓地）
        elif re.search(r'(?:(?:从|把)(?:自己)?的?额外卡组).{0,50}(?:送去墓地|送入墓地|送墓)', text):
            qty_m = re.search(r'(\d+)张', text)
            qty = int(qty_m.group(1)) if qty_m else 1
            atoms.append(AtomEffect(type="SEND_TO_GY", base_value=2.0, quantity=qty,
                                    source_locations={"EXTRA_DECK"}, scopes_groups=mill_scopes))
        # 自己卡组从上面丢弃...去墓地（非标准语序，如第六感）
        elif re.search(r'(?:自己)?卡组.{0,10}从上面.{0,30}(?:丢弃|舍弃).{0,50}去墓地', text):
            qty_m = re.search(r'(\d+)张', text)
            qty = int(qty_m.group(1)) if qty_m else 1
            atoms.append(AtomEffect(type='MILL_DECK_TOP', base_value=0.6, quantity=qty,
                                    source_locations={'DECK'}, scopes_groups=mill_scopes))
        # 自己卡组最上面翻开送去墓地（无「从」前缀变体，如「自己卡组最上面的卡翻开送去墓地」）
        elif re.search(r'(?:自己)?卡组.{0,10}(?:最上[方边]|上面).{0,40}(?:送去墓地|送入墓地|送墓)', text):
            qty_m = re.search(r'(\d+)张', text)
            qty = int(qty_m.group(1)) if qty_m else 1
            atoms.append(AtomEffect(type="MILL_DECK_TOP", base_value=0.6, quantity=qty,
                                    source_locations={"DECK"}, scopes_groups=mill_scopes))
        # 从自己卡组堆墓
        elif re.search(r'(?:从(?:自己)?卡组).{0,50}(?:送去墓地|送入墓地|送墓)', text):
            qty_m = re.search(r'(\d+)张', text)
            qty = int(qty_m.group(1)) if qty_m else 1
            # 盲堆：从卡组上面（最上方）
            if re.search(r'卡组.{0,4}(?:最上[方边]|上面)', text):
                atoms.append(AtomEffect(type="MILL_DECK_TOP", base_value=0.6, quantity=qty,
                                        source_locations={"DECK"}, scopes_groups=mill_scopes))
            # 精确指定：带「字段」或指定卡名
            elif re.search(r'「[^」]+」.{0,10}(?:送去墓地|送入墓地|送墓)', text):
                atoms.append(AtomEffect(type="MILL_DECK_EXACT", base_value=1.5, quantity=qty,
                                        source_locations={"DECK"}, scopes_groups=mill_scopes))
            # 范围指定：种族·属性·等级·卡种等
            elif re.search(r'(?:种族|属性|等级|阶级|攻[击]?[力]?|守[备]?[力]?|怪兽|魔法|陷阱|灵摆|融合|同调|超量|链接|仪式).{0,10}(?:送去墓地|送入墓地|送墓)', text):
                atoms.append(AtomEffect(type="MILL_DECK_RANGE", base_value=1.2, quantity=qty,
                                        source_locations={"DECK"}, scopes_groups=mill_scopes))
            # 默认：盲堆
            else:
                atoms.append(AtomEffect(type="MILL_DECK_TOP", base_value=0.6, quantity=qty,
                                        source_locations={"DECK"}, scopes_groups=mill_scopes))


def _extract_atoms_d(atoms, text, card, is_negate, condition_text='', _original_text='', _anaphoric_pos=-1):
    # D. 回收（§3.2.1 D RECOVER 判定边界）
    # 提取正则：(从(自己)?墓地|从除外(状态)?).{0,20}(加入手卡|回到手卡|特殊召唤|回到卡组|返回卡组|回到额外卡组|返回额外卡组|送去墓地|送入墓地)
    # P??-FIX: 所有「回到/返回」+位置模式允许中间插「自己/对方/持有者(的)」
    # 如「回到自己卡组」「回到自己的手卡」「返回持有者的额外卡组」等
    _recover_matches = [
        # 回手
        (r'从(?:自己)?墓地.{0,40}(?:加入手卡|回到(?:自己|对方|持有者)?(?:的)?手卡)', 'RECOVER_TO_HAND', 1.5, {'GY'}),
        (r'从除外(?:状态)?.{0,40}(?:加入手卡|回到(?:自己|对方|持有者)?(?:的)?手卡)', 'RECOVER_TO_HAND', 1.5, {'BANISH'}),
        # 回卡组
        (r'从(?:.{0,20})?(?:自己)?墓地.{0,40}(?:回到(?:自己|对方|持有者)?(?:的)?卡组|返回(?:自己|对方|持有者)?(?:的)?卡组|放回(?:自己|对方|持有者)?(?:的)?卡组|弹回(?:自己|对方|持有者)?(?:的)?卡组最?(?:上面|上方)?|加入(?:到)?(?:自己|对方|持有者)?(?:的)?卡组)', 'RECOVER_TO_DECK', 0.8, {'GY'}),
        (r'从除外(?:状态)?.{0,40}(?:回到(?:自己|对方|持有者)?(?:的)?卡组|返回(?:自己|对方|持有者)?(?:的)?卡组|放回(?:自己|对方|持有者)?(?:的)?卡组|弹回(?:自己|对方|持有者)?(?:的)?卡组最?(?:上面|上方)?)', 'RECOVER_TO_DECK', 0.8, {'BANISH'}),
        # 回额外卡组
        (r'从(?:自己)?墓地.{0,40}(?:回到(?:自己|对方|持有者)?(?:的)?额外卡组|返回(?:自己|对方|持有者)?(?:的)?额外卡组)', 'RECOVER_TO_EXTRA', 1.0, {'GY'}),
        (r'从除外(?:状态)?.{0,40}(?:回到(?:自己|对方|持有者)?(?:的)?额外卡组|返回(?:自己|对方|持有者)?(?:的)?额外卡组)', 'RECOVER_TO_EXTRA', 1.0, {'BANISH'}),
        # 回场（特殊召唤）
        (r'从(?:自己)?墓地.{0,40}(?:特殊召唤)', 'RECOVER_TO_FIELD', 2.0, {'GY'}),
        (r'从除外(?:状态)?.{0,40}(?:特殊召唤)', 'RECOVER_TO_FIELD', 2.0, {'BANISH'}),
        # 从除外到墓地
        (r'从除外(?:状态)?.{0,40}(?:回到(?:自己|对方|持有者)?(?:的)?墓地|返回(?:自己|对方|持有者)?(?:的)?墓地|送去墓地|送入墓地)', 'RECOVER_BANISH_TO_GY', 1.2, {'BANISH'}),
        # 隐式GY来源：送去墓地/送入墓地在前，回到手卡在后（GY来源由触发器语境暗示）
        # 如「连锁发动的陷阱卡被送去墓地时，那张卡回到手卡」
        (r'(?:送去墓地|送入墓地).{0,60}(?:加入手卡|回到(?:自己|对方|持有者)?(?:的)?手卡)', 'RECOVER_TO_HAND', 1.5, {'GY'}),
        # P??-FIX: 隐式GY来源——通过"以...墓地...为对象"目标从句推断后回手
        # 如"以自己墓地的「怪兽」为对象才能发动。那只怪兽加入手卡"
        # 这种句式没有"从墓地"与"加入手卡"直接相邻，需要跨句推断来源为GY
        (r'以.{0,40}墓地.{0,50}为对象.{0,70}(?:加入手卡|回到(?:自己|对方|持有者)?(?:的)?手卡)', 'RECOVER_TO_HAND', 1.5, {'GY'}),
        # P??-FIX: 隐式GY来源——"XX墓地存在的...特殊召唤"（无"从"字，位置作定语）
        # 如"自己墓地存在的这张卡可以在自己场上特殊召唤"
        # 常见于OCG效果文本，以存在位置修饰主语，而非"从墓地"作状语
        (r'(?:自己)?墓地存在的[^。，\n]{0,30}(?:特殊召唤)', 'RECOVER_TO_FIELD', 2.0, {'GY'}),
        # P??-FIX: 隐式GY来源——"XX墓地存在的...回到手卡"（无"从"字，位置作定语）
        # 如"自己墓地存在的1张「融合」回到手卡"（眼球怪 84133008）
        # 与上一行结构相同，但目标是回手而非特召
        (r'(?:自己)?墓地存在的[^。，\n]{0,40}(?:加入手卡|回到(?:自己|对方|持有者)?(?:的)?手卡)', 'RECOVER_TO_HAND', 1.5, {'GY'}),
        # P??-FIX: 隐式GY来源——"XX墓地存在的...加入卡组/回到卡组"（无"从"字，位置作定语）
        # 如"选择自己墓地存在的2只名字含有「LV」的怪兽，加入到自己卡组"（四次元之墓 88089103）
        (r'(?:自己)?(?:墓地里的|墓地存在的)[^。\n]{0,50}(?:加入(?:到)?(?:自己|对方|持有者)?(?:的)?卡组|回到(?:自己|对方|持有者)?(?:的)?卡组|返回(?:自己|对方|持有者)?(?:的)?卡组|放回(?:自己|对方|持有者)?(?:的)?卡组|弹回(?:自己)?(?:的)?卡组最?(?:上面|上方)?)', 'RECOVER_TO_DECK', 0.8, {'GY'}),
        # P??-FIX: 「除外...回到场上」——除外怪兽回到场上（无「从除外」前缀的语序）
        # 如「未来视界」: "这个效果除外的怪兽表侧攻击表示回到场上"
        (r'除外[^。，\n]{0,60}(?:回到场上)', 'RECOVER_TO_FIELD', 2.0, {'BANISH'}),
    ]
    for pattern, rtype, rvalue, rsrc in _recover_matches:
        if re.search(pattern, text):
            qty_m = re.search(r'(\d+)[张只]', text)
            qty = int(qty_m.group(1)) if qty_m else 1
            atoms.append(AtomEffect(type=rtype, base_value=rvalue, quantity=qty, source_locations=rsrc))

    # P??-FIX: 跨句RECOVER_BANISH_TO_GY检测——当condition_text含"以...除外...为对象"
    # 且effect_text含"回到墓地/返回墓地"（被"才能发动"分割后丢失了"从除外"前缀）
    # 如卡83283063「战神-不知火」②：以除外的...为对象才能发动。那只怪兽回到墓地。
    if condition_text and re.search(r'(?:回到墓地|返回墓地|弹回墓地)', text) and not any(a.type == 'RECOVER_BANISH_TO_GY' for a in atoms):
        if re.search(r'除外.{0,30}为对象', condition_text):
            qty_m = re.search(r'(\d+)张', text)
            qty = int(qty_m.group(1)) if qty_m else 1
            atoms.append(AtomEffect(type='RECOVER_BANISH_TO_GY', base_value=1.2, quantity=qty, source_locations={'BANISH'}))


def _extract_atoms_e(atoms, text, card, is_negate, condition_text='', _original_text='', _anaphoric_pos=-1):
    # E. 特殊召唤（含正规召唤关键词：融合召唤/同调召唤/超量召唤/链接召唤/连接召唤/仪式召唤/灵摆召唤）
    _has_formal_summon = bool(re.search(r'融合召唤|同调召唤|超量召唤|链接召唤|连接召唤|仪式召唤|灵摆召唤|上级召唤', text))
    if '特殊召唤' in text or _has_formal_summon:
        if not is_negate:
            _extract_ss(atoms, text, card, condition_text)

    # E5. 上场条件（"只能通过...上场"）— 卡片的上场条件/限制
    # 如「第二之棺」: "这张卡只能通过「第一之棺」的效果上场。"
    # 这类文本描述的并非主动效果，而是召唤/上场的方式限制
    if not is_negate and re.search(r'(?:这张卡|此卡)只能通过「[^」]+」的效果(?:才能)?上场', text):
        scopes_e5 = extract_scope(text, card)
        atoms.append(AtomEffect(type='SS_SELF_FROM_HAND', base_value=0.5,
                                 source_locations={'HAND', 'UNKNOWN'}, quantity=1,
                                 scopes_groups=scopes_e5))

    # E2. 放置（PLACE_CARD_TO_FIELD）
    # 匹配「从卡组/墓地把...发动」（直接发动·从卡组·墓地把指定カード发动）
    # 例：护宝炮妖战利品 ②「从自己的卡组·墓地把1张「大沙海 黄金戈尔工达」发动」
    if re.search(r'(?:表侧表示放置|盖放|放置).{0,10}(?:魔法与陷阱区域|魔陷区|场上|场地区域)|(?:魔法与陷阱区域|魔陷区|场上|场地区域).{0,15}(?:表侧表示放置|盖放|放置)', text) \
       or re.search(r'从(?:自己)?的?(?:手卡(?:[·・]墓地)?|卡组|墓地).{0,40}(?:把|将|选).*?发动', text) \
       or re.search(r'从(?:自己)?卡组[^。，\n]{0,60}给[^。，\n]{0,30}装备', text) \
       or re.search(r'把[^。，\n]{0,80}从(?:自己)?卡组装备', text) \
       or re.search(r'从(?:自己)?的?(?:手卡(?:[·・]卡组)?|卡组|墓地).{0,60}让.{0,40}在自己的(?:魔法与陷阱区域|场上(?:表侧表示)?)(?:出现|放置)', text) \
       or re.search(r'从(?:自己)?(?:的)?(?:卡组|墓地|手卡).{0,80}(?:盖放|表侧表示放置)', text):
        _extract_place(atoms, text, card)

    # E2b. 灵摆区域放置（Pendulum monster self-placement into Pendulum Zone）
    # 匹配「在(自己)的灵摆区域放置」「放置到(自己)的灵摆区域」等模式
    # 灵摆怪兽从场上被破坏/解放后，自身放置在灵摆区域（非S/T区域）
    if re.search(r'(?:在(?:自己)?的?灵摆区域放置|放置到(?:自己)?的?灵摆区域)', text):
        if not any(a.type == 'PLACE_IN_PENDULUM_ZONE' for a in atoms):
            atoms.append(AtomEffect(type='PLACE_IN_PENDULUM_ZONE', base_value=2.0, source_locations={'FIELD'}))

    # E3. 通常召唤作为效果产出（把N只[条件]怪兽召唤 / 进行N只[条件]怪兽的召唤）
    # P64-FIX: 允许verb与count之间存在源位置文本（如"进行手卡1只"），使用\D*?允许非数字字符
    # P??-FIX: 匹配"那只"（指示词+量词，无显式数字）——如「妖精的传姬」："进行那只怪兽的通常召唤"
    if not is_negate and re.search(r'(?:把|进行)\D*?(?:\d+|那)只.{0,30}怪兽(?:的)?.{0,20}(?:通常)?召唤', text) and '特殊召唤' not in text:
        _qty_m = re.search(r'(\d+)只', text)
        _ss_qty = int(_qty_m.group(1)) if _qty_m else 1
        _normal_ss_scopes = extract_scope(text, card)
        atoms.append(AtomEffect(type='SS_FROM_HAND', base_value=1.0, quantity=_ss_qty,
                                source_locations={'HAND'}, scopes_groups=_normal_ss_scopes))

    # E4. 额外通常召唤（EXTRA_NORMAL_SUMMON）
    # 在通常召唤外增加通召权：如"自己在通常召唤外加上只有1次"
    # "在通常召唤之外，可以再进行1次通常召唤"
    # P??-FIX: 匹配"通常召唤外加上"等句式（石蕊的剑士/宝石骑士·斜绿等）
    if not is_negate and re.search(r'(?:通常召唤外加上|在通常召唤之外|可以进行\d+次通常召唤|可以进行通常召唤(?:最多)?\d+次)', text):
        _extra_ns_scopes = extract_scope(text, card)
        atoms.append(AtomEffect(type='EXTRA_NORMAL_SUMMON', base_value=2.5, quantity=1,
                                scopes_groups=_extra_ns_scopes))


def _extract_atoms_f(atoms, text, card, is_negate, condition_text='', _original_text='', _anaphoric_pos=-1):
    # F. 去除
    _extract_removal(atoms, text, is_negate, card, condition_text)


def _extract_atoms_g(atoms, text, card, is_negate, condition_text='', _original_text='', _anaphoric_pos=-1):
    # G. 无效
    _extract_negate(atoms, text, card)


def _extract_atoms_h(atoms, text, card, is_negate, condition_text='', _original_text='', _anaphoric_pos=-1):
    # H. 封锁
    _extract_lock(atoms, text, card)

    # P65-FIX: 照应词指代攻击封锁补完
    # 当原文本含照应词（那只/那些/那个怪兽）+不能攻击，且照应词已被解析器移除时，
    # 创建 ATTACK_LOCK_TARGET 原子（原条件因缺少「对方」/「双方」而漏配）
    if (_anaphoric_pos >= 0
        and '不能攻击' in text
        and not any(a.type == 'ATTACK_LOCK_TARGET' for a in atoms)
        and re.search(r'(?:那只|那些|那个).{0,5}(?:怪兽|卡).{0,20}不能攻击', _original_text)):
        atoms.append(AtomEffect(type="ATTACK_LOCK_TARGET", base_value=1.2))


def _extract_atoms_i(atoms, text, card, is_negate, condition_text='', _original_text='', _anaphoric_pos=-1):
    # I. LP
    m = re.search(r'(?:给予|给与|受到)(?:\D*?)(\d+)(?:分)?伤害', text)
    if m:
        damage = int(m.group(1))
        atoms.append(AtomEffect(type="LP_DAMAGE", base_value=0.5, quantity=damage))
    # PIX: 基于怪兽攻击力/守备力的基本分回复（如「神秘的中华锅」）
    if re.search(r'攻击力或守备力.{0,40}(?:回复|基本分)', text):
        atoms.append(AtomEffect(type="LP_RECOVER", base_value=1.5))
    elif '回复' in text and '基本分' in text: atoms.append(AtomEffect(type="LP_RECOVER", base_value=0.3))
    if re.search(r'攻击力数值的伤害', text): atoms.append(AtomEffect(type="LP_DAMAGE_EQUAL_TO_ATK", base_value=1.0))

    # I1b. LP halve: "对方基本分变成一半" / "基本分变成一半" / "基本分减半"
    if re.search(r'基本分变[成]?[^。]{0,40}一半', text) or re.search(r'基本分.{0,10}减半', text):
        atoms.append(AtomEffect(type="LP_HALVE", base_value=4.0))

    # I1c. Damage become half: "战斗伤害变成一半" / "受到的伤害变成一半" — damage taken is halved
    # Partial damage mitigation — weaker than full negation (LP_DAMAGE_NEGATE = 1.5)
    if re.search(r'(?:战斗|受到的)?伤害变成一半', text):
        atoms.append(AtomEffect(type="LP_DAMAGE_HALVE", base_value=1.2))

    # I1d. Battle damage taken by both players — "战斗伤害由双方玩家承受"
    # The battle damage from this card's battle is also inflicted to both players.
    # This reflects damage to the opponent (positive) while also dealing it to self.
    if re.search(r'战斗伤害由双方玩家承受', text):
        atoms.append(AtomEffect(type="BATTLE_DAMAGE_REFLECT", base_value=2.0,
                                data_source_layer='L0_TEXT_EXTRACTABLE'))

    # I1e. Battle damage set to a fixed value — "战斗伤害的数值变为1000点" etc.
    # Sets the battle damage dealt to a specific fixed amount (e.g. 1000).
    # This is a damage modification effect (cap/floor), similar to LP_DAMAGE_HALVE
    # in being a partial modification — weaker than full negation (LP_DAMAGE_NEGATE = 1.5)
    # but with guaranteed value floor.
    if re.search(r'战斗伤害的?数值?(?:变[成位为]|成为)(\d+)点', text):
        atoms.append(AtomEffect(type="LP_DAMAGE_SET", base_value=1.2))

    # I1f. Battle damage multiplier — "战斗伤害变成2倍" / "战斗伤害变成N倍"
    # Framework §3.2.1 defines DOUBLE_BATTLE_DAMAGE with base_value=1.0
    # Model enum name: BATTLE_DAMAGE_DOUBLE (card.py:568)
    if re.search(r'战斗伤害.{0,30}变成(\d+)倍', text):
        atoms.append(AtomEffect(type="BATTLE_DAMAGE_DOUBLE", base_value=1.0))

    # I2. LP cost negation -- "不支付基本分"/"不需支付基本分" (LP cost waived for activations)
    # Examples: 魔力侧约术 (4259068): "发动魔法卡时不需支付基本分。"
    if re.search(r'(?:不(?:需|需要|用)?|无[需须])支付基本分|基本分(?:不支付|を支払わない)|不用[需需要]?支付基本分', text):
        atoms.append(AtomEffect(type="LP_COST_NEGATE", base_value=2.0, quantity=1))


def _extract_atoms_j(atoms, text, card, is_negate, condition_text='', _original_text='', _anaphoric_pos=-1):
    # J. ATK/DEF
    atk_become = re.search(r'(?:攻击力|ATK).{0,10}(?:变成|变为)(\d+)', text)
    atk_gain_match = re.search(r'(?:攻击力|ATK).{0,20}(?:上升|提升|增加|下降|降低|变成|变为|成为)', text) or \
                     re.search(r'(?:上升|提升|增加|下降|降低|变成|变为|成为).{0,20}(?:攻击力|ATK)', text)
    if atk_become:
        target_val = int(atk_become.group(1))
        if card.atk is None:
            if target_val == 0:
                base = 2500 / 500 * 0.4  # 使用2500（期望怪兽ATK）为基准
            else:
                base = target_val / 500 * 0.4
        else:
            base = abs(target_val - card.atk) / 500 * 0.4
        # quantity应表示受影响怪兽数，非ATK数值；默认1（base_value已编码变化幅度）
        qty = 3 if '全部' in text else 1
        # P55-FIX-3: 区分ATK变化目标归属（对方=OPPONENT, 自己=OWN），避免icp中错误覆盖
        from model.card import TargetOwner as _TgtOwner
        _atk_to = _TgtOwner.OPPONENT
        if re.search(r'自己场上|自己的|自己怪兽', text):
            _atk_to = _TgtOwner.OWN
        elif re.search(r'对方场上|对手场上|对手怪兽', text):
            _atk_to = _TgtOwner.OPPONENT
        if '双方' in text or '各自' in text:
            _atk_to = _TgtOwner.BOTH
        atoms.append(AtomEffect(type="ATK_BECOME", base_value=base, quantity=qty, target_owner=_atk_to))
    elif atk_gain_match:
        # 攻击力变化时间性区分（spec: ATK_GAIN 永久/临时/在场持续）
        # 临时性关键词
        temp_kw = (r'直到回合结束|直到结束阶段|直到这个回合的结束|这个回合内|这回合|本次战斗中|直到结束流程'
                   r'|until the end of this turn|until the End Phase'
                   r'|ターン終了時まで|エンドフェイズまで')
        is_temp = re.search(temp_kw, text)
        is_decrease = bool(re.search(r'(?:下降|降低)', text))
        # P62-FIX: 检查目标是否可指向对方怪兽——降低对方ATK为正面收益，不反转符号
        _atk_self_only = (
            bool(re.search(r'自己场上', text)) or
            (bool(re.search(r'(?:这张卡|此卡)', text)) and
             not bool(re.search(r'以外的|以外|之外|其他卡|其他的', text)))
        ) and not bool(re.search(r'选择场上|对方场上', text))
        # 真正永久标记
        is_permanent = bool(re.search(r'只要这张卡在场上(?:表侧表示)?存在.*攻击力(?:上升|提升|增加)', text))
        # P55-FIX-3: 区分ATK变化目标归属（对方=OPPONENT, 自己=OWN）
        from model.card import TargetOwner as _TgtOwner
        _atk_to = _TgtOwner.OPPONENT
        # PXX-FIX: check opponent-targeting first when both keywords appear
        if re.search(r'对方场上|对手场上|对手怪兽', text):
            _atk_to = _TgtOwner.OPPONENT
        elif re.search(r'自己场上|自己的|自己怪兽', text):
            _atk_to = _TgtOwner.OWN
        if '双方' in text or '各自' in text:
            _atk_to = _TgtOwner.BOTH
        if is_temp:
            # P??-FIX: 检测"攻击力...上升...守备力数值"——ATK上升量等于目标DEF值
            # 典型如"集中插座(20501450)"：攻击力直到回合结束时上升那个守备力数值
            # 此类效果价值远高于固定ATK上升(0.25)，基于期望DEF~2000估算
            if re.search(r'守备力数值', text):
                base_val = 1.5
            elif re.search(r'变[成位][^。]{0,20}倍', text):
                # P??-FIX: 检测"变成...倍"模式——ATK/DEF倍数变化（如"变成两倍"）
                base_val = 1.5
            elif is_decrease and _atk_self_only:
                base_val = -0.25
            else:
                base_val = 0.25
            atoms.append(AtomEffect(type="ATK_GAIN_TEMPORARY", base_value=base_val, target_owner=_atk_to))
        elif is_permanent:
            if is_decrease and _atk_self_only:
                base_val = -0.38
            else:
                base_val = 0.38
            atoms.append(AtomEffect(type="ATK_GAIN", base_value=base_val, target_owner=_atk_to))  # 永久用基本型
        else:
            if is_decrease and _atk_self_only:
                base_val = -0.35
            elif re.search(r'基本分.{0,10}(?:差|不同|差異)', text):
                base_val = 1.5  # LP差ATK可变增益——可高达数千，中位估值~2000
            else:
                base_val = 0.35
            # PXX-FIX: all-opponent-monster ATK change — detect plural target
            _atk_qty = 1
            if re.search(r'对方场上[^。，\n]*?怪兽的(?:攻击力|守备力)', text) and not re.search(r'对方场上[^。，\n]*?\d+只', text):
                _atk_qty = 3  # all opponent monsters, expected count
            # 默认：无时限关键词且无"只要"永久标记 → WHILE_ON_FIELD（在场持续）
            atoms.append(AtomEffect(type="ATK_GAIN_WHILE_ON_FIELD", base_value=base_val, quantity=_atk_qty, target_owner=_atk_to))
    
    def_become = re.search(r'(?:守备力|DEF).{0,10}(?:变成|变为)(\d+)', text)
    def_gain_match = re.search(r'(?:守备力|DEF).{0,20}(?:上升|提升|增加|下降|降低|变成|变为|成为)', text) or \
                     re.search(r'(?:上升|提升|增加|下降|降低|变成|变为|成为).{0,20}(?:守备力|DEF)', text)
    if def_become:
        target_val = int(def_become.group(1))
        if card.def_value is None:
            if target_val == 0:
                base = 2500 / 500 * 0.4  # 使用2500（期望怪兽DEF）为基准
            else:
                base = target_val / 500 * 0.4
        else:
            base = abs(target_val - card.def_value) / 500 * 0.4
        # quantity应表示受影响怪兽数，非DEF数值
        qty = 3 if '全部' in text else 1
        # P55-FIX-3: 区分DEF变化目标归属
        from model.card import TargetOwner as _TgtOwner
        _def_to = _TgtOwner.OPPONENT
        if re.search(r'自己场上|自己的|自己怪兽', text):
            _def_to = _TgtOwner.OWN
        elif re.search(r'对方场上|对手场上|对手怪兽', text):
            _def_to = _TgtOwner.OPPONENT
        if '双方' in text or '各自' in text:
            _def_to = _TgtOwner.BOTH
        atoms.append(AtomEffect(type="DEF_BECOME", base_value=base, quantity=qty, target_owner=_def_to))
    elif def_gain_match:
        # P??-FIX: 排除"攻击力...上升...守备力数值"模式——该模式是ATK参照DEF值上升，
        # 而非DEF本身变化（如"集中插座"：攻击力直到回合结束时上升那个守备力数值）
        if re.search(r'攻击力.{0,40}(?:上升|提升|增加).{0,15}守备力数值', text):
            pass
        else:
            is_decrease = bool(re.search(r'(?:下降|降低)', text))
            base = 0.20 if re.search(r'直到(?:回合|结束阶段)', text) else 0.30
            # P62-FIX: 检查目标是否可指向对方怪兽——降低对方DEF为正面收益，不反转符号
            _def_self_only = (
                bool(re.search(r'自己场上', text)) or
                (bool(re.search(r'(?:这张卡|此卡)', text)) and
                 not bool(re.search(r'以外的|以外|之外|其他卡|其他的', text)))
            ) and not bool(re.search(r'选择场上|对方场上', text))
            if is_decrease and _def_self_only:
                base = -base
            # P??-FIX: 检测"变成...倍"模式——DEF倍数变化（如"变成两倍"）
            if re.search(r'变[成位][^。]{0,20}倍', text):
                base = 1.0
            atoms.append(AtomEffect(type="DEF_GAIN", base_value=base))

    # P??-FIX: 被动连续型ATK/DEF公式定义——"攻击力/守备力是...的数值"模式
    # 如「寄生体 壁虱」(87978805): "这张卡的攻击力·守备力是场上的衍生物的数量×500的数值。"
    # 该句式无"上升/下降/变成"等典型ATK变化关键词，而是用"是...的数值"定义公式型ATK/DEF
    _atk_def_formula = re.search(r'(?:这张卡.*)?攻击力[·・].{0,3}守备力.{0,30}(?:是|为).{0,80}的数值', text)
    if _atk_def_formula and not atk_become and not atk_gain_match and not def_become and not def_gain_match:
        from model.card import TargetOwner as _TgtOwner
        atoms.append(AtomEffect(type="ATK_GAIN_WHILE_ON_FIELD", base_value=0.5, target_owner=_TgtOwner.OWN))
        atoms.append(AtomEffect(type="DEF_GAIN", base_value=0.5))

    # J2. ATK/DEF交换 (ATK_DEF_SWAP)
    # 匹配"攻击力·守备力直到回合结束时交换"——交换ATK和DEF
    atk_def_swap = bool(re.search(r'(?:攻击力|ATK).{0,20}交换', text) and re.search(r'(?:守备力|DEF)', text))
    if atk_def_swap:
        _swap_to = TargetOwner.BOTH if '场上' in text else TargetOwner.OPPONENT
        atoms.append(AtomEffect(type="ATK_DEF_SWAP", base_value=2.0, quantity=1, target_owner=_swap_to))

    # J2b. ATK swap between monsters (相互交换)
    # "原本攻击力相互交换" — swap original ATK between own and opponent's monster
    # e.g. "自己场上1只...怪兽与对方场上1只...怪兽的原本攻击力相互交换"
    # This is a temporary ATK modulation that boosts your monster's ATK
    # while reducing opponent's, until end of turn.
    if not atk_def_swap and re.search(r'(?:原本)?攻击力.{0,10}相互交换', text):
        atoms.append(AtomEffect(type="ATK_GAIN_TEMPORARY", base_value=0.5, target_owner=TargetOwner.BOTH))


def _extract_atoms_k(atoms, text, card, is_negate, condition_text='', _original_text='', _anaphoric_pos=-1):
    # K. 代破（DESTROY_SUBSTITUTE）
    # spec: 需在 cost 之前优先匹配——若语境是"作为代替"而非"才能发动"的cost
    #   中文: (可以|能)(作为代替|代替)(把|将)这张卡(\d+)个超量素材取除 → DESTROY_SUBSTITUTE_DETACH
    #   中文: (可以|能)(把|将)这张卡(\d+)个超量素材取除(作为代替|代替)     → DESTROY_SUBSTITUTE_DETACH
    #   中文: (可以|能)(作为代替|代替)(把|将)这张卡送去墓地    → DESTROY_SUBSTITUTE_SEND_SELF
    #   中文: (可以|能)(作为代替|代替)(把|将)(手卡·墓地|手卡|墓地|场上|自己场上)的这张卡除外 → DESTROY_SUBSTITUTE_BANISH_SELF（提取 source_locations）
    #   中文: (可以|能)(作为代替|代替)(把|将)这张卡除外        → DESTROY_SUBSTITUTE_BANISH_SELF（默认{ FIELD }）
    if re.search(r'(?:可以作为代替|代替)', text) and '才能发动' not in text:
        # P25: DESTROY_SUBSTITUTE_DETACH — 超量素材取除代替
        detach_m = re.search(
            r'(?:可以|能)(?:作为代替|代替)(?:把|将)这张卡(\d+)个超量素材取除|'
            r'(?:可以|能)(?:把|将)这张卡(\d+)个超量素材取除(?:作为代替|代替)',
            text
        )
        if detach_m:
            qty = int((detach_m.group(1) or detach_m.group(2) or '1'))
            atoms.append(AtomEffect(type='DESTROY_SUBSTITUTE_DETACH', base_value=2.0, quantity=qty))
        # P25: DESTROY_SUBSTITUTE_SEND_SELF — 送墓代替
        elif re.search(r'(?:可以|能)(?:作为代替|代替)(?:把|将)这张卡送去墓地', text):
            atoms.append(AtomEffect(type='DESTROY_SUBSTITUTE_SEND_SELF', base_value=2.0))
        # P25: DESTROY_SUBSTITUTE_BANISH_SELF — 除外代替（含来源位置提取）
        elif re.search(r'(?:可以|能)(?:作为代替|代替)(?:把|将).*这张卡除外', text):
            src_locs = set()
            if re.search(r'手卡·墓地', text):
                src_locs = {'HAND', 'GY'}
            elif re.search(r'手卡', text):
                src_locs = {'HAND'}
            elif re.search(r'墓地', text):
                src_locs = {'GY'}
            elif re.search(r'场上|自己场上', text):
                src_locs = {'FIELD'}
            else:
                src_locs = {'FIELD'}  # 默认
            atoms.append(AtomEffect(type='DESTROY_SUBSTITUTE_BANISH_SELF', base_value=2.2,
                                    source_locations=src_locs))
        # 泛用代破回退
        elif re.search(r'(?:可以作为代替|作为代替|的代替)', text):
            atoms.append(AtomEffect(type='DESTROY_SUBSTITUTE', base_value=1.8))


def _extract_atoms_l(atoms, text, card, is_negate, condition_text='', _original_text='', _anaphoric_pos=-1):
    # L. 保护
    _extract_protection(atoms, text, card)

    # L2. 效果对象转移 (TARGET_REDIRECT)
    # Use _original_text — anaphoric resolver may remove "那个效果" from text
    if (re.search(r'把那个效果的对象[转换变为]', _original_text)
        or re.search(r'那个对象转移[为]', text)):
        atoms.append(AtomEffect(type="TARGET_REDIRECT", base_value=1.5,
                                data_source_layer='L0_TEXT_EXTRACTABLE'))
    # L2b. 攻击对象转移 (ATTACK_REDIRECT)
    # 匹配 "攻击对象转移为" / "攻击对象转移" 等攻击目标转移效果
    # 或 "攻击对象由...选择"（如"对方怪兽的攻击对象由这张卡的控制者选择"）
    if re.search(r'攻击对象转移[为]', text) or \
       re.search(r'攻击对象由.{0,30}选择', text):
        atoms.append(AtomEffect(type="ATTACK_REDIRECT", base_value=1.5,
                                data_source_layer='L0_TEXT_EXTRACTABLE'))
    # P??-FIX: 强制攻击——对方怪兽向己方怪兽作出攻击，进行伤害计算
    # 如卡88482761「掷骰战斗」②：「向那只自己怪兽作出攻击，进行伤害计算。」
    if not any(a.type == 'ATTACK_REDIRECT' for a in atoms):
        if re.search(r'向[^。\n]{0,40}(?:作出|进行)攻击[^。\n]{0,40}进行伤害计算', text):
            atoms.append(AtomEffect(type="ATTACK_REDIRECT", base_value=1.5,
                                    data_source_layer='L0_TEXT_EXTRACTABLE'))
        # P??-FIX: 强制攻击目标指定——「必须以...为攻击对象」/「只能以...为攻击对象」
        # 如卡90740329「挑衅」:「对方这个回合攻击的场合，必须以选择的怪兽为攻击对象。」
        # 如卡92854392「拦路的强敌」:「对方只能以所选择的这只怪兽为攻击对象」
        elif re.search(r'(?:必须|只能)[^。\n]{0,40}(?:为|作为)攻击对象', text):
            atoms.append(AtomEffect(type="ATTACK_REDIRECT", base_value=1.5,
                                    data_source_layer='L0_TEXT_EXTRACTABLE'))


def _extract_atoms_m(atoms, text, card, is_negate, condition_text='', _original_text='', _anaphoric_pos=-1):
    # M. 控制权
    # P??-FIX: 匹配「控制权回归」句式——被动控制权返还效果（如洗脑解除94739788）
    # "自己与对方场上存在的所有怪兽的控制权回归原本持有者"
    # 这是永续效果，主动方为控制权回归自身（保护自己怪兽不被抢夺）
    if re.search(r'控制权回归', text):
        atoms.append(AtomEffect(type="TAKE_CONTROL_FROM_OPPONENT", base_value=2.5))
    # P??-FIX: 匹配「得到装备怪兽的控制权」句式——"装备怪兽"指代对方怪兽（由前文装备效果确立）
    elif re.search(r'(?:得到|获得).{0,30}控制权|控制权.{0,30}(?:得到|获得)', text) and ('对方' in text or '对方' in condition_text or '装备怪兽' in text):
        atoms.append(AtomEffect(type="TAKE_CONTROL_FROM_OPPONENT", base_value=2.5))
    elif re.search(r'(?:控制权|得到这张卡).{0,30}对方', text):
        # P??-FIX: 临时性控制权转移（含“直到…结束阶段”等持续时间关键词）
        # 有战略用途（直接攻击、触发效果等），使用正值而非-0.5
        if re.search(r'直到.{0,30}(?:结束阶段|回合结束|回合的|结束)', text):
            atoms.append(AtomEffect(type="GIVE_CONTROL_TO_OPPONENT", base_value=1.5))
        else:
            atoms.append(AtomEffect(type="GIVE_CONTROL_TO_OPPONENT", base_value=-0.5))
    elif re.search(r'控制权交换', text):
        # P??-FIX: 控制权交换（双向）——如吸血鬼·红男爵①：支付1000LP，
        # 以对方场上1只怪兽和这张卡以外的自己场上1只「吸血鬼」怪兽为对象，
        # 那2只怪兽的控制权交换。视为取得对方怪兽控制权。
        atoms.append(AtomEffect(type="TAKE_CONTROL_FROM_OPPONENT", base_value=2.5))


def _extract_atoms_n(atoms, text, card, is_negate, condition_text='', _original_text='', _anaphoric_pos=-1):
    # N. 卡名变更
    # P??-FIX: 扩展匹配「这张卡只要在怪兽区域存在，卡名当作～使用」格式
    #         原模式只匹配「卡名只要在[^存]*存在」或「这张卡的卡名」前缀，
    #         漏配「这张卡只要在…存在，卡名当作」的分句模式
    if re.search(r'卡名[^。，\n]*?当作[^。，\n]*?\u300c([^\u300d]+)\u300d[^。，\n]*?使用', text):
        atoms.append(AtomEffect(type="NAME_CHANGE", base_value=1.0))
    elif re.search(r'卡名变成[^。\n]*?\u300c[^\u300d]+\u300d', text):
        # "卡名变成「XX」，　当作YY使用" — comma splits the two clauses, so the
        # primary pattern above fails. This catch matches the name-change half alone.
        atoms.append(AtomEffect(type="NAME_CHANGE", base_value=1.0))
    elif re.search(r'当作[^。，\n]*?同名卡使用', text):
        atoms.append(AtomEffect(type="NAME_CHANGE", base_value=1.0))

    # N2. 手卡窥视（HAND_INSPECT）
    # 匹配「指定对方的1张手卡进行观看」「把对方手卡确认」「窥视对方手卡」「确认对方抽到的卡」等
    if re.search(r'指定.{0,30}手卡.{0,30}(?:进行)?观看|确认.{0,15}手卡|窥视.{0,15}手卡|确认.{0,30}(?:对方|对手).{0,20}抽.{0,10}卡', text):
        atoms.append(AtomEffect(type="HAND_INSPECT", base_value=0.8))

    # N3. 卡组顶侦察（DECK_TOP_SCOUT）
    # 翻开卡组最上面N张卡→放回/排列（卡组顶侦察+排列操作，§3.2.1 DECK_TOP_SCOUT）
    # 模式：翻开.{0,20}卡组最上面.{0,10}\\d+张.{0,30}放回
    if not any(a.type == 'DECK_TOP_SCOUT' for a in atoms):
        if re.search(r'翻开[^。\n]{0,30}卡组最上面[^。\n]{0,10}\d+张[^。\n]{0,50}放回', text):
            atoms.append(AtomEffect(type='DECK_TOP_SCOUT', base_value=0.6, quantity=1,
                                    data_source_layer='L0_TEXT_EXTRACTABLE'))
