"""
parser/atom_extractor.py — 原子效果提取
从卡片效果文本中提取 AtomEffect 列表。
"""

import re
from model.card import Card, CardType, AtomEffect, ScopeCondition, Rider, BattlePosition, TargetOwner
from parser.scope_extractor import extract_scope
from parser.anaphoric_resolver import resolve_anaphoric_references, extract_antecedent_scope


def extract_atoms(text: str, card: Card, condition_text: str = "") -> list[AtomEffect]:
    """从效果文本中提取所有原子效果
    P54-ARCH-3: 照应词指代链解析——在scope提取前解析"那些怪兽"等指代
    """
    atoms: list[AtomEffect] = []

    # Save original text before anaphoric resolution — some patterns
    # (e.g. TARGET_REDIRECT) depend on exact phrasing that the resolver removes
    _original_text = text

    # P54-ARCH-3: 解析照应词指代
    anaphoric_result = resolve_anaphoric_references(text, text, "")
    if anaphoric_result["consumed_count"] > 0:
        text = anaphoric_result["modified_text"]
        _anaphoric_scope = anaphoric_result.get("resolved_scope", [])
        _anaphoric_pos = anaphoric_result.get("apply_to_atoms_after_position", -1)
    else:
        _anaphoric_scope = []
        _anaphoric_pos = -1

    is_negate = _is_negate_context(text)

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

    # F. 去除
    _extract_removal(atoms, text, is_negate, card, condition_text)

    # G. 无效
    _extract_negate(atoms, text, card)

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

    # O. 补充24
    _extract_misc_atoms(atoms, text, card, _anaphoric_pos, _original_text)
    _extract_bare_atoms(atoms, text, card, condition_text)

    # P50-P57: 补完所有缺失的15个原子提取
    from parser.atom_missing import _extract_missing_atoms
    _extract_missing_atoms(atoms, text, card)

    # P57-FIX-2: 效果副作用自毁
    _extract_self_destruct_consequence(atoms, text, card)

    # P56-FIX-2: RETURN_TO_DECK 位置子类型标记
    _annotate_return_position(atoms, text)

    # P54-ARCH-3: 照应词scope注入
    if _anaphoric_scope:
        for atom in atoms:
            if not hasattr(atom, 'scopes_groups') or not atom.scopes_groups:
                atom.scopes_groups = [_anaphoric_scope] if _anaphoric_scope else []
            else:
                for sg in atom.scopes_groups:
                    for s in _anaphoric_scope:
                        if s not in sg:
                            sg.append(s)

    # P56-ARCH-4: 后处理
    annotate_data_source(atoms)
    # P44-GAP-3C: "各" AND来源检测
    _annotate_source_locations_and(text, atoms)

    return atoms


# P55-ARCH-4: parse_atoms 别名，与 spec 文档中的函数名一致
def parse_atoms(text: str, card: Card) -> list[AtomEffect]:
    """parse_atoms 是 extract_atoms 的别名（P55-ARCH-4 spec 文档使用此名称）。"""
    return extract_atoms(text, card)


def _is_negate_context(text: str) -> bool:
    """精确判定否定语义上下文"""
    if re.search(r'(?:那个|该|那次).{0,5}(?:效果|发动|召唤).{0,5}无效', text):
        if re.search(r'破坏', text):
            return True
    if re.search(r'(?:无效|不能发动).{0,10}(?:那个|该|那次)', text):
        return True
    if re.search(r'(?:那次|那个).{0,5}(?:特殊召唤|召唤).{0,5}无效', text):
        return True
    if re.search(r'不能对应.{0,10}发动', text):
        return True
    return False


def _extract_protection(atoms: list[AtomEffect], text: str, card: Card):
    """提取保护型原子效果（含授予型光环的区分）"""
    _is_aura = not any(
        s.scope_type == 'SELF_ONLY'
        for sg in (extract_scope(text, card) or [])
        for s in sg
    ) and bool(re.search(r'(?:只要|若).{0,40}(?:存在|限)', text))
    _prot_target = "SCOPE_ALL" if _is_aura else "SELF"

    _per_ben_freq = -1
    _pbf_m = re.search(r'(?:各1回合)?各有(\d)次', text)
    if _pbf_m:
        _per_ben_freq = int(_pbf_m.group(1))

    if re.search(r'不会成为[^。，\n]{0,20}对象', text):
        atoms.append(AtomEffect(type="TARGET_IMMUNE", base_value=1.5,
                                protection_target=_prot_target, per_beneficiary_frequency=_per_ben_freq))
    if re.search(r'不能(?:把|选择).{0,30}作为.{0,40}对象', text):
        atoms.append(AtomEffect(type="TARGET_IMMUNE_CANNOT_BE_TARGETED", base_value=1.6,
                                protection_target=_prot_target, per_beneficiary_frequency=_per_ben_freq))
    if re.search(r'不会被[^。，\n]{0,15}效果破坏', text):
        atoms.append(AtomEffect(type="EFFECT_DESTROY_IMMUNE", base_value=2.0,
                                protection_target=_prot_target, per_beneficiary_frequency=_per_ben_freq))
    if re.search(r'不会被[^。，\n]{0,12}?战斗破坏', text):
        atoms.append(AtomEffect(type="BATTLE_DESTROY_IMMUNE", base_value=1.2,
                                protection_target=_prot_target, per_beneficiary_frequency=_per_ben_freq))
    if re.search(r'不受[^。\n]{0,80}(?:的效果影响|效果的影响)', text):
        atoms.append(AtomEffect(type="EFFECT_DESTROY_IMMUNE", base_value=2.5,
                                protection_target=_prot_target, per_beneficiary_frequency=_per_ben_freq))
    if re.search(r'不能(?:把|将|选择).{0,30}作为.{0,40}对象', text) and not any(
        a.type in ('TARGET_IMMUNE', 'TARGET_IMMUNE_CANNOT_BE_TARGETED') for a in atoms):
        atoms.append(AtomEffect(type="TARGET_IMMUNE_CANNOT_BE_TARGETED", base_value=1.6,
                                protection_target=_prot_target, per_beneficiary_frequency=_per_ben_freq))
    if re.search(r'不会被战斗.{0,3}效果破坏', text):
        atoms.append(AtomEffect(type="EFFECT_DESTROY_IMMUNE", base_value=2.0,
                                protection_target=_prot_target, per_beneficiary_frequency=_per_ben_freq))
        atoms.append(AtomEffect(type="BATTLE_DESTROY_IMMUNE", base_value=1.2,
                                protection_target=_prot_target, per_beneficiary_frequency=_per_ben_freq))
    # Generic "不会被破坏" (no "效果" or "战斗" specifier) — full destruction immunity
    # This is a fallback after the specific patterns above, matching only when
    # neither "效果破坏" nor "战斗破坏" appears between "不会被" and "破坏".
    if re.search(r'不会被[^。，\n]{0,12}?破坏', text) and not any(
        a.type in ('EFFECT_DESTROY_IMMUNE', 'BATTLE_DESTROY_IMMUNE') for a in atoms):
        atoms.append(AtomEffect(type="EFFECT_DESTROY_IMMUNE", base_value=2.0,
                                protection_target=_prot_target, per_beneficiary_frequency=_per_ben_freq))
        atoms.append(AtomEffect(type="BATTLE_DESTROY_IMMUNE", base_value=1.2,
                                protection_target=_prot_target, per_beneficiary_frequency=_per_ben_freq))
    if re.search(r'不会被解放', text):
        atoms.append(AtomEffect(type="TRIBUTE_IMMUNE", base_value=1.5))
    if re.search(r'不能解放', text) and '这张卡' in text:
        atoms.append(AtomEffect(type="TRIBUTE_IMMUNE", base_value=1.5))

    # PXX-FIX: "控制权不能变更" — control change immunity
    # e.g. 元素女武神(97623219): "水属性：这张卡的控制权不能变更"
    # e.g. 魔龙星-饕餮(99946920) ③: "同调怪兽不能把控制权变更"
    # §6.1: CONTROL_IMMUNE base_value=0.25 in framework atom catalog
    if re.search(r'(?:控制权不能变更|不能把控制权变更)', text):
        atoms.append(AtomEffect(type="CONTROL_IMMUNE", base_value=0.25, protection_target="SELF"))

    # PXX-FIX: "不会被无效化" — negation immunity (e.g. Pendulum Summon cannot be negated)
    # This is a protection effect: the card or its summon cannot be negated.
    # Uses IMMUNE_ACTIVATED_EFFECTS as the closest existing atom type (registered in catalog but never extracted).
    if re.search(r'不会被无效化', text):
        atoms.append(AtomEffect(type="IMMUNE_ACTIVATED_EFFECTS", base_value=2.0, protection_target="SELF"))


def _extract_misc_atoms(atoms: list[AtomEffect], text: str, card: Card, _anaphoric_pos: int = -1, _original_text: str = ""):
    """补充24：提取杂项原子类型"""
    # LEVEL_CHANGE（等级变更）
    # spec: (这张卡的)?(等级|星级)(变成|变为)(\d+)星
    #       (这张卡的)?(等级|星级)(上升|下降)(\d+)
    #       (this card's )?[Ll]evel becomes (\d+)
    #       (このカードの)?レベルは(\d+)になる
    #   LEVEL_MODULATION: 等级变成(1~\d+的任意等级|任意等级)
    #   时间性区分：含时间限制关键词 → LEVEL_CHANGE_SELF_UNTIL_END（价值×0.7）
    level_change_self = re.search(
        r'(?:这张卡的)?(?:等级|星级)[^。\n]{0,20}(?:变成|变为)(\d+)星|'
        r'(?:这张卡的)?(?:等级|星级)[^。\n]{0,20}(?:上升|下降)(\d+)|'
        r'(?:把)?(?:这张卡的)?(?:等级|星级).{0,15}当作(\d+)星|'
        r"(?:this card's )?[Ll]evel becomes (\d+)|"
        r'(?:このカードの)?レベルは(\d+)になる',
        text
    )
    # LEVEL_MODULATION: 等级变为任意值
    level_mod = re.search(r'等级变成(?:1~\d+的任意等级|任意等级)', text)
    if level_mod:
        is_temp = bool(re.search(r'直到回合结束|直到结束阶段|这个回合内|这回合|until the end|エンドフェイズまで', text))
        base_val = 0.6 * (0.7 if is_temp else 1.0)
        atoms.append(AtomEffect(type='LEVEL_MODULATION', base_value=base_val))
    elif level_change_self:
        # 自身等级变更
        is_temp = bool(re.search(r'直到回合结束|直到结束阶段|这个回合内|这回合|until the end|エンドフェイズまで', text))
        base_val = 0.5 * (0.7 if is_temp else 1.0)
        atoms.append(AtomEffect(type='LEVEL_CHANGE_SELF', base_value=base_val))
    # "当作N星" without explicit "等级/星级" keyword (OCG: "当作2星怪兽" = treat as Level 2)
    elif re.search(r'当作(\d+)星', text):
        is_temp = bool(re.search(r'直到回合结束|直到结束阶段|这个回合内|这回合|until the end|エンドフェイズまで', text))
        base_val = 0.5 * (0.7 if is_temp else 1.0)
        atoms.append(AtomEffect(type='LEVEL_CHANGE', base_value=base_val))
    # 其他怪兽等级变更
    elif re.search(r'(?:选择|选).{0,10}(?:等级|星级)(?:变成|变为|上升|下降)(\d+)', text):
        atoms.append(AtomEffect(type='LEVEL_CHANGE_OTHER', base_value=0.3))
    # 回退：任意等级变更
    elif re.search(r'(?:等级|星级)[^。\n]{0,20}(?:变成|上升|下降|变化|变更)', text) or \
         re.search(r'(?:变成|变为)[^。\n]{0,20}(?:等级|星级)', text):
        atoms.append(AtomEffect(type='LEVEL_CHANGE', base_value=0.5))
    # ATTRIBUTE_GRANT（属性赋予/变更）
    # spec: (这张卡的)?属性(也?)(变成|变为|当作|也当作|视为)([光暗地水炎风神])属性
    #       这张卡(也?)(有|拥有).*属性
    #       (this card's )?[Aa]ttribute (also )?(becomes|is also treated as)
    # ATTRIBUTE_GRANT_ALL: (自己场上|场上)的怪兽(也?)当作([光暗地水炎风神])属性
    if not any(a.type in ('ATTRIBUTE_GRANT', 'ATTRIBUTE_GRANT_ALL') for a in atoms):
        attr_self_m = re.search(
            # P??-FIX: 支持「当作「暗」使用」等带括号的格式（如光与暗之龙王）
            r'(?:这张卡的)?属性(?:也?)(?:变成|变为|当作|也当作|视为)(?:\u300c)?([光暗地水炎风神])(?:\u300d)?(?:属性|使用)|'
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
        elif re.search(r'(?:当作|变成)(?:宣言的)?属性', text):
            atoms.append(AtomEffect(type='ATTRIBUTE_GRANT', base_value=0.4))
    # RACE_GRANT（种族赋予/变更）
    # spec: (这张卡的)?种族(也?)(变成|变为|当作|也当作|视为)([\u4e00-\u9fff]+)族
    #       (this card's )?[Tt]ype (also )?(becomes|is also treated as)
    # RACE_GRANT_ALL: (自己场上|场上)的怪兽(也?)当作([\u4e00-\u9fff]+)族
    if not any(a.type in ('RACE_GRANT', 'RACE_GRANT_ALL') for a in atoms):
        race_self_m = re.search(
            r'(?:这张卡的)?种族(?:也?)(?:变成|变为|当作|也当作|视为)([\u4e00-\u9fff]+)族|'
            r"(?:this card's )?[Tt]ype (?:also )?(?:becomes|is also treated as)",
            text
        )
        if race_self_m:
            atoms.append(AtomEffect(type='RACE_GRANT', base_value=0.4))
        elif re.search(r'(?:自己场上|场上)的怪兽(?:也?)当作([\u4e00-\u9fff]+)族', text):
            atoms.append(AtomEffect(type='RACE_GRANT_ALL', base_value=1.2))
        elif re.search(r'(?:场上|自己场上)[^，。\n]{0,30}(?:变成|变为)([\u4e00-\u9fff]+)族', text):
            atoms.append(AtomEffect(type='RACE_GRANT_ALL', base_value=1.2))
        elif re.search(r'(?:选择|选).{0,10}种族(?:变成|变为)([\u4e00-\u9fff]+)族', text):
            atoms.append(AtomEffect(type='RACE_GRANT', base_value=0.4))
    # ATTRIBUTE_CHANGE — 补充24: 纯属性变更（"变成光属性"等，非"当作/视为"）
    if not any(a.type in ('ATTRIBUTE_CHANGE', 'ATTRIBUTE_GRANT', 'ATTRIBUTE_GRANT_ALL') for a in atoms):
        if re.search(r'(?:变成|变为)([光暗地水炎风神])属性', text) and not re.search(r'(?:也|当作|视为)', text):
            atoms.append(AtomEffect(type='ATTRIBUTE_CHANGE', base_value=0.3))
    # RACE_CHANGE — 补充24: 纯种族变更（"变成战士族"等，非"当作/视为"）
    if not any(a.type in ('RACE_CHANGE', 'RACE_GRANT', 'RACE_GRANT_ALL') for a in atoms):
        if re.search(r'(?:变成|变为)([\u4e00-\u9fff]+)族', text) and not re.search(r'(?:也|当作|视为)', text):
            atoms.append(AtomEffect(type='RACE_CHANGE', base_value=0.3))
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
    # spec: (变成|变为|变更)(守备表示|攻击表示|里侧守备表示|表侧攻击表示|表侧守备表示)
    #       (攻击表示|守备表示)的怪兽(变成|变为)(守备表示|攻击表示)
    #       (全部|所有).*变成(守备表示|攻击表示)
    #       change.*to (Attack|Defense) Position / change.*to face-down Defense Position
    #       (守備表示|攻撃表示)にする / 裏側守備表示にする
    # P??-FIX: 增加「表示形式变更」模式——不含目标位置词的通用变更
    #         「那只对方怪兽的表示形式变更」等句式，原模式因没指定变成什么表示而漏配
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
    # P??-FIX: match both 「放置1个指示物」(counter after place) and
    # 「指示物给这张卡放置」(counter before place) word orders
    if (re.search(r'放置.*?指示物', text) or re.search(r'指示物.*?放置', text)) and not any(a.type == 'COUNTER_PLACE' for a in atoms):
        qty = int(m.group(1)) if (m := re.search(r'(\d+)个', text)) else 1
        atoms.append(AtomEffect(type='COUNTER_PLACE', base_value=0.3, quantity=qty))
    # COUNTER_REMOVE — 上下文感知（对方/双方→正收益，仅自身→负收益）
    # P??-FIX: 魔力枯竭(95451366)「将自己与对方场上存在的所有魔力指示物全部除去」
    # 当文本含「对方」时，指示物去除干扰对方引擎为正收益；无「对方」时为负收益
    if re.search(r'(?:取除.*?指示物|指示物.*?取除|除去.*?指示物|指示物.*?除去)', text):
        _qty_m = re.search(r'(\d+)个', text)
        qty = int(_qty_m.group(1)) if _qty_m else (3 if '全部' in text else 1)
        # 判定对方/双方→正收益（干扰），仅自身→负收益
        _has_opponent = '对方' in text or '对手' in text or '双方' in text or '各自' in text
        _base_val = 0.5 if _has_opponent else -0.3
        atoms.append(AtomEffect(type='COUNTER_REMOVE', base_value=_base_val, quantity=qty))
    # DETACH_XYZ_MATERIAL: 超量素材取除（作为效果动作，非cost）
    # 匹配「超量素材取除」或「N个超量素材取除」等句式。
    # 排除：DESTROY_SUBSTITUTE_DETACH（代替取除，K节处理）和cost模式（把...取除，cost_extractor处理）
    if re.search(r'超量素材.{0,20}取除', text) and 'DETACH_XYZ_MATERIAL' not in {a.type for a in atoms}:
        if not re.search(r'(?:代替).{0,10}取除', text):
            _m_qty = re.search(r'(?:最多)?(\d+)个(?:超量|XYZ|エクシーズ)素材|(?:超量|XYZ|エクシーズ)素材(?:最多)?(\d+)个', text)
            _qty = int(_m_qty.group(1) or _m_qty.group(2)) if _m_qty else 1
            atoms.append(AtomEffect(type='DETACH_XYZ_MATERIAL', base_value=1.2, quantity=_qty,
                                    data_source_layer='L0_TEXT_EXTRACTABLE'))
    # BOUNCE简化措辞
    if not any(a.type in ('BOUNCE', 'BOUNCE_MASS') for a in atoms):
        if re.search(r'(?:那只|那些|这些|那张|对方).{0,15}(?:回到|返回|弹回).{0,8}手卡', text):
            atoms.append(AtomEffect(type='BOUNCE', base_value=1.3, target_owner=TargetOwner.OPPONENT))
        # P??-FIX: Handle bounce after anaphoric resolver removes "那只/那些/这些" prefix.
        # e.g. "那只怪兽回到持有者手卡" → after removal: "回到持有者手卡"
        # The anaphoric resolver strips the pronoun but the bounce action remains.
        # 仅当未匹配常规用法的"从墓地回到持有者手卡"（RECOVER）时触发。
        elif re.search(r'回到持有者手卡', text) \
             and not re.search(r'(?:从墓地|从除外).{0,30}回到持有者手卡', text) \
             and not re.search(r'(?:装备卡|当作装备|装备魔法).{0,20}回到持有者手卡', text):
            atoms.append(AtomEffect(type='BOUNCE', base_value=1.3, target_owner=TargetOwner.OPPONENT))
        # P??-FIX: 照应词解析器移除"那张卡"等前缀后弹回补完
        # 当照应词解析器移除"那只/那些/这张/那张"等前缀后，"回到手卡"的BOUNCE模式无法匹配
        # 使用 _original_text 恢复前缀检测，类似 P65-FIX ATTACK_LOCK_TARGET 补完模式
        elif _anaphoric_pos >= 0 \
             and re.search(r'回到手卡', text) \
             and re.search(r'(?:那只|那些|这些|那张|对方).{0,15}(?:回到|返回|弹回).{0,8}手卡', _original_text):
            atoms.append(AtomEffect(type='BOUNCE', base_value=1.3, target_owner=TargetOwner.OPPONENT))
        # P??-FIX: Generic field bounce — "场上最多N张卡回到手卡" pattern
        # where "回到手卡" refers to returning field cards to hand without
        # explicit "对象/那些/对方" prefix. Exclude texts with "这张卡" to
        # avoid conflating with self-return (SELF_RETURN_TO_HAND).
        elif re.search(r'场上[^。，\n]{0,30}(?:回到|返回|弹回).{0,8}手卡', text) \
             and '这张卡' not in text:
            atoms.append(AtomEffect(type='BOUNCE', base_value=1.3, target_owner=TargetOwner.OPPONENT))
    # LP_DAMAGE无具体数值
    if re.search(r'(?:给与|受到).*?(?:伤害|效果伤害)', text) and not any(
        a.type in ('LP_DAMAGE', 'LP_DAMAGE_EQUAL_TO_ATK') for a in atoms):
        m = re.search(r'(\d+)', text)
        if m:
            damage = int(m.group(1))
            # P52-FIX-2: LP_DAMAGE按damage_amount分段——分段缩放由icp.py统一处理
            # 此处仅设置catalog基准值0.5 + 伤害量，避免与icp.py双重应用
            atoms.append(AtomEffect(type='LP_DAMAGE', base_value=0.5, quantity=damage))
        else:
            atoms.append(AtomEffect(type='LP_DAMAGE', base_value=0.8))
    # LP_RECOVER双向语序
    if (re.search(r'回复.*?基本分', text) or re.search(r'基本分.*?回复', text)) and \
       not any(a.type == 'LP_RECOVER' for a in atoms):
        atoms.append(AtomEffect(type='LP_RECOVER', base_value=0.3))
    # PIERCING_DAMAGE
    # P??-FIX: 增加逆序模式——「攻击力超过那个守备力，给与」
    # 如「狮头短吻鳄」：若攻击力超过那个守备力，给与对方基本分那个数值的战斗伤害
    if (re.search(r'贯穿', text) or
        re.search(r'(?:守备力|守备|防御).{0,10}(?:超过|大于|高于).{0,10}(?:给与|给予)', text) or
        re.search(r'(?:攻击力|ATK).{0,10}(?:超过|大于|高于).{0,10}(?:守备力|守备|防御).{0,30}(?:给与|给予)', text)) and \
       not any(a.type == 'PIERCING_DAMAGE' for a in atoms):
        atoms.append(AtomEffect(type='PIERCING_DAMAGE', base_value=0.5))
    # DIRECT_ATTACK
    # P??-FIX: 否定词前置检测——「不能直接攻击」语境不匹配为正面效果
    if (re.search(r'可以直接攻击', text) or 
        (not re.search(r'不能.{0,20}直接攻击', text) and re.search(r'直接攻击(?:对方)?(?:玩家)?', text))) and \
       not any(a.type == 'DIRECT_ATTACK' for a in atoms):
        atoms.append(AtomEffect(type='DIRECT_ATTACK', base_value=1.0))
    # MULTI_ATTACK
    if (re.search(r'(?:向|对).{0,5}(?:怪兽|对方).{0,5}(?:攻击|次).{0,5}(?:2|两|3|三|多)', text) or
        re.search(r'(?:可以|进行|能|作).{0,10}(?:[2-9]|两|多)\d?(?:次|回).{0,5}攻击', text) or
        re.search(r'(?:最多|可以|进行|能).{0,10}(?:[2-9]|两|多)\d?(?:次|回).{0,20}(?:攻击|战斗阶段)', text) or
        re.search(r'(?:可以|能|进行).{0,30}(?:同样|相同).{0,15}(?:数量|数目).{0,15}攻击', text) or
        re.search(r'(?:最多|可以|有).{0,30}(?:那个|此|这).{0,5}(?:数量|数目).{0,15}(?:攻击|次)', text) or
        re.search(r'(?:战斗阶段|攻击).{0,20}(?:进行|能|变成).{0,10}(?:[2-9]|两|多)\d?(?:次|回)', text) or
        re.search(r'(?:可以|能).{0,30}各.{0,10}(?:作|进行).{0,10}\d次.{0,5}攻击', text) or
        # PXX-FIX: "追加...数量...攻击/次" pattern — additional attacks equal to a variable quantity
        # e.g. "在通常攻击之上追加、装备卡数量的攻击次数" (card 84430950 重装武者-弁庆)
        re.search(r'(?:追加|追加的).{0,60}(?:数量|数目).{0,20}(?:攻击次数|攻击|次)', text) or
        # P??-FIX: "再N次可以[继续]攻击" pattern — additional attack(s) after an initial attack
        # e.g. "那只攻击怪兽只再1次可以继续攻击" (card 91434208 白之轮回)
        re.search(r'再.{0,5}(?:\d+|[一二两三四五六七八九十百])(?:次|回|度).{0,20}(?:可以|能).{0,15}(?:继续攻击|攻击)', text) or
        # P??-FIX: "可以继续攻击" pattern — continue attacking (no explicit count, implies 1 more attack)
        # e.g. "这张卡可以继续攻击" (card 95735217 古代的机械巨人-究极重击)
        re.search(r'(?:可以|能).{0,10}(?:继续).{0,10}攻击', text) or
        # P??-FIX: "在通常攻击外加上...最多有...数量的攻击" pattern — additional attacks in battle phase
        # e.g. card 95697223 龙之斗志: "在同1次的战斗阶段中在通常攻击外加上可以作出最多有对方场上的这个回合特殊召唤的怪兽数量的攻击"
        re.search(r'(?:通常攻击外|通常攻击之外).{0,30}(?:追加|加上).{0,50}(?:最多).{0,50}(?:数量|数目).{0,30}(?:攻击|次)', text)) and \
       not any(a.type == 'MULTI_ATTACK' for a in atoms):
        # P??-FIX: "同样数目" pattern → attacks equal to number of monsters on field
        # Typical field size is 3, so set quantity=3 for this variable-count multi-attack
        if re.search(r'(?:同样|相同).{0,15}(?:数量|数目)', text):
            atoms.append(AtomEffect(type='MULTI_ATTACK', base_value=1.5, quantity=3.0))
        elif re.search(r'(?:那个|此|这).{0,5}(?:数量|数目)', text):
            # P??-FIX: "那个数量" pattern → attacks equal to number of Xyz materials/counters
            # Typical Xyz material count is 2, so set quantity=2 for this variable-count multi-attack
            atoms.append(AtomEffect(type='MULTI_ATTACK', base_value=1.5, quantity=2.0))
        elif re.search(r'各.{0,10}(?:作|进行).{0,10}\d次.{0,5}攻击', text):
            # P??-FIX: "各作N次攻击" pattern → attacks each opponent monster N times
            # Typical opponent field has 3 monsters, so set quantity=3
            atoms.append(AtomEffect(type='MULTI_ATTACK', base_value=1.5, quantity=3.0))
        # PXX-FIX: "追加...数量" pattern — variable count (e.g. equal to number of equipped cards)
        # Expected average is ~2 (similar to Xyz material count)
        elif re.search(r'(?:追加|追加的).{0,60}(?:数量|数目)', text):
            atoms.append(AtomEffect(type='MULTI_ATTACK', base_value=1.5, quantity=2.0))
        # P??-FIX: "通常攻击外...数量" pattern — variable attacks (e.g. equal to opponent's special summoned monsters)
        # e.g. card 95697223 龙之斗志: "...在通常攻击外加上可以作出最多有对方场上的这个回合特殊召唤的怪兽数量的攻击"
        # Expected average is ~3 (opponent typically special summons 2-3 monsters per turn)
        elif re.search(r'通常攻击外.{0,80}(?:数量|数目)', text):
            atoms.append(AtomEffect(type='MULTI_ATTACK', base_value=1.5, quantity=3.0))
        else:
            atoms.append(AtomEffect(type='MULTI_ATTACK', base_value=1.5))
    # ATTACK_WHILE_DEFENSE: 可以用表侧守备表示的状态作出攻击
    if not any(a.type == 'ATTACK_WHILE_DEFENSE' for a in atoms):
        if re.search(r'可以用.{0,20}(?:守备表示).{0,10}(?:作出攻击|攻击)', text):
            atoms.append(AtomEffect(type='ATTACK_WHILE_DEFENSE', base_value=0.8))
    # DEF_AS_ATK: 守备力当作攻击力使用进行伤害计算
    if not any(a.type == 'DEF_AS_ATK' for a in atoms):
        if re.search(r'守备力当作攻击力使用', text):
            atoms.append(AtomEffect(type='DEF_AS_ATK', base_value=0.7))
    # EFFECT_COPY: 效果复制——得到和对象怪兽的原本的卡名·效果相同的卡名·效果
    # 常见句式："得到和那只怪兽的原本的卡名·效果相同的卡名·效果"
    # 或 "这张卡的效果变成和那只怪兽的原本效果相同"
    if not any(a.type == 'EFFECT_COPY' for a in atoms):
        _copy_pat = re.search(
            r'(?:得到[^。]*?相同的卡名[·・]效果|'
            r'效果[^。]*?变成[^。]*?相同的[^。]*?效果|'
            r'卡名[^。]*?效果[^。]*?变成[^。]*?相同|'
            r'效果[^。]*?变成[^。]*?效果相同|'
            r'得到相同效果)',
            text
        )
        if _copy_pat:
            atoms.append(AtomEffect(type='EFFECT_COPY', base_value=2.5,
                                    data_source_layer='L0_TEXT_EXTRACTABLE'))

    # EFFECT_APPLY: 适用另一张卡的效果——发动的效果适用
    # 常见句式："那只怪兽的反转的场合发动的效果适用"（影依翻转效果委托）
    # 与EFFECT_COPY的区别：EFFECT_COPY永久获得卡名+效果，
    # EFFECT_APPLY仅单次适用另一张卡的效果
    if not any(a.type in ('EFFECT_COPY', 'EFFECT_APPLY') for a in atoms):
        if re.search(r'发动的效果适用', text):
            atoms.append(AtomEffect(type='EFFECT_APPLY', base_value=1.8,
                                    data_source_layer='L0_TEXT_EXTRACTABLE'))

    # TURN_COUNT_ADVANCE: 回合计算前进（如「1张卡的回合计算前进1回合」）
    _turn_m = re.search(r'(\d+)张卡的回合计算前进(\d+)回合', text)
    if _turn_m:
        qty = int(_turn_m.group(1))
        turns = int(_turn_m.group(2))
        atoms.append(AtomEffect(type='TURN_COUNT_ADVANCE', base_value=1.0,
                                quantity=qty, data_source_layer='L0_TEXT_EXTRACTABLE'))

    # TURN_SKIP_OPPONENT: 跳过对方回合
    # 匹配中文模式如「下次的对方回合跳过」「跳过对方回合」「对方回合跳过」「跳过对手回合」
    if not any(a.type == 'TURN_SKIP_OPPONENT' for a in atoms):
        if re.search(r'(?:跳过|跳過).{0,20}(?:对方|對手|对手).{0,10}(?:回合|ターン)', text) or \
           re.search(r'(?:对方|對手|对手).{0,10}(?:回合|ターン).{0,5}(?:跳过|跳過)', text) or \
           re.search(r'(?:把|将)回合(?:跳过|跳過|跳到|跳转).{0,60}(?:战斗阶段|バトルフェイズ)', text):
            atoms.append(AtomEffect(type='TURN_SKIP_OPPONENT', base_value=5.0,
                                    data_source_layer='L0_TEXT_EXTRACTABLE'))

    # BATTLE_PHASE_SKIP_SELF: 跳过自己回合的战斗阶段（自肃/弱点）
    # 匹配中文模式如「自己的战斗阶段跳过」「下次的自己回合的战斗阶段跳过」「跳过战斗阶段」
    if not any(a.type == 'BATTLE_PHASE_SKIP_SELF' for a in atoms):
        if re.search(r'(?:跳过|跳過).{0,20}(?:自己(?:回合)?)?.{0,5}(?:战斗阶段|バトルフェイズ)', text) or \
           re.search(r'(?:自己(?:回合)?).{0,10}(?:战斗阶段|バトルフェイズ).{0,5}(?:跳过|跳過)', text):
            atoms.append(AtomEffect(type='BATTLE_PHASE_SKIP_SELF', base_value=-1.5,
                                    data_source_layer='L0_TEXT_EXTRACTABLE'))

    # BATTLE_PHASE_LOCK_OPPONENT: 封锁对方本回合的战斗阶段（对方不能进行战斗阶段）
    # 匹配中文模式如「对方本回合不能进行战斗阶段」「对方不能进行战斗阶段」
    if not any(a.type == 'BATTLE_PHASE_LOCK_OPPONENT' for a in atoms):
        if re.search(r'(?:对方|對手|对手).{0,30}不能.{0,20}(?:战斗阶段|バトルフェイズ)', text) or \
           re.search(r'(?:对方|對手|对手).{0,30}(?:战斗阶段|バトルフェイズ).{0,20}不能', text):
            atoms.append(AtomEffect(type='BATTLE_PHASE_LOCK_OPPONENT', base_value=2.5,
                                    data_source_layer='L0_TEXT_EXTRACTABLE'))

    # LOCK_SKIP_MAIN_PHASE_1/_2: 跳过对方主要阶段
    # 匹配中文模式如「跳过对方的主要阶段1」「对方回合的主要阶段跳过」
    # 如：下次的对方回合的主要阶段1跳过 → LOCK_SKIP_MAIN_PHASE_1
    if not any(a.type in ('LOCK_SKIP_MAIN_PHASE_1', 'LOCK_SKIP_MAIN_PHASE_2') for a in atoms):
        _main_phase_skip = re.search(
            r'(?:对方|對手|对手).{0,30}(?:主要阶段)(\d?).{0,30}(?:跳过|跳過)', text
        )
        if not _main_phase_skip:
            _main_phase_skip = re.search(
                r'(?:跳过|跳過).{0,30}(?:对方|對手|对手).{0,30}(?:主要阶段)(\d?)', text
            )
        if _main_phase_skip:
            _phase_num = _main_phase_skip.group(1)
            if _phase_num == '2':
                atoms.append(AtomEffect(type='LOCK_SKIP_MAIN_PHASE_2', base_value=2.5,
                                        data_source_layer='L0_TEXT_EXTRACTABLE'))
            else:
                atoms.append(AtomEffect(type='LOCK_SKIP_MAIN_PHASE_1', base_value=2.5,
                                        data_source_layer='L0_TEXT_EXTRACTABLE'))

    # SKIP_TO_END_PHASE: 变成这个回合的结束阶段（跳过剩余阶段直接进入结束阶段）
    # 匹配「变成这个回合的结束阶段」「结束阶段跳转」「回合变成结束阶段」等模式
    if not any(a.type == 'SKIP_TO_END_PHASE' for a in atoms):
        if re.search(r'变成[^。，\n]{0,20}(?:这个回合)?的?结束阶段', text):
            atoms.append(AtomEffect(type='SKIP_TO_END_PHASE', base_value=2.5,
                                    data_source_layer='L0_TEXT_EXTRACTABLE'))

    # PXX-FIX: 从额外卡组选怪兽作为解放（提供额外卡组资源供解放之用）
    # 匹配「从额外卡组选...为...发动...解放」句式
    # 如卡91002901「决斗进化-爆裂区域」③：从额外卡组选自己要为「爆裂模式」发动而解放的同调怪兽
    if not any(a.type in ('MATERIAL_ROLE_FLEX', 'SS_FROM_EXTRA_DECK') for a in atoms):
        if re.search(r'从额外卡组选[^。，\n]*?为[^。，\n]*?发动[^。，\n]*?解放', text):
            atoms.append(AtomEffect(type='MATERIAL_ROLE_FLEX', base_value=1.3,
                                     source_locations={'EXTRA_DECK'},
                                     data_source_layer='L0_TEXT_EXTRACTABLE'))


def _extract_place(atoms: list[AtomEffect], text: str, card: Card):
    """提取 PLACE_CARD_TO_FIELD 原子效果

    将魔法/陷阱卡从手卡/卡组/墓地直接放置到魔法与陷阱区域（表侧表示或里侧盖放）。
    区别于 SEARCH（加入手卡）和 SPECIAL_SUMMON（怪兽上场）以及 ACTIVATE（发动）。
    """
    scopes = extract_scope(text, card)

    # 判断放置方向（face-up/face-down）
    placement_face_down = None
    if '表侧表示放置' in text:
        placement_face_down = False  # face-up
    elif '盖放' in text or '里侧表示' in text:
        placement_face_down = True   # face-down
    # 未明确指定时，placement_face_down 保持 None，后续 ICP 默认 ×0.90

    # 判断来源并按优先级选择子类型
    from_hand = '从手卡' in text or '手卡' in text
    from_deck = '从卡组' in text or '卡组' in text
    from_gy = '从墓地' in text or '墓地' in text

    # 记录来源用于 PLACE_FROM_DECK_GY / PLACE_FROM_HAND_DECK_GY 概率加权
    sources = []
    if from_deck:
        sources.append('DECK')
    if from_gy:
        sources.append('GY')
    if from_hand:
        sources.append('HAND')

    if not sources:
        # 未明确指定来源，保守使用 PLACE_FROM_HAND
        atoms.append(AtomEffect(type='PLACE_FROM_HAND', base_value=1.5, scopes_groups=scopes,
                                placement_face_down=placement_face_down))
    elif len(sources) == 1:
        src = sources[0]
        if src == 'DECK':
            atoms.append(AtomEffect(type='PLACE_FROM_DECK', base_value=2.2, source_locations={'DECK'},
                                    scopes_groups=scopes, placement_face_down=placement_face_down))
        elif src == 'GY':
            atoms.append(AtomEffect(type='PLACE_FROM_GY', base_value=2.0, source_locations={'GY'},
                                    scopes_groups=scopes, placement_face_down=placement_face_down))
        else:  # HAND
            atoms.append(AtomEffect(type='PLACE_FROM_HAND', base_value=1.5, source_locations={'HAND'},
                                    scopes_groups=scopes, placement_face_down=placement_face_down))
    else:
        # 复合来源：使用概率加权和
        source_set = set(sources)
        if source_set == {'DECK', 'GY'}:
            atoms.append(AtomEffect(type='PLACE_FROM_DECK_GY', base_value=2.0,
                                    source_locations=source_set,
                                    scopes_groups=scopes, placement_face_down=placement_face_down))
        elif source_set == {'HAND', 'DECK', 'GY'}:
            # P60: 三来源加权 — HAND=0.25, DECK=0.40, GY=0.35（spec §3.2.1 PLACE_FROM_HAND_DECK_GY）
            atoms.append(AtomEffect(type='PLACE_FROM_HAND_DECK_GY', base_value=1.9,
                                    source_locations=source_set,
                                    source_probabilities={'HAND': 0.25, 'DECK': 0.40, 'GY': 0.35},
                                    scopes_groups=scopes, placement_face_down=placement_face_down))
        else:
            # HAND+DECK 或 HAND+GY 等二元但不属于标准模板的组合，使用加权平均
            weights = {'DECK': 1.6, 'GY': 1.5, 'HAND': 0.8}
            weighted = sum(weights[s] for s in sources) / len(sources)
            norm_val = 1.5 * (weighted / 1.3)  # 以 PLACE_FROM_HAND 为基准缩放
            atoms.append(AtomEffect(type='PLACE_FROM_HAND_DECK_GY', base_value=round(norm_val, 2),
                                    source_locations=source_set,
                                    scopes_groups=scopes, placement_face_down=placement_face_down))


def _extract_ss(atoms: list[AtomEffect], text: str, card: Card, condition_text: str = ""):
    """完整特殊召唤子类型区分"""
    # P88-FIX-2: Skip SS extraction when '特殊召唤' appears ONLY in trigger-condition context
    # (e.g. "对方把怪兽特殊召唤时", "特殊召唤的场合", "对手が特殊召唤した場合")
    # These describe events involving OTHER monsters, not this card's action.
    # Check: if the text also contains a clear SS action (从+source or 这张卡+SS), don't skip
    _has_active_ss = bool(re.search(r'(?:从.{0,20}(?:卡组|手卡|墓地|除外|额外卡组).{0,40}|以.{0,20}?墓地.{0,40}|自己的.{0,20}(?:手卡|墓地|除外|卡组|额外卡组).{0,40})特殊召唤', text))
    if not _has_active_ss:
        # P88-FIX-2 extended: before skipping, check if the effect part (after "才能发动")
        # contains a formal summon keyword (融合召唤/同调召唤/超量召唤/链接召唤/连接召唤/仪式召唤).
        # If so, the text has an actual summon action even though '特殊召唤' only appears
        # in the trigger-condition context. Don't skip.
        _after_activation = text.split('才能发动', 1)[1] if '才能发动' in text else ''
        _has_formal_summon = bool(re.search(
            r'融合召唤|同调召唤|超量召唤|链接召唤|连接召唤|仪式召唤', _after_activation
        ))
        if not _has_formal_summon:
            # P??-FIX: Before skipping, check if the effect part (after "才能发动") contains
            # "特殊召唤" as an actual SS action (not just in trigger-only context).
            # Example: "昆虫族·植物族同调怪兽特殊召唤的场合才能发动。这张卡特殊召唤。"
            # where "特殊召唤" appears in BOTH trigger AND action context.
            _has_ss_action_in_effect = False
            if _after_activation and '特殊召唤' in _after_activation:
                # Check if "特殊召唤" in the effect part appears only in trigger-like suffixes
                if not re.search(
                    r'特殊召唤(?:·反转(?:召唤)?)?(?:成功)?(?:的)?(?:时|時|した|する|の?场合|場合|之际|际|の?際)',
                    _after_activation
                ):
                    # Effect part has "特殊召唤" NOT followed by trigger suffix → actual SS action
                    _has_ss_action_in_effect = True
            if not _has_ss_action_in_effect:
                if re.search(r'(?:对方|对手).{0,40}特殊召唤(?:·反转(?:召唤)?)?(?:成功)?(?:的)?(?:时|時|した|する|の?场合|場合|之际|际|の?際|发动)', text):
                    return
                if re.search(r'(?:召唤(?:·反转召唤)?·特殊召唤(?:·反转(?:召唤)?)?(?:成功)?(?:的)?(?:时|時|した|する|の?场合|場合|之际|际|の?際|发动)|特殊召唤(?:·反转(?:召唤)?)?(?:成功)?(?:的)?(?:时|時|した|する|の?场合|場合|之际|际|の?際|发动))', text):
                    return
    scopes = extract_scope(text, card)

    # 正规召唤（优先级最高）——仅当关键词在效果动作语境（非触发条件）中才匹配
    # 使用 EXTRA_DECK_FORMAL 乘数（1.2），区别于 SS_FROM_EXTRA_DECK 的 EXTRA_DECK（1.6）
    # 排除触发条件语境：如果关键词紧接"成功时"/"時"/"する"/"の场合"等触发标记，则为触发条件而非自身动作
    def _is_trigger_context_only(text, keyword):
        """检查关键词是否仅出现在触发条件语境中（非卡片自身执行该动作）"""
        # 如果关键词后紧跟触发标记，则是触发条件描述
        for m in re.finditer(keyword, text):
            after = text[m.end():m.end()+10]
            if re.match(r'成功时|成功の?時|成功した|する|の?场合|の?場合|の?際|した', after):
                return True
        return False
    if '融合召唤' in text and '无视召唤条件' not in text and not _is_trigger_context_only(text, '融合召唤'):
        atoms.append(AtomEffect(type="FUSION_SUMMON", base_value=1.8, source_locations={"EXTRA_DECK_FORMAL"}, scopes_groups=scopes))
    elif '同调召唤' in text and '无视召唤条件' not in text and not _is_trigger_context_only(text, '同调召唤'):
        atoms.append(AtomEffect(type="SYNCHRO_SUMMON", base_value=1.8, source_locations={"EXTRA_DECK_FORMAL"}, scopes_groups=scopes))
    elif '超量召唤' in text and '无视召唤条件' not in text and not _is_trigger_context_only(text, '超量召唤'):
        atoms.append(AtomEffect(type="XYZ_SUMMON", base_value=2.0, source_locations={"EXTRA_DECK_FORMAL"}, scopes_groups=scopes))
    elif re.search(r'(?:链接召唤|连接召唤)', text) and '无视召唤条件' not in text and not _is_trigger_context_only(text, '链接召唤') and not _is_trigger_context_only(text, '连接召唤'):
        atoms.append(AtomEffect(type="LINK_SUMMON", base_value=1.8, source_locations={"EXTRA_DECK_FORMAL"}, scopes_groups=scopes))
    elif '仪式召唤' in text and '无视召唤条件' not in text and not _is_trigger_context_only(text, '仪式召唤'):
        if '无需' in text and '仪式魔法' in text:
            # P45: SS_RITUAL_FROM_HAND_NO_SPELL 优先检测——自身充当仪式魔法（如巳剑之勾玉bullet2）
            # 必须放在「从手卡」检测之前，否则 NO_SPELL 分支因先匹配「从手卡」而不可达
            atoms.append(AtomEffect(type="SS_RITUAL_FROM_HAND_NO_SPELL", base_value=2.0, source_locations={"HAND"}, source_multiplier_bonus=1.10, scopes_groups=scopes))
        elif '从手卡' in text or re.search(r'(?:这张卡|此卡).{0,10}(?:仪式|仪式召唤)', text):
            atoms.append(AtomEffect(type="SS_RITUAL_FROM_HAND", base_value=1.8, source_locations={"HAND"}, scopes_groups=scopes))
        elif '从卡组' in text:
            atoms.append(AtomEffect(type="SS_RITUAL_FROM_DECK", base_value=2.2, source_locations={"DECK"}, scopes_groups=scopes))
        else:
            atoms.append(AtomEffect(type="SS_RITUAL_FROM_HAND", base_value=1.8, source_locations={"HAND"}, scopes_groups=scopes))
    # 灵摆召唤 — P??-FIX: 灵摆召唤检测（如「幸福的多重奏」的追加灵摆召唤子弹）
    elif '灵摆召唤' in text and '无视召唤条件' not in text and not _is_trigger_context_only(text, '灵摆召唤'):
        atoms.append(AtomEffect(type="PENDULUM_SUMMON", base_value=1.5, source_locations={"HAND", "EXTRA_DECK"}, scopes_groups=scopes))
    # 上级召唤（Tribute Summon）— 从手卡上级召唤自身
    elif '上级召唤' in text and '无视召唤条件' not in text and not _is_trigger_context_only(text, '上级召唤'):
        atoms.append(AtomEffect(type='SS_SELF_FROM_HAND', base_value=0.8,
                                source_locations={'HAND'}, scopes_groups=scopes))
    # 无视召唤条件 + 召唤关键词 → 视为普通 SS_FROM_EXTRA_DECK + RIDER_IGNORE_SUMMON_COND
    elif '无视召唤条件' in text and \
         any(kw in text for kw in ['融合召唤', '同调召唤', '超量召唤', '链接召唤', '连接召唤', '仪式召唤', '灵摆召唤']):
        rider = Rider.RIDER_IGNORE_SUMMON_COND
        atoms.append(AtomEffect(type="SS_FROM_EXTRA_DECK", base_value=2.2,
                                source_locations={"EXTRA_DECK"}, scopes_groups=scopes, rider=rider))
    # 非正规召唤 — 复合来源检测（手卡·卡组·墓地等用·分隔的组合，如"从自己的手卡·卡组·墓地"）
    # 注意：当文本已含正规召唤关键词（融合召唤/同调召唤/超量召唤/链接召唤/连接召唤/仪式召唤）时，
    # 跳过此检测——该文本中的"自己的手卡·...特殊召唤"描述的是融合/同调素材而非独立特召来源，
    # 否则会创建与正规召唤原子（如FUSION_SUMMON）重复的SS_FROM_HAND原子（见卡8778267 渗透融合）。
    _combined_source_handled = False
    _has_formal_summon_in_text = bool(re.search(r'融合召唤|同调召唤|超量召唤|链接召唤|连接召唤|仪式召唤|灵摆召唤', text))
    if not _has_formal_summon_in_text:
        _combined_ss = re.search(r'(?:从|自己的).{0,20}(?:手卡|卡组|墓地|除外)[·・].{0,40}特殊召唤', text)
    else:
        _combined_ss = None
    if _combined_ss:
        matched_region = text[_combined_ss.start():_combined_ss.end()]
        source_locs = set()
        if '手卡' in matched_region:
            source_locs.add('HAND')
        if '卡组' in matched_region:
            source_locs.add('DECK')
        if '墓地' in matched_region:
            source_locs.add('GY')
        if '除外' in matched_region:
            source_locs.add('BANISH')
        if source_locs:
            rider = Rider.RIDER_IGNORE_SUMMON_COND if '无视召唤条件' in text else None
            atoms.append(AtomEffect(type="SS_FROM_HAND", base_value=1.0, source_locations=source_locs, scopes_groups=scopes, rider=rider))
            _combined_source_handled = True

    # 非正规召唤 — 按来源区分（使用 if 而非 elif，支持同文本内多来源特召）
    # 仅在复合来源未处理时执行个体来源检测，避免重复计数
    if not _combined_source_handled:
        if re.search(r'从(?:自己)?卡组.{0,40}特殊召唤', text):
            rider = Rider.RIDER_IGNORE_SUMMON_COND if '无视召唤条件' in text else None
            atoms.append(AtomEffect(type="SS_FROM_DECK", base_value=2.5, source_locations={"DECK"}, scopes_groups=scopes, rider=rider))
    if not _combined_source_handled:
        if re.search(r'(?:从(?:自己|对方)?|以.{0,20}?|选择(?:自己|对方)?)墓地.{0,40}特殊召唤', text):
            rider = Rider.RIDER_IGNORE_SUMMON_COND if '无视召唤条件' in text else None
            atoms.append(AtomEffect(type="SS_FROM_GY", base_value=2.0, source_locations={"GY"}, scopes_groups=scopes, rider=rider))
    if not _combined_source_handled:
        if '在自己场上特殊召唤' in text and ('墓地' in text or '墓' in text):
            rider = Rider.RIDER_IGNORE_SUMMON_COND if '无视召唤条件' in text else None
            atoms.append(AtomEffect(type="SS_FROM_GY", base_value=2.0, source_locations={"GY"}, scopes_groups=scopes, rider=rider))
    if not _combined_source_handled:
        if re.search(r'从除外(?:状态)?.{0,40}特殊召唤', text):
            rider = Rider.RIDER_IGNORE_SUMMON_COND if '无视召唤条件' in text else None
            atoms.append(AtomEffect(type="SS_FROM_BANISH", base_value=1.8, source_locations={"BANISH"}, scopes_groups=scopes, rider=rider))
    if not _combined_source_handled:
        if re.search(r'从额外卡组.{0,40}特殊召唤', text):
            rider = Rider.RIDER_IGNORE_SUMMON_COND if '无视召唤条件' in text else None
            atoms.append(AtomEffect(type="SS_FROM_EXTRA_DECK", base_value=2.2, source_locations={"EXTRA_DECK"}, scopes_groups=scopes, rider=rider))
    if not _combined_source_handled:
        if re.search(r'从手卡.{0,40}特殊召唤', text) and not re.search(r'(?:这张卡|此卡).{0,5}从手卡', text):
            rider = Rider.RIDER_IGNORE_SUMMON_COND if '无视召唤条件' in text else None
            # 检查是否同时从手卡·卡组特殊召唤（如"从手卡·卡组特殊召唤"）
            source_locs = {"HAND"}
            if re.search(r'从手卡[·・]卡组', text):
                source_locs.add("DECK")
            atoms.append(AtomEffect(type="SS_FROM_HAND", base_value=1.0, source_locations=source_locs, scopes_groups=scopes, rider=rider))
    # P??-FIX: 隐式GY来源——通过"以...墓地...为对象"目标从句推断
    # 如"以自己墓地的「怪兽」为对象才能发动。那只怪兽特殊召唤"
    # 这种句式没有"从墓地"与"特殊召唤"直接相邻，需要跨句推断来源为GY
    # P??-FIX: 当"才能发动"将"以...墓地为对象"切分到condition_text中时，
    # 同样检查condition_text以正确推断来源（卡79875526 附属电子翼）
    if not _combined_source_handled and not any(a.type.startswith('SS_') for a in atoms):
        if '特殊召唤' in text:
            _ss_ctx = (condition_text + ' ' + text) if condition_text else text
            if re.search(r'以.{0,40}墓地.{0,50}为对象.{0,70}特殊召唤', _ss_ctx):
                rider = Rider.RIDER_IGNORE_SUMMON_COND if '无视召唤条件' in text else None
                atoms.append(AtomEffect(type="SS_FROM_GY", base_value=2.0, source_locations={"GY"}, scopes_groups=scopes, rider=rider))
    # P??-FIX: 隐式GY来源(逆向)——通过"从...墓地...以...为对象...特殊召唤"结构推断
    # 如"从自己墓地的怪兽以及除外的自己怪兽之中以1只机械族·岩石族的不能通常召唤的怪兽为对象才能发动。那只怪兽特殊召唤"
    # 这种句式中"墓地"出现在"以"之前（"从...墓地"作状语，而非"以...墓地"），
    # 且"除外"也可能是来源之一，故source_locations同时包含GY和BANISH
    if not _combined_source_handled and not any(a.type.startswith('SS_') for a in atoms):
        if '特殊召唤' in text:
            _ss_ctx = (condition_text + ' ' + text) if condition_text else text
            if re.search(r'从(?:自己)?墓地.{0,80}以.{0,60}为对象.{0,80}特殊召唤', _ss_ctx):
                rider = Rider.RIDER_IGNORE_SUMMON_COND if '无视召唤条件' in text else None
                _ss_sources = {"GY"}
                if '除外' in _ss_ctx:
                    _ss_sources.add("BANISH")
                atoms.append(AtomEffect(type="SS_FROM_GY", base_value=2.0, source_locations=_ss_sources, scopes_groups=scopes, rider=rider))
    # P??-FIX: 隐式Pendulum Zone来源——通过"以...灵摆区域...为对象"目标从句推断
    # 如"以自己的灵摆区域1张「威风妖怪」卡为对象才能发动。那张卡特殊召唤"
    # 这种句式没有"从灵摆区域"与"特殊召唤"直接相邻，需要跨句推断来源为FIELD
    # P??-FIX: 同样检查condition_text（对称修复）
    if not _combined_source_handled and not any(a.type.startswith('SS_') for a in atoms):
        if '特殊召唤' in text:
            _ss_ctx = (condition_text + ' ' + text) if condition_text else text
            if re.search(r'以.{0,40}灵摆区域.{0,50}为对象.{0,70}特殊召唤', _ss_ctx):
                rider = Rider.RIDER_IGNORE_SUMMON_COND if '无视召唤条件' in text else None
                atoms.append(AtomEffect(type="SS_FROM_GY", base_value=1.1, source_locations={"FIELD"}, scopes_groups=scopes, rider=rider))
    # P??-FIX: 隐式魔法与陷阱区域来源——通过"以...魔法与陷阱区域...为对象"目标从句推断
    # 如"以自己的魔法与陷阱区域1张「宝玉兽」怪兽卡为对象才能发动。那张卡特殊召唤"
    # 这种句式没有"从魔法与陷阱区域"与"特殊召唤"直接相邻，需要跨句推断来源为FIELD
    # P??-FIX: 同样检查condition_text（对称修复）
    if not _combined_source_handled and not any(a.type.startswith('SS_') for a in atoms):
        if '特殊召唤' in text:
            _ss_ctx = (condition_text + ' ' + text) if condition_text else text
            if re.search(r'以.{0,40}(?:魔法与陷阱区域|魔陷区域|魔法＆陷阱区域|魔法&陷阱区域).{0,50}为对象.{0,70}特殊召唤', _ss_ctx):
                rider = Rider.RIDER_IGNORE_SUMMON_COND if '无视召唤条件' in text else None
                atoms.append(AtomEffect(type="SS_FROM_GY", base_value=1.1, source_locations={"FIELD"}, scopes_groups=scopes, rider=rider))
    # P??-FIX: 隐式GY来源——通过"选...怪兽特殊召唤"结构推断（无"以...为对象"从句）
    # 如「选那1只怪兽特殊召唤」——照应词指代前文离开场的怪兽
    # 这种句式没有"以...墓地为对象"从句，仅依靠前文语境推断来源为GY
    # 当condition_text含"从场上离开"时，默认为墓地
    if not _combined_source_handled and not any(a.type.startswith('SS_') for a in atoms):
        if '特殊召唤' in text:
            _ss_ctx = (condition_text + ' ' + text) if condition_text else text
            if re.search(r'选[^。，\n]{0,40}特殊召唤', _ss_ctx) and \
               (re.search(r'从场上离开', condition_text or '') or \
                re.search(r'从场上离开', card.effect_text or '')):
                rider = Rider.RIDER_IGNORE_SUMMON_COND if '无视召唤条件' in text else None
                atoms.append(AtomEffect(type="SS_FROM_GY", base_value=1.5, source_locations={"GY"}, scopes_groups=scopes, rider=rider))
    # 装备怪兽卡再特殊召唤（来源推断：场上装备区）
    # 如「选给装备怪兽装备的「异热同心武器」怪兽卡任意数量特殊召唤」
    # 或「把装备解除以表侧攻击表示特殊召唤」（同盟怪兽解除装备后自身特召）
    # 此时卡已作为装备卡在场上，来源为FIELD
    if not any(a.type.startswith('SS_') for a in atoms):
        if (re.search(r'装备的.{0,40}特殊召唤', text) or
            re.search(r'(?:装备解除|解除装备|把装备解除).{0,40}特殊召唤', text)) and \
           not re.search(r'从(?:卡组|手卡|墓地|除外|额外卡组)', text):
            rider = Rider.RIDER_IGNORE_SUMMON_COND if '无视召唤条件' in text else None
            atoms.append(AtomEffect(type="SS_FROM_GY", base_value=1.5, source_locations={"FIELD"}, scopes_groups=scopes, rider=rider))
    # 自身特召（从手卡/墓地/除外）
    if re.search(r'(?:这张卡|此卡).{0,15}(?:从手卡|可以).{0,10}特殊召唤', text):
        rider = Rider.RIDER_IGNORE_SUMMON_COND if '无视召唤条件' in text else None
        if '手卡·墓地' in text or ('手卡' in text and '墓地' in text):
            atoms.append(AtomEffect(type="SS_SELF_FROM_HAND_GY", base_value=1.22, source_locations={"HAND", "GY"}, scopes_groups=scopes, rider=rider))
        elif '墓地' in text:
            atoms.append(AtomEffect(type="SS_SELF_FROM_GY", base_value=1.5, source_locations={"GY"}, scopes_groups=scopes, rider=rider))
        elif '除外' in text:
            atoms.append(AtomEffect(type="SS_SELF_FROM_BANISH", base_value=1.8, source_locations={"BANISH"}, scopes_groups=scopes, rider=rider))
        elif '灵摆区域' in text or '灵摆区' in text:
            atoms.append(AtomEffect(type="SS_SELF_FROM_PENDULUM_ZONE", base_value=1.1, source_locations={"FIELD"}, scopes_groups=scopes, rider=rider))
        else:
            atoms.append(AtomEffect(type="SS_SELF_FROM_HAND", base_value=0.8, source_locations={"HAND"}, scopes_groups=scopes, rider=rider))
    # 自身特召（无来源修饰词——如"这张卡特殊召唤"，从上下文推断来源）
    # P84-FIX: 匹配"这张卡特殊召唤"（无从手卡/可以等修饰词），避免因文本中其他来源词（如"从卡组"用于不同动作）导致完全遗漏
    if not re.search(r'(?:这张卡|此卡).{0,15}(?:从手卡|可以).{0,10}特殊召唤', text) and \
       re.search(r'(?:这张卡|此卡)[^。]{0,50}特殊召唤', text):
        # P88-FIX: Skip self-SS when "这张卡...特殊召唤" is only in a trigger-condition
        # context (e.g. "这张卡召唤·特殊召唤的场合" — describes WHEN, not an action)
        if re.search(r'(?:这张卡|此卡).{0,15}特殊召唤(?:·反转(?:召唤)?)?(?:成功)?(?:的?场合|的?場合|时|時|した|する|之际|际|の?際)', text):
            pass
        # P??-FIX: Skip self-SS when "不能" precedes "特殊召唤" (prohibition, not action)
        elif re.search(r'不能[^，。\n]{0,30}特殊召唤', text):
            pass
        else:
            rider = Rider.RIDER_IGNORE_SUMMON_COND if '无视召唤条件' in text else None
            # 上下文来源推断
            if '墓地' in text or ('破坏' in text and '特殊召唤' in text):
                atoms.append(AtomEffect(type="SS_SELF_FROM_GY", base_value=1.5, source_locations={"GY"}, scopes_groups=scopes, rider=rider))
            elif '除外' in text:
                atoms.append(AtomEffect(type="SS_SELF_FROM_BANISH", base_value=1.8, source_locations={"BANISH"}, scopes_groups=scopes, rider=rider))
            else:
                atoms.append(AtomEffect(type="SS_SELF_FROM_HAND", base_value=0.8, source_locations={"HAND"}, scopes_groups=scopes, rider=rider))
    # Token / 衍生物
    if '衍生物' in text or 'token' in text.lower():
        qty = int(m.group(1)) if (m := re.search(r'(\d+)只', text)) else 1
        # P54-FIX-3: SS_TOKEN target_owner——区分己方/对方/双方token
        token_value = 1.3  # 默认：己方token
        target_owner = TargetOwner.SELF
        if re.search(r'在双方场上', text) or re.search(r'各自.*?只', text):
            # BOTH: 对方token的负面抵消部分自身价值
            # opponent_util_factor默认0.8（中等威胁）
            token_value = 1.3 + (-0.5 * 0.8)  # = 0.9
            target_owner = TargetOwner.BOTH
        elif re.search(r'在对方场上', text):
            # 仅在对方场上特召→负收益（为对方提供素材/祭品）
            token_value = -0.5 * 0.8  # = -0.4
            target_owner = TargetOwner.OPPONENT
        # P41-10: 提取衍生物等级（星N/Level N/LvN/レベルN）
        token_level = 0
        level_m = re.search(r'[星L星](\d+)', text) or \
                  re.search(r'Level[\s:]*?(\d+)', text, re.I) or \
                  re.search(r'Lv\.?\s*(\d+)', text, re.I) or \
                  re.search(r'レベル[\s:]*?(\d+)', text)
        if level_m:
            token_level = int(level_m.group(1))
        atoms.append(AtomEffect(type="SS_TOKEN", base_value=token_value, quantity=qty,
                                scopes_groups=scopes, target_owner=target_owner,
                                token_level=token_level))

    # 守备表示特召
    # 注意顺序：'里侧守备表示特殊召唤' 必须在 '守备表示特殊召唤' 之前检测
    if '里侧守备表示特殊召唤' in text and atoms:
        atoms[-1].battle_position = BattlePosition.FACEDOWN_DEFENSE
    elif '守备表示特殊召唤' in text and atoms:
        atoms[-1].battle_position = BattlePosition.FACEUP_DEFENSE
    elif '攻击表示特殊召唤' in text and atoms:
        atoms[-1].battle_position = BattlePosition.FACEUP_ATTACK


def _extract_removal(atoms: list[AtomEffect], text: str, is_negate: bool, card: Card, condition_text: str = ""):
    """提取去除型原子效果"""
    if is_negate:
        return
    _protect_match = re.search(r'(?:不会|不能|免疫|免受|防止)(.{0,10})(?:破坏|除外|回到|解放)', text)
    if _protect_match:
        # P??-FIX: "不能把XX除外/破坏" 是封锁限制效果（LOCK），非去除动作。
        # 例如「青眼究极灵龙」①: "对方不能把自己墓地的卡除外"
        # — 此效果限制对方墓地除外行为，而非执行除外动作。
        # 由 _extract_lock 创建对应 LOCK_* 原子。
        return
    scopes = extract_scope(text, card)
    if '里侧表示除外' in text:
        atoms.append(AtomEffect(type="BANISH_FACEDOWN", base_value=3.2, scopes_groups=scopes))
    elif re.search(r'除外(?!.*无效)', text):
        # PXX-FIX: 排除自身惩罚性除外（如"这个效果适用召唤的怪兽在下个回合的结束阶段除外"）
        # 特征：被动语态（无"把/将"前置）+ 时间延迟 + 对象为自身怪兽 → 非正面去除
        # P??-FIX: 排除主动取对象·除外——「以...为对象才能发动。那只怪兽...除外」为主动取对象效果，
        # 非被动惩罚性除外。condition_text中的"以...为对象"从句标记了主动取对象行为。
        if (not re.search(r'(?:把|将).{0,20}除外', text) and
            re.search(r'(?:回合|自己|这张卡|自己的).{0,40}除外', text) and
            not re.search(r'对方.{0,10}(?:场上|手卡|墓地|卡组|除外)', text) and
            # P??-FIX: 排除相互除外——"和场上的这张卡...除外"等句式
            # 表示自身与对方怪兽同时被除外，属于主动效果，非惩罚性除外
            not re.search(r'[和与].{0,10}?这张卡.{0,30}除外', text) and
            # P??-FIX: 排除主动选择·除外——「选择...除外」为主动取对象去除，非惩罚性
            not re.search(r'(?:选择|选).{0,15}除外', text) and
            # P??-FIX: 排除主动取对象·除外——「以...为对象」从句标记主动取对象行为，
            # 非被动惩罚性除外。此模式在condition_text中，effect_text不包含该从句。
            not (condition_text and re.search(r'以.{0,60}为对象', condition_text))):
            pass  # 自身惩罚性除外，不创建正面BANISH原子
        else:
            qty_all = 3 if '全部' in text else 1
            atoms.append(AtomEffect(type="BANISH", base_value=2.5, quantity=qty_all, scopes_groups=scopes))
    elif re.search(r'破坏(?!.*无效)', text):
        if re.search(r'双方.{0,10}(?:全部|所有|破坏)', text):
            destroy_target_owner = TargetOwner.BOTH
        elif re.search(r'自己场上.{0,10}破坏', text):
            destroy_target_owner = TargetOwner.OWN
        else:
            destroy_target_owner = TargetOwner.OPPONENT
        if re.search(r'被.{0,10}破坏', text):
            active_destroy = re.search(r'(?<!被)(?:选|选择|把|将|那些|那张|对方场上|自己场上).{0,10}破坏', text)
            if active_destroy:
                atoms.append(AtomEffect(type="DESTROY", base_value=2.0, quantity=1, scopes_groups=scopes, target_owner=destroy_target_owner))
            elif re.search(r'[。！？]\s*破坏', text):
                if '全部' in text:
                    atoms.append(AtomEffect(type="DESTROY_MASS", base_value=3.5, quantity=3, scopes_groups=scopes, target_owner=destroy_target_owner))
                else:
                    is_resp = bool(re.search(
                        r'(?:对方|其他卡).{0,15}(?:怪兽|的效果|魔法|陷阱).{0,10}(?:发动|召唤).{0,10}才能发动.{0,10}(?:那只|那些)怪兽破坏', text))
                    atoms.append(AtomEffect(type="DESTROY", base_value=2.0, quantity=1, scopes_groups=scopes, is_responsive_removal=is_resp, target_owner=destroy_target_owner))
            elif re.search(r'(?:场合|时)[。，]?\s*这张卡破坏(?!\s*(?:对方|那只|那些|场上))', text):
                pass
            else:
                # P??-FIX: 纯被动"被...破坏"条件句不计入DESTROY原子
                # 仅当存在主动破坏表述时才添加DESTROY
                if re.search(r'(?:把|将|选|选择|那只|那些|这张|对方|场上).{0,20}破坏', text):
                    if '全部' in text:
                        atoms.append(AtomEffect(type="DESTROY_MASS", base_value=3.5, quantity=3, scopes_groups=scopes, target_owner=destroy_target_owner))
                    else:
                        is_resp = bool(re.search(
                            r'(?:对方|其他卡).{0,15}(?:怪兽|的效果|魔法|陷阱).{0,10}(?:发动|召唤).{0,10}才能发动.{0,10}(?:那只|那些)怪兽破坏', text))
                        atoms.append(AtomEffect(type="DESTROY", base_value=2.0, quantity=1, scopes_groups=scopes, is_responsive_removal=is_resp, target_owner=destroy_target_owner))
                # P??-FIX: 被动"被破坏"旧卡语境——当"被破坏"指代他者怪兽（非"这张卡"），
                # 且无主动破坏关键词时，匹配为旧卡被动语态的他者去除效果
                # 框架§3.2.1 F·P48-FIX-6仅禁止从"这张卡被破坏"等自毁触发语境提取DESTROY原子
                elif '这张卡' not in text:
                    if '全部' in text:
                        atoms.append(AtomEffect(type="DESTROY_MASS", base_value=3.5, quantity=3, scopes_groups=scopes, target_owner=destroy_target_owner))
                    else:
                        atoms.append(AtomEffect(type="DESTROY", base_value=2.0, quantity=1, scopes_groups=scopes, target_owner=destroy_target_owner))
        else:
            if '全部' in text:
                atoms.append(AtomEffect(type="DESTROY_MASS", base_value=3.5, quantity=3, scopes_groups=scopes, target_owner=destroy_target_owner))
            else:
                is_resp = bool(re.search(
                    r'(?:对方|其他卡).{0,15}(?:怪兽|的效果|魔法|陷阱).{0,10}(?:发动|召唤).{0,10}才能发动.{0,10}(?:那只|那些)怪兽破坏', text))
                atoms.append(AtomEffect(type="DESTROY", base_value=2.0, quantity=1, scopes_groups=scopes, is_responsive_removal=is_resp, target_owner=destroy_target_owner))
    if re.search(r'(?:(?:把|将|选).{0,30}作为.{0,30}超量素材|(?:在.{0,10}下面重叠|重叠在.{0,10}下面|下面重叠)|叠放|叠光|attach\s+.*(?:as|to)\s+.*Xyz\s+Material|エクシーズ素材とする|(?<!可以)作为.{0,30}超量素材)', text, re.IGNORECASE):
        # 从手卡/墓地叠放作为超量素材（ATTACH_FROM_HAND/GY）
        if re.search(r'手卡|手牌', text):
            atoms.append(AtomEffect(type="RECOVER_TO_FIELD", base_value=0.8, source_locations={"HAND"}))
        elif re.search(r'墓地', text):
            atoms.append(AtomEffect(type="RECOVER_TO_FIELD", base_value=0.8, source_locations={"GY"}))
        else:
            atoms.append(AtomEffect(type="RECOVER_TO_FIELD", base_value=0.8))
    # TRANSFER_MATERIAL: 超量素材转移（怪兽之间移动超量素材，无把/将前缀）
    # e.g. "那之内的1只的1个超量素材作为另1只的超量素材"
    # 与上方ATTACH模式不同：主语（超量素材）在"作为"之前，无把/将
    elif re.search(r'(?:超量素材|素材).{0,30}作为.{0,30}超量素材', text):
        atoms.append(AtomEffect(type="TRANSFER_MATERIAL", base_value=1.5))
    elif re.search(r'(?:回到(?:持有者|对方)?卡组|返回(?:持有者|对方)?卡组)', text):
        atoms.append(AtomEffect(type="SPIN", base_value=1.8))
    elif '回到持有者手卡' in text and '对方' in text:
        if '全部' in text:
            # P51-FIX-1/P56: S/T-only→2.5, Monster-only→3.0, S/T+Monster→5.0, Pendulum→+2 additive
            if re.search(r'魔法.{0,3}陷阱', text) and not re.search(r'怪兽', text):
                qty = 2.5  # S/T常里侧不可见
            elif re.search(r'场上的卡', text) or (re.search(r'魔法.{0,3}陷阱', text) and re.search(r'怪兽', text)):
                qty = 5.0  # S/T+Monster混合（"场上的卡"含两者）
            else:
                qty = 3.0  # Monster-only
            # Pendulum +2 additive（双刻度永远在场）
            if re.search(r'灵摆', text):
                qty += 2
            # 里侧S/T弹回折扣：scope含SPELL/TRAP且无"表侧表示"限定→S/T部分×0.7
            _has_st = re.search(r'魔法.{0,3}陷阱', text) or re.search(r'场上的卡', text)
            _has_face_up_only = re.search(r'表侧表示', text)
            if _has_st and not _has_face_up_only:
                # 对方场上的里侧S/T可重新盖放立即使用，战略价值下降30%
                # 怪兽+S/T混合时，S/T约占2/5（qty≈5时S/T≈2）
                st_share = 2.0 if qty >= 5.0 else qty * 0.4
                monster_share = qty - st_share
                qty = monster_share + st_share * 0.7
            atoms.append(AtomEffect(type="BOUNCE_MASS", base_value=3.2, quantity=qty, scopes_groups=scopes, target_owner=TargetOwner.OPPONENT))
        else:
            atoms.append(AtomEffect(type="BOUNCE", base_value=1.5, scopes_groups=scopes, target_owner=TargetOwner.OPPONENT))
    elif '解放' in text and ('对方场' in text or re.search(r'对方[^。，\n]*?场上[^。，\n]*?解放', text)):
        atoms.append(AtomEffect(type="TRIBUTE", base_value=2.5))
    # 自方解放是cost动作（献祭素材），不作负原子处理；由cost_extractor的COST_TRIBUTE路径处理
    # 例外：若文本不含代价边界词（才能发动/的场合）且包含正向产出原子，跳过负面TRIBUTE
    # 防止自解放负原子抵消正原子导致ICP=0（如通灵外质体97342942）
    elif '送去墓地' in text and ('对方' in text or '双方' in text) and '破坏' not in text:
        atoms.append(AtomEffect(type="SEND_TO_GY", base_value=2.0))
    # P??-FIX: 照应指代 SEND_TO_GY——「那只怪兽送去墓地」「那些怪兽送去墓地」「那张卡送去墓地」等句式
    # 效果文本无「对方」但照应指代明确目标为对手怪兽（如「以那之内的1只为对象」后接「那只怪兽送去墓地」）
    # 「那张」使用卡片量词「张」而非生物量词「只」，指代被取对象的场上的卡
    elif '送去墓地' in text and re.search(r'(?:那只|那些|那张)', text) and '破坏' not in text:
        atoms.append(AtomEffect(type="SEND_TO_GY", base_value=2.0))
    # P??-FIX: 装备怪兽 SEND_TO_GY——「装备怪兽送去墓地」句式
    # 装备怪兽（通过装备效果夺取的对手怪兽）被送入墓地，是对手怪兽的去除效果（SEND_TO_GY）。
    elif '送去墓地' in text and '装备怪兽' in text and '破坏' not in text:
        atoms.append(AtomEffect(type="SEND_TO_GY", base_value=2.0))
    # P??-FIX: 自灭SEND_TO_GY——「自己场上的怪兽全部送去墓地」等自灭送墓（己方怪兽送墓，负面效果）
    # 例：溟界之虚(96433300) ②: 「爬虫类族怪兽以外的自己场上的表侧表示怪兽全部送去墓地。」
    elif '送去墓地' in text and '全部' in text and '自己场上的' in text and '破坏' not in text:
        atoms.append(AtomEffect(type="SEND_TO_GY", base_value=-1.0, quantity=3, target_owner=TargetOwner.OWN))
    # P??-FIX: 全场SEND_TO_GY——「场上的卡全部送去墓地」等无显式「对方」关键词的全体送墓
    # 典型：No.7 幸运条纹人(82308875) 效果①选一子项「这张卡以外的场上的卡全部送去墓地」
    # P??-FIX: 扩展匹配「场上的其他卡全部送去墓地」等变体（如卡90448279 天霆号 阿宙斯①）
    elif '送去墓地' in text and '全部' in text and re.search(r'场上的[^。，\n]*?卡|全场', text) and '破坏' not in text:
        atoms.append(AtomEffect(type="SEND_TO_GY", base_value=2.0, quantity=3))
    # P??-FIX: 场上指定数量卡送去墓地——无「对方」「全部」「那只/那些」等修饰词
    # 如「场上1张卡送去墓地」「场上2张怪兽送去墓地」等
    elif '送去墓地' in text and re.search(r'场上\s*\d+\s*张', text) and '破坏' not in text:
        qty_m = re.search(r'场上\s*(\d+)\s*张', text)
        qty = int(qty_m.group(1)) if qty_m else 1
        atoms.append(AtomEffect(type="SEND_TO_GY", base_value=2.0, quantity=qty))
    # P??-FIX: 自身送去墓地——"这张卡送去墓地"作为效果动作（非cost）
    # 通过"才能发动"分割后，"这张卡送去墓地"是效果执行部分，
    # 卡片从场上主动送入墓地以完成效果流程（如时间跳跃类效果）。
    elif '送去墓地' in text and re.search(r'(?:这张卡|此卡)送去墓地', text) and '不能' not in text[:20]:
        atoms.append(AtomEffect(type="SEND_TO_GY", base_value=1.0, source_locations={'FIELD'}))
    # P??-FIX: mutual bounce -- when both opponent's card and this card are returned to hand
    # in the same clause (connected by a conjunction), the self-return is part of the removal,
    # not an additional penalty. Skip SELF_RETURN_TO_HAND in this case.
    if re.search(r'(?:这张卡|此卡).{0,10}(?:回到持有者手卡|返回手卡|回到手卡)', text) and '才能发动' not in text:
        _is_mutual_bounce = bool(
            re.search(r'(?:对方|对手)', text)
            and re.search(r'(?:[和与]).{0,15}(?:这张卡|此卡).{0,15}(?:回到持有者手卡|返回手卡|回到手卡)', text)
        )
        if not _is_mutual_bounce:
            atoms.append(AtomEffect(type="SELF_RETURN_TO_HAND", base_value=-2.5, target_owner=TargetOwner.OWN))


def _extract_negate(atoms: list[AtomEffect], text: str, card: Card):
    """提取无效型原子效果
    
    P45-GAP-NEGLOC: negate_source_location 区分（HAND/FIELD/GY/BANISH）
    P33-G6: NEGATE_EFFECT → NEGATE_EFFECT_PERMANENTLY 持续时间自动推断
    """
    if re.search(r'(?:只要|若).{0,40}(?:存在|限)', text) and '才能发动' not in text and '的场合' not in text:
        # 持续无效效果（含无效化等关键词）不应跳过
        if not re.search(r'无效(?:化)?|不能发动', text):
            return

    scopes = extract_scope(text, card)
    # NEGATE_ALL_ON_FIELD: 全场无效（如"对方场上的怪兽效果无效化"）
    if re.search(r'全场.{0,20}(?:效果)?无效|对方.{0,5}场上.{0,20}(?:效果)?无效化', text):
        atoms.append(AtomEffect(type="NEGATE_ALL_ON_FIELD", base_value=4.0, scopes_groups=scopes))
        return

    if re.search(r'(?:无效|不能发动)', text) and '发动' in text:
        if re.search(r'(?:那次|这个)(?:特殊召唤|召唤)无效.{0,10}破坏', text):
            atoms.append(AtomEffect(type="NEGATE_SUMMON", base_value=3.5, scopes_groups=scopes))
        elif '破坏' in text:
            atoms.append(AtomEffect(type="NEGATE_EFFECT_AND_DESTROY", base_value=3.5, scopes_groups=scopes))
        elif re.search(r'发动无效|那个发动.{0,5}无效', text):
            atoms.append(AtomEffect(type="NEGATE_ACTIVATION", base_value=3.0, scopes_groups=scopes))
        elif re.search(r'那个(?:效果).{0,5}无效', text):
            atoms.append(AtomEffect(type="NEGATE_EFFECT_ONLY", base_value=2.5, scopes_groups=scopes))
        else:
            # 默认按效果无效处理
            atoms.append(AtomEffect(type="NEGATE_EFFECT_ONLY", base_value=2.5, scopes_groups=scopes))

    # P??-FIX: Summon negation without 发动 (e.g. "那次特殊召唤无效")
    # Matches the _is_negate_context pattern but is gated behind '发动' in text
    # inside the main negate block, so it's missed when effect_text has no 发动
    # (e.g. "才能发动" was split into condition_text).
    if not any(a.type and a.type.startswith("NEGATE") for a in atoms):
        if re.search(r'(?:那次|那个|这个).{0,5}(?:特殊召唤|召唤).{0,5}无效', text):
            atoms.append(AtomEffect(type="NEGATE_SUMMON", base_value=3.5, scopes_groups=scopes))

    # P??-FIX: Negation with 无效 but without 发动 (e.g., "效果直到回合结束时无效")
    if not any(a.type and a.type.startswith("NEGATE") for a in atoms):
        if re.search(r'效果.{0,60}无效', text) and '发动' not in text and '不会被' not in text and not re.search(r'不能.{0,10}无效', text):
            atoms.append(AtomEffect(type="NEGATE_EFFECT_ONLY", base_value=2.5, scopes_groups=scopes))

    # P??-FIX: Fallback for continuous negation without "发动" keyword
    # e.g., "装备怪兽的效果无效化" (equipped monster's effects negated)
    if not any(a.type and a.type.startswith("NEGATE") for a in atoms):
        if re.search(r'无效化', text) and '发动' not in text and '不会被' not in text:
            atoms.append(AtomEffect(type="NEGATE_EFFECT_PERMANENTLY", base_value=3.0, scopes_groups=scopes))

    # NEGATE_ATTACK: 攻击无效（如"把那只怪兽的攻击无效"）/ 战斗无效（如"把那次战斗无效"）
    # 匹配无"发动"关键词的攻击无效效果（"发动"在trigger condition中，不在effect_text中）
    if not any(a.type and a.type.startswith("NEGATE") for a in atoms):
        if re.search(r'攻击无效|战斗无效', text):
            atoms.append(AtomEffect(type="NEGATE_ATTACK", base_value=1.5, scopes_groups=scopes))

    # P33-G6: Duration auto-inference — 无持续时间关键词的NEGATE_EFFECT提升为PERMANENTLY
    _DURATION_KW = [
        r'直到回合结束时', r'这个回合中', r'直到结束阶段', r'直到回合结束',
        r'只要.{0,10}(?:存在|在场)', r'在.{0,10}期间', r'暂时',
        r'这个回合', r'直到下个回合', r'直到战斗阶段结束时',
    ]
    has_dur = any(re.search(kw, text) for kw in _DURATION_KW)
    for atom in atoms:
        if atom.type == "NEGATE_EFFECT_ONLY" and not has_dur:
            atom.type = "NEGATE_EFFECT_PERMANENTLY"
            atom.base_value = 3.0
    
    # P45-GAP-NEGLOC: negate_source_location推断
    for atom in atoms:
        if atom.type and atom.type.startswith("NEGATE"):
            if not atom.negate_source:
                if re.search(r'从手卡.{0,10}丢弃|丢弃.{0,10}从手卡', text):
                    atom.negate_source = "HAND"
                elif re.search(r'墓地.{0,10}除外.{0,10}才能发动|从自己墓地', text):
                    atom.negate_source = "GY"
                elif re.search(r'除外されている.{0,10}発動', text):
                    atom.negate_source = "BANISH"
                # 默认 = FIELD（不需要显式设置）


def _extract_lock(atoms: list[AtomEffect], text: str, card: Card):
    """提取封锁型原子效果"""
    locks = [
        # 复杂LOCK_SEARCH_DECK模式（P53 spec补充）
        (r'(?:不能|无法)(?:用|以)(?:抽卡|抽牌)以外.{0,10}(?:从卡组|从自己卡组).{0,10}(?:加入手卡|加手)', "LOCK_SEARCH_DECK", 2.5),
        (r'双方不能用.{0,10}(?:从卡组|卡组).{0,10}(?:加入手卡|加手|检索)', "LOCK_SEARCH_DECK", 2.5),
        (r'不能从卡组把卡加入手卡', "LOCK_SEARCH_DECK", 2.5),
        (r'不能从卡组特殊召唤', "LOCK_SS_FROM_DECK", 2.5),
        (r'不能从额外卡组特殊召唤', "LOCK_SS_FROM_EXTRA", 3.0),
        (r'不能从墓地特殊召唤', "LOCK_SS_FROM_GY", 2.0),
        (r'不能从卡组把卡送去墓地', "LOCK_DECK_TO_GY", 2.0),
        (r'不能把.{0,5}魔法卡发动', "LOCK_ACTIVATE_SPELL", 2.0),
        (r'不能作.{0,20}发动', "LOCK_ACTIVATE_SPELL", 2.0),  # PXX-FIX: 作-variant (e.g. "不能作场地魔法卡的发动")
        (r'不能把.{0,5}陷阱卡发动', "LOCK_ACTIVATE_TRAP", 2.0),
        (r'不能把魔法.{0,3}陷阱卡发动', "LOCK_ACTIVATE_SPELL_TRAP", 3.0),
        # Lock activation count: "只能有N张/次魔法·陷阱卡发动" — soft lock, not complete block
        (r'只能有.{0,10}\d+[张次].{0,20}魔法.{0,3}陷阱卡发动', "LOCK_ACTIVATE_SPELL_TRAP_LIMITED", 1.8),
        # General effect activation lock: "不能把效果发动" (covers monster/spell/trap effects)
        (r'不能把.{0,60}效果发动', "LOCK_ACTIVATE_EFFECT", 3.5),
        (r'不能把怪兽特殊召唤', "LOCK_NO_SS_AT_ALL", 4.0),
        # P86-FIX: "不能...把怪兽召唤·特殊召唤"（召唤+特召双重自肃，非紧邻语序）
        # 如「真红眼融合」: "自己不能用这张卡的效果以外把怪兽召唤·特殊召唤"
        (r'不能.{1,60}把怪兽召唤[·.．]特殊召唤', "LOCK_NO_NS_SS_THIS_TURN", 4.0),
        (r'不能.{0,80}(?:连接召唤|链接召唤)', "LOCK_SS_LINK", 2.5),
        (r'不能.{0,15}反转召唤', "LOCK_NO_FLIP_SUMMON", 1.8),
        (r'不能发动「[^」]*?丢弃手卡[^」]*?」', "LOCK_ACTIVATE_DISCARD", 2.0),
        # Zone lock: monster zone pointed to by this card cannot be used
        (r'所连接区的.{0,30}不能使用', "LOCK_OPPONENT_ZONE", 1.5),
        # Zone lock: designated monster zones cannot be used (e.g. 地盘沉下 90502999)
        # "指定的区域不能使用" — the zones specified at activation become unusable
        (r'指定的[^。，\n]{0,30}不能使用', "LOCK_OPPONENT_ZONE", 1.5),
        # Draw lock: opponent cannot draw cards (e.g. 惩罚游戏！bullet1)
        (r'不能把[^。，\n]{0,30}破坏', "LOCK_DESTROY_CARD", 2.0),  # PXX-FIX: destruction lock (e.g. "不能把场地魔法卡破坏")
        # GY banishment lock: "不能把...除外" (opponent cannot banish cards from GY)
        # e.g. 青眼究极灵龙①: "对方不能把自己墓地的卡除外"
        (r'不能把[^。，\n]{0,30}除外', "LOCK_GY_BANISH", 2.0),
        (r'不能抽卡', "LOCK_DRAW", 2.5),
        # Tribute Summon lock: cannot Tribute Summon non-X monsters
        (r'不能上级召唤', "LOCK_TRIBUTE_SUMMON", 2.0),
        # Tribute cost lock: cannot tribute cards to activate card effects
        # e.g. "双方不能为让卡的效果发动而把卡解放" (card 96113307 圣灵兽骑 风族)
        # Requires purpose marker "为" + "效果" + "发动" to distinguish from
        # TRIBUTE_IMMUNE patterns ("不能被解放", "不能解放"+ "这张卡").
        (r'不能[^。，\n]*?(?:为)[^。，\n]*?(?:效果)[^。，\n]*?(?:发动)[^。，\n]*?解放', "LOCK_TRIBUTE_COST", 2.5),
        # Battle position change lock: cannot change battle position
        # e.g. 沙漠的裁决 (4869446): "表侧表示的怪兽不能变更其表示形式。"
        (r'不能.{0,20}(?:变更|改变).{0,10}(?:表示形式|表示)', "LOCK_BATTLE_POSITION", 1.8),
        # §4.3: LP免伤原子由下方_exclusive_lp_negate_patterns独占匹配（不在此处添加，避免重复）

        # Hand reveal / hand public: "双方玩家把手卡全部持续公开" / "对方必须把手卡持续公开"
        (r'(?:玩家|对方).{0,30}手卡[^。，\n]{0,20}公开', "LOCK_HAND_REVEAL", 1.5),
        # Pendulum summon restrictions (mirrors lock_extractor.py patterns)
        (r'不是(.{1,4})族怪兽不能灵摆召唤', "LOCK_PENDULUM_SUMMON_ONLY_RACE", 2.0),
        (r'不是(.+?)怪兽不能灵摆召唤', "LOCK_PENDULUM_SUMMON_ONLY_ATTRIBUTE", 2.0),
        (r'不是(.+?)卡不能灵摆召唤', "LOCK_PENDULUM_SUMMON_ONLY_ARCHETYPE", 2.0),
        (r'(?:^|[。，])\s*不能灵摆召唤(?!.*才能发动)', "LOCK_NO_PENDULUM_SS_AT_ALL", 3.0),
        # §4.3: 手卡限制解除——双方没有手卡数量限制
        (r'(?:没有|无).{0,10}(?:手卡|手札).{0,10}(?:数量|枚数|张数)(?:限制|制限)', "LOCK_REMOVE_HAND_LIMIT", 1.5),
        # §4.3: 场上卡片数量限制——"双方/各自不能超过N张"（如宇宙收缩 20644748）
        (r'(?:双方|各自).{0,30}(?:不能超过|不能多于|不能超出)(\d+)张', "LOCK_FIELD_SIZE", 2.0),
    ]
    scopes = extract_scope(text, card)
    # 范围判定——symmetry_multiplier
    # 双方(不能|无法) → BOTH_PLAYERS → ×0.80；对方(不能|无法) → OPPONENT_ONLY → ×1.0（默认）
    if re.search(r'双方.{0,30}(?:不能|无法)', text):
        symmetry_mult = 0.80
    else:
        symmetry_mult = 1.0
    for pat, lt, bv in locks:
        if re.search(pat, text):
            base_val = bv * symmetry_mult
            atoms.append(AtomEffect(type=lt, base_value=base_val, scopes_groups=scopes))
    # ── LP免伤原子（独占匹配，优先ALL再通用，避免重复）
    _lp_damage_negate_matched = False
    if re.search(r'自己受到的全部伤害变成0', text):
        atoms.append(AtomEffect(type="LP_DAMAGE_NEGATE_ALL", base_value=3.0 * symmetry_mult, scopes_groups=scopes))
        _lp_damage_negate_matched = True
    elif re.search(r'自己受到的全部战斗伤害变成0', text):
        atoms.append(AtomEffect(type="LP_DAMAGE_NEGATE_ALL", base_value=2.25 * symmetry_mult, scopes_groups=scopes))
        _lp_damage_negate_matched = True
    elif re.search(r'这个回合[，,]自己受到的全部伤害变成0', text):
        atoms.append(AtomEffect(type="LP_DAMAGE_NEGATE_ALL", base_value=3.0 * symmetry_mult, scopes_groups=scopes))
        _lp_damage_negate_matched = True
    elif re.search(r'all damage.*becomes 0', text):
        atoms.append(AtomEffect(type="LP_DAMAGE_NEGATE_ALL", base_value=2.25 * symmetry_mult, scopes_groups=scopes))
        _lp_damage_negate_matched = True
    elif re.search(r'对方[^。，\n]{0,30}伤害全部[为是]0', text):
        atoms.append(AtomEffect(type="LP_DAMAGE_NEGATE_ALL", base_value=3.0 * symmetry_mult, scopes_groups=scopes))
        _lp_damage_negate_matched = True
    # P??-FIX: 效果伤害变成0 → LP_DAMAGE_NEGATE（效果伤害免伤，区别于战斗伤害）
    # 例：恐啡肽狂龙残虐 ②：对方的效果发生的对自己的效果伤害变成0
    elif re.search(r'效果伤害变成0|效果伤害变为0', text):
        atoms.append(AtomEffect(type="LP_DAMAGE_NEGATE", base_value=1.5 * symmetry_mult, scopes_groups=scopes))
        _lp_damage_negate_matched = True
    # 通用单次战斗伤害免伤（仅在ALL未匹配时）
    if not _lp_damage_negate_matched:
        if re.search(r'对方怪兽的战斗发生的对自己的战斗伤害变成0', text):
            atoms.append(AtomEffect(type="LP_DAMAGE_NEGATE", base_value=1.5 * symmetry_mult, scopes_groups=scopes))
        elif re.search(r'(?:那次)?战斗(?:发生的)?(?:对自己的)?(?:战斗)?伤害变成0(?!.*回合)', text):
            atoms.append(AtomEffect(type="LP_DAMAGE_NEGATE", base_value=1.5 * symmetry_mult, scopes_groups=scopes))
        elif re.search(r'那次伤害变成0(?!.*回合)', text):
            atoms.append(AtomEffect(type="LP_DAMAGE_NEGATE", base_value=1.5 * symmetry_mult, scopes_groups=scopes))
        elif re.search(r'进行战斗.{0,30}战斗伤害[为是]0', text):
            atoms.append(AtomEffect(type="LP_DAMAGE_NEGATE", base_value=1.5 * symmetry_mult, scopes_groups=scopes))
        elif re.search(r'造成的战斗伤害[为是]0', text):
            atoms.append(AtomEffect(type="LP_DAMAGE_NEGATE", base_value=1.5 * symmetry_mult, scopes_groups=scopes))
        elif re.search(r'battle damage.*becomes 0', text):
            atoms.append(AtomEffect(type="LP_DAMAGE_NEGATE", base_value=1.5 * symmetry_mult, scopes_groups=scopes))
        elif re.search(r'戦闘ダメージが０になる', text):
            atoms.append(AtomEffect(type="LP_DAMAGE_NEGATE", base_value=1.5 * symmetry_mult, scopes_groups=scopes))
    # ── 骑誓效果：效果特殊召唤的怪兽不能攻击 / 不能直接攻击 ──
    # §2.0 RIDER_DIRECT_001 / RIDER_ATTACK_001 模板
    rider_cannot_attack_pat = r'(?:这个|此)效果特殊召唤的怪兽不能攻击'
    if re.search(r'不能(?:直接攻击|(?:向|对).{0,5}(?:直接|玩家)攻击)', text):
        atoms.append(AtomEffect(type="RIDER_CANNOT_DIRECT_ATTACK", base_value=-0.8))
    elif re.search(rider_cannot_attack_pat, text):
        atoms.append(AtomEffect(type="RIDER_CANNOT_ATTACK", base_value=-1.2))
    elif re.search(r'(?:\d+(?:星|等级|阶级|レベル|ランク)|(?:等级|阶级|LEVEL|RANK|レベル|ランク)\d+)以上.{0,30}不能.{0,30}(?:攻击(?:宣言)?)', text):
        # 条件型攻击封锁：星/等级/阶级N以上的怪兽不能攻击/进行攻击宣言
        # 例：「超重力网」(85742772): "场上的4星以上的怪兽不能攻击"
        # 「速攻稻草人」: "对方怪兽的4星以上的怪兽不能攻击" 等
        # 与下方ATK/DEF条件型同理，但基于等级/阶级
        atoms.append(AtomEffect(type="ATTACK_LOCK_TARGET", base_value=1.2))
    elif re.search(r'(?:攻击力|守备力|ATK|DEF)\d+以上的.{0,15}不能.{0,30}(?:攻击(?:宣言)?)', text):
        # 条件型攻击封锁：攻击力/守备力N以上的怪兽不能攻击/进行攻击宣言
        # 例：「筮龟」(80233946): "攻击力1900以上的怪兽不能进行攻击宣言"
        atoms.append(AtomEffect(type="ATTACK_LOCK_TARGET", base_value=1.2))
    elif re.search(r'(?:全场|场上.{0,20}怪兽).{0,60}不能.{0,40}攻击', text) and '直接攻击' not in text:
        # 全场/场上怪兽攻击封锁——影响场上所有怪兽（含对方），非自肃
        # 例：「怨灵的湿地带」(95220856): "全场怪兽召唤·反转召唤·特殊召唤的那个回合不能攻击"
        atoms.append(AtomEffect(type="ATTACK_LOCK_TARGET", base_value=1.2))
    elif re.search(r'不能.{0,40}攻击', text) and '直接攻击' not in text and '对方' not in text and '双方' not in text:
        # PXX-FIX: 自身攻击限制——"这张卡在召唤的回合不能攻击"等自肃/弱点
        atoms.append(AtomEffect(type="SELF_ATTACK_LOCK", base_value=-0.5))
    elif re.search(r'不能.{0,40}攻击', text) and '直接攻击' not in text and ('对方' in text or '双方' in text):
        # 对方/双方攻击封锁（区别于骑誓自肃）
        # 使用正则而非子串'不能攻击'——实际文本中'不能'和'攻击'可能被'向其他怪兽'等分隔
        # 例：'对方不能向其他怪兽攻击'（卡20934852 海晶少女 水波葵叶船蛸）
        atoms.append(AtomEffect(type="ATTACK_LOCK_TARGET", base_value=1.2))
    elif re.search(r'只能.{0,40}\d+只.{0,40}攻击', text) and ('对方' in text or '双方' in text):
        # 数量型攻击限制——"只能用N只怪兽攻击"等限制攻击怪兽数量的效果
        # 与完全禁止攻击的ATTACK_LOCK_TARGET同类，但限于数量限制而非完全禁止
        atoms.append(AtomEffect(type="ATTACK_LOCK_TARGET", base_value=1.2))

    # Generic SS lock fallback: catch "不能特殊召唤" not matched by source-specific patterns
    # e.g. "自己不是和这张卡相同属性的怪兽不能特殊召唤" (card 8522996)
    if not any(a.type in (
        "LOCK_SS_FROM_DECK", "LOCK_SS_FROM_EXTRA", "LOCK_SS_FROM_GY",
        "LOCK_NO_SS_AT_ALL", "LOCK_NO_NS_SS_THIS_TURN",
        "LOCK_SS_LINK", "LOCK_NO_PENDULUM_SS_AT_ALL",
        "LOCK_PENDULUM_SUMMON_ONLY_RACE",
        "LOCK_PENDULUM_SUMMON_ONLY_ATTRIBUTE",
        "LOCK_PENDULUM_SUMMON_ONLY_ARCHETYPE",
    ) for a in atoms):
        if re.search(r'不能.{0,30}特殊召唤', text):
            atoms.append(AtomEffect(type="LOCK_NO_SS_AT_ALL", base_value=4.0 * symmetry_mult, scopes_groups=scopes))


def _extract_bare_atoms(atoms: list[AtomEffect], text: str, card: Card, condition_text: str = ""):
    """提取简化措辞的原子（bare destruction/search/SS等）"""
    existing = {a.type for a in atoms if a.type}

    if 'DESTROY' not in existing and 'DESTROY_MASS' not in existing:
        if re.search(r'(?:那张|那些|这些|那只|场上的|对方场上|自己场上).{0,10}破坏', text):
            # P20修复: bare DESTROY目标所有者检测
            if re.search(r'双方.{0,10}(?:全部|所有|破坏)', text):
                bare_destroy_owner = TargetOwner.BOTH
            elif re.search(r'自己场上.{0,10}破坏', text):
                bare_destroy_owner = TargetOwner.OWN
            else:
                bare_destroy_owner = TargetOwner.OPPONENT
            atoms.append(AtomEffect(type='DESTROY', base_value=1.8, target_owner=bare_destroy_owner, scopes_groups=[]))

    if not any(t and t.startswith('SEARCH') for t in existing):
        if re.search(r'(?:加入(?:自己)?手卡|加入到手卡|拿回手卡)', text) and '从卡组' not in text:
            atoms.append(AtomEffect(type='SEARCH_ANY_CARD', base_value=1.2))

    if not any(t and (t.startswith('SS_') or 'SUMMON' in t) for t in existing):
        if '特殊召唤' in text and not re.search(r'从(?:卡组|手卡|墓地|除外|额外卡组).{0,20}特殊召唤', text):
            # P58-FIX: Skip bare SS when '特殊召唤' is part of a trigger condition
            # (e.g. "召唤·反转召唤·特殊召唤の场合", "召唤·特殊召唤的场合",
            #  "对方把怪兽特殊召唤时" (card 359563 入魔梦魇骑士))
            # — these describe events involving OTHER monsters, not this card's action.
            # P88-FIX-2 fix: require timing suffix to avoid false trigger on restrictions like "不能召唤·特殊召唤"
            if re.search(r'召唤(?:·反转召唤)?·特殊召唤(?:·反转(?:召唤)?)?(?:成功)?(?:的)?(?:时|時|した|する|の?场合|場合|之际|际|の?際|发动)', text):
                pass
            # Extended P88: skip when 特殊召唤 appears in opponent-action trigger
            # like "对方把怪兽特殊召唤时" or "对手特殊召唤した場合"
            elif re.search(r'(?:对方|对手).{0,30}特殊召唤(?:·反转(?:召唤)?)?(?:成功)?(?:的)?(?:时|時|した|する|の?场合|場合|之际|际|の?際|发动)', text):
                pass
            # Extended P88: skip general trigger-condition patterns like
            # "特殊召唤时", "特殊召唤的场合" (these describe WHEN, not an action)
            # Allow optional intervening words like 成功 between 特殊召唤 and the trigger suffix
            elif re.search(r'特殊召唤(?:·反转(?:召唤)?)?(?:成功)?(?:的)?(?:时|時|した|する|の?场合|場合|之际|际|の?際|发动)', text):
                pass
            # P89-FIX: "不能特殊召唤" is a restriction (cannot SS), not an active SS action
            # This includes exception-based restrictions like "不是XX怪兽不能特殊召唤"
            # (e.g. "双方不是地属性怪兽不能特殊召唤" — the card prohibits SS, it does not perform one)
            elif re.search(r'不能.{0,20}特殊召唤', text):
                pass
            # P??-FIX: Skip "特殊召唤" in relative clause (passive description, not SS action)
            # Pattern: "这个方法特殊召唤的这张卡", "这个效果特殊召唤的怪兽"
            # Marker: "特殊召唤" + optional "成功" + "的" + noun (non-trigger word)
            # Contrast with trigger-condition "特殊召唤的场合/時/際" already caught above.
            elif re.search(r'特殊召唤(?:成功)?的(?!时|時|场合|場合|際|际)', text):
                pass
            # P??-FIX: "每次" (each time) as trigger-condition marker
            # "每次...特殊召唤" describes WHEN an event happens, not an SS action.
            # Unlike the skip conditions above, this doesn't require a trigger suffix
            # after "特殊召唤" because "每次" serves as the trigger marker BEFORE it.
            # e.g. "每次植物族怪兽召唤·反转召唤·特殊召唤" (card 81524977)
            elif '每次' in text:
                pass
            # P??-FIX: Skip "特殊召唤" as CONDITION (not action) when followed by "或者/或" (or)
            # indicating a conditional alternative list, e.g.
            # "特殊召唤或者不用解放作召唤的这张卡的等级变成4星"
            # This is a state description ("if Special Summoned or..."), not an active SS action.
            elif re.search(r'特殊召唤(?:或者|或)', text):
                pass
            elif '自己场上' in text:
                atoms.append(AtomEffect(type='SS_FROM_HAND', base_value=0.8, source_locations={'HAND'}))
            elif '对方场上' in text:
                atoms.append(AtomEffect(type='SS_FROM_GY', base_value=0.6, source_locations={'GY'}))
            else:
                # P??-FIX: Detect SS source locations from nearby text for patterns like
                # "选1只自己的额外卡组的...或者自己墓地的...特殊召唤" (source via genitive "的", not "从")
                _ss_pos = text.find('特殊召唤')
                _src_locs = set()
                if _ss_pos >= 0:
                    _nearby = text[max(0, _ss_pos - 100):_ss_pos + 10]
                    if '额外卡组' in _nearby:
                        _src_locs.add('EXTRA_DECK')
                    if re.search(r'(?:自己|对方)?墓地', _nearby):
                        _src_locs.add('GY')
                    if '手卡' in _nearby:
                        _src_locs.add('HAND')
                    if re.search(r'(?<!额外)卡组', _nearby):
                        _src_locs.add('DECK')
                    if '除外' in _nearby:
                        _src_locs.add('BANISH')
                    if '灵摆区域' in _nearby or '灵摆区' in _nearby:
                        _src_locs.add('FIELD')
                    if '魔法与陷阱区域' in _nearby or '魔陷区域' in _nearby or '魔法&陷阱区域' in _nearby:
                        _src_locs.add('FIELD')
                    # P??-FIX: 装备解除/解除装备→特殊召唤（同盟怪兽从装备区自身特召，来源为FIELD）
                    if re.search(r'(?:装备解除|解除装备|把装备解除)', _nearby):
                        _src_locs.add('FIELD')
                    # P??-FIX: 不能通常召唤→特殊召唤怪兽隐含来源手卡
                    # YGO规则：特殊召唤怪兽（不能通常召唤）无明确来源说明时，从手卡特殊召唤
                    if '不能通常召唤' in _nearby:
                        _src_locs.add('HAND')
                    # P??-FIX(6764709): Also check original card text since _strip_preamble removes
                    # "这张卡不能通常召唤。" from the effect text passed to atom extraction.
                    if '不能通常召唤' in card.effect_text:
                        _src_locs.add('HAND')
                    # P??-FIX: 使用「卡名」特殊召唤→特殊召唤怪兽隐含来源手卡
                    # YGO规则：使用「卡名」特殊召唤是仪式怪兽或特殊召唤怪兽的召唤条件，
                    # 此类怪兽默认从手卡特殊召唤（如骷髅骑手99721536）
                    if re.search(r'使用\u300c[^\u300d]+\u300d[^。\n]{0,30}?特殊召唤', _nearby):
                        _src_locs.add('HAND')
                    if not _src_locs and card.effect_text and re.search(r'使用\u300c[^\u300d]+\u300d[^。\n]{0,30}?特殊召唤', card.effect_text):
                        _src_locs.add('HAND')
                # P??-FIX(80551130): 当effect_text中找不到来源关键词时，检查condition_text
                # 同时也检查卡片完整effect_text（_strip_preamble移除的"以...除外...为对象"等条件句
                # 会导致来源"BANISH"信息丢失）
                if not _src_locs and card.effect_text:
                    _ss_pos_full = card.effect_text.find('特殊召唤')
                    if _ss_pos_full >= 0:
                        _nearby_full = card.effect_text[max(0, _ss_pos_full - 100):_ss_pos_full + 10]
                        if '除外' in _nearby_full:
                            _src_locs.add('BANISH')
                        if re.search(r'(?:自己|对方)?墓地', _nearby_full):
                            _src_locs.add('GY')
                        if '手卡' in _nearby_full:
                            _src_locs.add('HAND')
                        if '额外卡组' in _nearby_full:
                            _src_locs.add('EXTRA_DECK')
                        if re.search(r'(?<!额外)卡组', _nearby_full):
                            _src_locs.add('DECK')
                        if '灵摆区域' in _nearby_full or '灵摆区' in _nearby_full:
                            _src_locs.add('FIELD')
                        if '魔法与陷阱区域' in _nearby_full or '魔陷区域' in _nearby_full or '魔法&陷阱区域' in _nearby_full:
                            _src_locs.add('FIELD')
                # P??-FIX: 当effect_text中找不到来源关键词时，检查condition_text
                # （"才能发动"将"以...墓地...为对象"切分到condition_text中，
                #  如卡79875526 "附属电子翼"的③效果）
                if not _src_locs and condition_text:
                    if '额外卡组' in condition_text:
                        _src_locs.add('EXTRA_DECK')
                    if re.search(r'(?:自己|对方)?墓地', condition_text):
                        _src_locs.add('GY')
                    if '手卡' in condition_text:
                        _src_locs.add('HAND')
                    if re.search(r'(?<!额外)卡组', condition_text):
                        _src_locs.add('DECK')
                    if '除外' in condition_text:
                        _src_locs.add('BANISH')
                    if '灵摆区域' in condition_text or '灵摆区' in condition_text:
                        _src_locs.add('FIELD')
                    if '魔法与陷阱区域' in condition_text or '魔陷区域' in condition_text or '魔法&陷阱区域' in condition_text:
                        _src_locs.add('FIELD')
                if _src_locs:
                    atoms.append(AtomEffect(type='SS_FROM_HAND', base_value=1.0, source_locations=_src_locs))
                else:
                    atoms.append(AtomEffect(type='SS_UNSPECIFIED', base_value=1.0, source_locations={'UNKNOWN'}))

        # P18修复: bare SS battle_position（亦处理_extract_misc_atoms中atoms为空的情况）
        # 注意顺序：'里侧守备表示特殊召唤' 必须在 '守备表示特殊召唤' 之前检测
        if atoms:
            if '里侧守备表示特殊召唤' in text:
                atoms[-1].battle_position = BattlePosition.FACEDOWN_DEFENSE
            elif '守备表示特殊召唤' in text:
                atoms[-1].battle_position = BattlePosition.FACEUP_DEFENSE
            elif '攻击表示特殊召唤' in text:
                atoms[-1].battle_position = BattlePosition.FACEUP_ATTACK

    if 'SPIN' not in existing:
        if re.search(r'(?:回到|返回)(?:对方|持有者)?卡组', text):
            atoms.append(AtomEffect(type='SPIN', base_value=1.5))

    if 'BOUNCE' not in existing and 'BOUNCE_MASS' not in existing:
        # P56-ARCH-2 修复：BOUNCE需要"回到手卡"的上下文中有"对方"说明是对方卡
        m = re.search(r'(?:对方.{0,10}|.{0,10}对方).{0,15}(?:回到|返回|弹回).{0,8}手卡', text)
        if not m:
            m = re.search(r'(?:回到|返回|弹回).{0,8}手卡', text)
            if m:
                # 检查"对方"是否在回到手卡的附近（20字内），而非散落在文本别处
                nearby = text[max(0, m.start()-20):m.end()+10]
                if '对方' not in nearby:
                    m = None  # 不匹配——"对方"与"回到手卡"无关
        if m:
            atoms.append(AtomEffect(type='BOUNCE', base_value=1.3, target_owner=TargetOwner.OPPONENT))

    # BARE_MILL: "送去墓地" 从卡组 无"对方"上下文
    # 排除更精确的 MILL_DECK_EXACT（已精确匹配字段/卡名）以避免重复计数
    if 'MILL_DECK_TOP' not in existing and 'MILL_DECK_EXACT' not in existing:
        if re.search(r'从卡组.{0,15}(?:送去墓地|送入墓地)', text):
            atoms.append(AtomEffect(type='MILL_DECK_TOP', base_value=0.6))


# ===== P57-FIX-2: 效果副作用自毁提取 =====

def _extract_self_destruct_consequence(atoms: list, text: str, card):
    """提取"那之后，这张卡破坏"——post-success self-destruct
    
    框架指定的精确正则：
    - 那之后，这张卡破坏
    - 那之后，那些怪兽破坏  
    - 发动后这张卡破坏
    - 那之后，这张卡破坏，对方不能...
    P??-FIX: 自身从怪兽区域送去墓地——「怪兽区域的这张卡送去墓地」
    这种自身送去墓地的效果是主动进入墓地以触发墓地效果的机制，
    与SEND_TO_GY（对方去除）不同，归类为自身后果式自毁。
    """
    patterns = [
        r'那之后[,，]这张卡破坏',
        r'那之后[,，]那些怪兽破坏',
        r'发动后这张卡破坏',
        r'那之后[,，]这张卡破坏[,，]',
        # P62: 触发条件自毁——[条件]的场合发动。这张卡破坏
        r'的场合发动[。．.]这张卡破坏',
    ]
    for pat in patterns:
        if re.search(pat, text):
            # 确认主语为C自身（避免误判"那些怪兽破坏"为主动DESTROY）
            if '这张卡' in pat or ('这张卡' in text[:text.find('破坏')] if '破坏' in text else True):
                atoms.append(AtomEffect(
                    type='SELF_DESTRUCT_AS_CONSEQUENCE',
                    base_value=-1.5,
                    self_destruct_consequence=True,
                    data_source_layer='L0_TEXT_EXTRACTABLE'
                ))
                return
    # P??-FIX: 自身从怪兽区域/场上送去墓地（非破坏）
    # 匹配「怪兽区域的这张卡送去墓地」「怪兽区的这张卡送去墓地」等句式
    # 这是卡片主动从场上送入墓地以触发墓地效果的自毁机制，区别于SEND_TO_GY（对方去除）。
    # 排除条件：
    #   ① 非cost语境（才能发动不在文本中）
    #   ② 非从卡组/手卡/墓地来源的送墓（这些由MILL/RECOVER等模式处理）
    #   ③ 非被动触发条件（送去墓地后面跟的场合/時/时属于条件描述）
    _self_send_m = re.search(
        r'(?:怪兽区域|怪兽区|场上)[^。，\n]{0,30}这张卡送去墓地(?!的(?:场合|時)|时)',
        text
    )
    if _self_send_m and '才能发动' not in text:
        # 确认不是从卡组/手卡/墓地的来源送墓（这些由MILL/RECOVER等模式处理）
        if not re.search(r'(?:从卡组|从手卡|从墓地)', text):
            atoms.append(AtomEffect(
                type='SELF_DESTRUCT_AS_CONSEQUENCE',
                base_value=-1.5,
                self_destruct_consequence=True,
                data_source_layer='L0_TEXT_EXTRACTABLE'
            ))
            return

    # P??-FIX: 自身在特定阶段/时机送去墓地——「这张卡在结束阶段时送去墓地」等句式
    # 不要求"场上"前缀，通过"在[时机]"短语隐含场上位置
    # 例：光神机-轰龙(95701283) "这张卡在结束阶段时送去墓地"
    _self_send_phase = re.search(
        r'这张卡[^。，\n]{0,30}?在[^。，\n]{0,40}?送去墓地(?!的(?:场合|時)|时)',
        text
    )
    if _self_send_phase and '才能发动' not in text:
        if not re.search(r'(?:从卡组|从手卡|从墓地)', text):
            atoms.append(AtomEffect(
                type='SELF_DESTRUCT_AS_CONSEQUENCE',
                base_value=-1.5,
                self_destruct_consequence=True,
                data_source_layer='L0_TEXT_EXTRACTABLE'
            ))
            return


# ===== P56-FIX-2: RETURN_TO_DECK 位置子类型标记 =====

def _annotate_return_position(atoms: list, text: str):
    """为 RETURN_TO_DECK 类型原子标记精确位置子类型
    
    框架指定的精确正则：
    - 回到卡组最上面 / 返回卡组最上方 / 在卡组最上面放置 → TOP (×0.75)
    - 回到卡组最下面 / 返回卡组最下方 → BOTTOM (×0.45)
    - 无位置修饰 → RANDOM (×0.60)
    """
    from model.card import ReturnPosition
    for atom in atoms:
        if atom.type in ('SPIN', 'SPIN_TO_BOTTOM', 'RETURN_TO_EXTRA_DECK', 'RECOVER_TO_DECK'):
            if re.search(r'回到(?:自己|对方|持有者)?卡组最上面|返回(?:自己|对方|持有者)?卡组最上方|放回(?:自己|对方|持有者)?卡组最上面|弹回(?:自己)?(?:的)?卡组最上面|在卡组最上面放置', text):
                atom.return_position = ReturnPosition.TOP
            elif re.search(r'回到(?:自己|对方|持有者)?卡组最下面|返回(?:自己|对方|持有者)?卡组最下方|放回(?:自己|对方|持有者)?卡组最下面|放回(?:自己|对方|持有者)?卡组最下方', text):
                atom.return_position = ReturnPosition.BOTTOM
                if atom.type == 'SPIN':
                    atom.type = 'SPIN_TO_BOTTOM'
            elif re.search(r'(?:回到|返回|放回|弹回)(?:自己|对方|持有者)?卡组(?!最)', text):
                atom.return_position = ReturnPosition.RANDOM


# ===== P56-ARCH-4: L0/L1/L2透明度标记后处理 =====

_ATOM_SOURCE_LAYERS: dict[str, str] = {
    # L0: 直接从C的效果文本机械提取
    "DRAW_PURE": "L0_TEXT_EXTRACTABLE", "SEARCH_EXACT_NAME": "L0_TEXT_EXTRACTABLE",
    "DESTROY": "L0_TEXT_EXTRACTABLE", "BANISH": "L0_TEXT_EXTRACTABLE",
    "NEGATE_EFFECT_AND_DESTROY": "L0_TEXT_EXTRACTABLE",
    "SS_FROM_DECK": "L0_TEXT_EXTRACTABLE", "SS_FROM_GY": "L0_TEXT_EXTRACTABLE",
    "SS_SELF_FROM_HAND": "L0_TEXT_EXTRACTABLE", "SS_TOKEN": "L0_TEXT_EXTRACTABLE",
    "LP_DAMAGE": "L0_TEXT_EXTRACTABLE", "LP_RECOVER": "L0_TEXT_EXTRACTABLE",
    "ATK_GAIN": "L0_TEXT_EXTRACTABLE", "DEF_GAIN": "L0_TEXT_EXTRACTABLE",
    "TARGET_IMMUNE": "L0_TEXT_EXTRACTABLE", "EFFECT_DESTROY_IMMUNE": "L0_TEXT_EXTRACTABLE",
    "DESTROY_SUBSTITUTE": "L0_TEXT_EXTRACTABLE",
    "PLACE_IN_PENDULUM_ZONE": "L0_TEXT_EXTRACTABLE",
    "DESTROY_SUBSTITUTE_SEND_SELF": "L0_TEXT_EXTRACTABLE",
    "DESTROY_SUBSTITUTE_TRIBUTE_SELF": "L0_TEXT_EXTRACTABLE",
    "DESTROY_SUBSTITUTE_BANISH_SELF": "L0_TEXT_EXTRACTABLE",
    "DESTROY_SUBSTITUTE_DETACH": "L0_TEXT_EXTRACTABLE",
    "LEVEL_MODULATION": "L0_TEXT_EXTRACTABLE",
    "ATTRIBUTE_GRANT_ALL": "L0_TEXT_EXTRACTABLE",
    "ATTRIBUTE_CHANGE": "L0_TEXT_EXTRACTABLE",    # 补充24
    "RACE_GRANT": "L0_TEXT_EXTRACTABLE",
    "RACE_GRANT_ALL": "L0_TEXT_EXTRACTABLE",
    "RACE_CHANGE": "L0_TEXT_EXTRACTABLE",          # 补充24

    # L1: 通过D扫描重新计算
    "META_SPELL_SPEED_UPGRADE": "L1_D_COMPUTABLE",
    "META_PROTECTION_GRANT": "L1_D_COMPUTABLE",
    "META_ATK_DEF_AURA": "L1_D_COMPUTABLE",
    "META_COUNTER_PROTECTION": "L1_D_COMPUTABLE",
    "META_ACTIVATION_TIMING_EXPAND": "L1_D_COMPUTABLE",
    "COUNTER_PLACE": "L1_D_COMPUTABLE",
    # L2: 基于环境元知识的估算
    "LP_DAMAGE_EQUAL_TO_ATK": "L2_ENV_ESTIMATED",
    "OPPONENT_DRAW": "L2_ENV_ESTIMATED",
    "DICE_ROLL": "L2_ENV_ESTIMATED",
    "COIN_TOSS": "L2_ENV_ESTIMATED",
}

def annotate_data_source(atoms: list) -> list:
    """后处理：为原子标记数据来源层级"""
    from model.card import AtomEffect
    for atom in atoms:
        if isinstance(atom, AtomEffect) and atom.data_source_layer == "L0_TEXT_EXTRACTABLE":
            atom.data_source_layer = _ATOM_SOURCE_LAYERS.get(atom.type, "L0_TEXT_EXTRACTABLE")
    return atoms


def _annotate_source_locations_and(text: str, atoms: list) -> None:
    """P44-GAP-3C: 检测"各"AND来源模式，标记source_locations_and

    当效果文本包含"从手卡·卡组·墓地各把1只"等AND关系来源描述时，
    将对应原子的source_locations_and标记为True。
    """
    # 对应spec中的"各"提取正则：`从.{0,30}各.{0,5}(把|将)`
    if not re.search(r'从.{0,30}各.{0,5}(?:把|将)', text):
        return
    for atom in atoms:
        if isinstance(atom, AtomEffect) and len(atom.source_locations) >= 2:
            atom.source_locations_and = True
