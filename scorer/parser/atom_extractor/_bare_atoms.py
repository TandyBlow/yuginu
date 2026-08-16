"""_bare_atoms — 由 atom_extractor.py 拆出"""

import re
from model.card import (
    Card, AtomEffect, ScopeCondition, Rider, BattlePosition, TargetOwner,
)
from parser.scope_extractor import extract_scope
from parser.anaphoric_resolver import resolve_anaphoric_references, extract_antecedent_scope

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
        # 2026-08-16 修复: "这张卡/此卡...加入手卡" 是自回收（回手），非检索。
        # 白银之城的狂时钟②"这张卡加入手卡或特殊召唤"被误判 SEARCH_ANY_CARD。
        # 仅限"这张卡/此卡"自回手（避免"场上的/那只"弹回对方手卡的 BOUNCE 语境误伤）。
        _recover_m = re.search(r'(?:这张卡|此卡).{0,15}加入(?:自己)?手卡', text)
        if _recover_m and not any(t and t.startswith('RECOVER') for t in existing):
            _src = set()
            _near = text[max(0, _recover_m.start() - 30):_recover_m.end() + 10]
            if '墓地' in _near:
                _src.add('GY')
            if '除外' in _near:
                _src.add('BANISH')
            if '场上' in _near:
                _src.add('FIELD')
            atoms.append(AtomEffect(type='RECOVER_TO_HAND', base_value=1.5, source_locations=_src))
        elif (not any(t and t.startswith('RECOVER') for t in existing)
              and re.search(r'(?:加入(?:自己)?手卡|加入到手卡|拿回手卡)', text) and '从卡组' not in text):
            # RECOVER 已存在（"从墓地...加入手卡"等）时不再补假 SEARCH——圣光之宣告者
            # "那只怪兽加入手卡"（回收）重复误判 SEARCH_ANY_CARD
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
                    if '不能通常召唤' in card.cdesc:
                        _src_locs.add('HAND')
                    # P??-FIX: 使用「卡名」特殊召唤→特殊召唤怪兽隐含来源手卡
                    # YGO规则：使用「卡名」特殊召唤是仪式怪兽或特殊召唤怪兽的召唤条件，
                    # 此类怪兽默认从手卡特殊召唤（如骷髅骑手99721536）
                    if re.search(r'使用\u300c[^\u300d]+\u300d[^。\n]{0,30}?特殊召唤', _nearby):
                        _src_locs.add('HAND')
                    if not _src_locs and card.cdesc and re.search(r'使用\u300c[^\u300d]+\u300d[^。\n]{0,30}?特殊召唤', card.cdesc):
                        _src_locs.add('HAND')
                # P??-FIX(80551130): 当effect_text中找不到来源关键词时，检查condition_text
                # 同时也检查卡片完整effect_text（_strip_preamble移除的"以...除外...为对象"等条件句
                # 会导致来源"BANISH"信息丢失）
                if not _src_locs and card.cdesc:
                    _ss_pos_full = card.cdesc.find('特殊召唤')
                    if _ss_pos_full >= 0:
                        _nearby_full = card.cdesc[max(0, _ss_pos_full - 100):_ss_pos_full + 10]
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
