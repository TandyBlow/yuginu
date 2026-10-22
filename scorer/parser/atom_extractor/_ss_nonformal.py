"""_ss_nonformal — 由 _ss.py 拆出: 非正规特召(复合来源/个体来源/隐式来源/自身特召/衍生物/表示形式)"""

import re
from model.card import AtomEffect, Rider, BattlePosition, TargetOwner

def _extract_ss_nonformal(atoms: list[AtomEffect], text: str, card,
                           scopes, condition_text: str = ""):
    """提取非正规召唤原子：复合来源→个体来源→隐式来源→自身特召→衍生物→表示形式"""
    # 非正规召唤 — 复合来源检测
    _has_formal_summon_in_text = bool(re.search(r'融合召唤|同调召唤|超量召唤|链接召唤|连接召唤|仪式召唤|灵摆召唤', text))
    # P??-FIX: 复合来源须主语非自身——"这张卡从手卡·墓地特殊召唤"是自身特召(走下方
    # SS_SELF_* 分支)，此处从(手卡|卡组|墓地|除外)[·・]复合来源仅指召唤"其他"卡。
    _self_lead = re.compile(r'(?:这张卡|此卡).{0,15}从[^。，\n]{0,10}(?:手卡|卡组|墓地|除外)[·・]')
    if not _has_formal_summon_in_text and not _self_lead.search(text):
        _combined_ss = re.search(r'(?:从|自己的).{0,20}(?:手卡|卡组|墓地|除外)[·・].{0,40}特殊召唤', text)
    else:
        _combined_ss = None
    _combined_source_handled = False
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

    # 非正规召唤 — 按来源区分（仅在复合来源未处理时执行）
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
            source_locs = {"HAND"}
            if re.search(r'从手卡[·・]卡组', text):
                source_locs.add("DECK")
            atoms.append(AtomEffect(type="SS_FROM_HAND", base_value=1.0, source_locations=source_locs, scopes_groups=scopes, rider=rider))

    # 隐式GY来源——通过"以...墓地...为对象"目标从句推断
    if not _combined_source_handled and not any(a.type.startswith('SS_') for a in atoms):
        if '特殊召唤' in text:
            _ss_ctx = (condition_text + ' ' + text) if condition_text else text
            if re.search(r'以.{0,40}墓地.{0,50}为对象.{0,70}特殊召唤', _ss_ctx):
                rider = Rider.RIDER_IGNORE_SUMMON_COND if '无视召唤条件' in text else None
                atoms.append(AtomEffect(type="SS_FROM_GY", base_value=2.0, source_locations={"GY"}, scopes_groups=scopes, rider=rider))
    # 隐式GY来源(逆向)——通过"从...墓地...以...为对象...特殊召唤"结构推断
    if not _combined_source_handled and not any(a.type.startswith('SS_') for a in atoms):
        if '特殊召唤' in text:
            _ss_ctx = (condition_text + ' ' + text) if condition_text else text
            if re.search(r'从(?:自己)?墓地.{0,80}以.{0,60}为对象.{0,80}特殊召唤', _ss_ctx):
                rider = Rider.RIDER_IGNORE_SUMMON_COND if '无视召唤条件' in text else None
                _ss_sources = {"GY"}
                if '除外' in _ss_ctx:
                    _ss_sources.add("BANISH")
                atoms.append(AtomEffect(type="SS_FROM_GY", base_value=2.0, source_locations=_ss_sources, scopes_groups=scopes, rider=rider))
    # 隐式Pendulum Zone来源
    if not _combined_source_handled and not any(a.type.startswith('SS_') for a in atoms):
        if '特殊召唤' in text:
            _ss_ctx = (condition_text + ' ' + text) if condition_text else text
            if re.search(r'以.{0,40}灵摆区域.{0,50}为对象.{0,70}特殊召唤', _ss_ctx):
                rider = Rider.RIDER_IGNORE_SUMMON_COND if '无视召唤条件' in text else None
                atoms.append(AtomEffect(type="SS_FROM_GY", base_value=1.1, source_locations={"FIELD"}, scopes_groups=scopes, rider=rider))
    # 隐式魔法与陷阱区域来源
    if not _combined_source_handled and not any(a.type.startswith('SS_') for a in atoms):
        if '特殊召唤' in text:
            _ss_ctx = (condition_text + ' ' + text) if condition_text else text
            if re.search(r'以.{0,40}(?:魔法与陷阱区域|魔陷区域|魔法＆陷阱区域|魔法&陷阱区域).{0,50}为对象.{0,70}特殊召唤', _ss_ctx):
                rider = Rider.RIDER_IGNORE_SUMMON_COND if '无视召唤条件' in text else None
                atoms.append(AtomEffect(type="SS_FROM_GY", base_value=1.1, source_locations={"FIELD"}, scopes_groups=scopes, rider=rider))
    # 隐式GY来源——通过"选...怪兽特殊召唤"结构推断
    if not _combined_source_handled and not any(a.type.startswith('SS_') for a in atoms):
        if '特殊召唤' in text:
            _ss_ctx = (condition_text + ' ' + text) if condition_text else text
            if re.search(r'选[^。，\n]{0,40}特殊召唤', _ss_ctx) and \
               (re.search(r'从场上离开', condition_text or '') or \
                re.search(r'从场上离开', card.cdesc or '')):
                rider = Rider.RIDER_IGNORE_SUMMON_COND if '无视召唤条件' in text else None
                atoms.append(AtomEffect(type="SS_FROM_GY", base_value=1.5, source_locations={"GY"}, scopes_groups=scopes, rider=rider))
    # 装备怪兽卡再特殊召唤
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
    # 自身特召（无来源修饰词）
    if not re.search(r'(?:这张卡|此卡).{0,15}(?:从手卡|可以).{0,10}特殊召唤', text) and \
       re.search(r'(?:这张卡|此卡)[^。]{0,50}特殊召唤', text):
        if re.search(r'(?:这张卡|此卡).{0,15}特殊召唤(?:·反转(?:召唤)?)?(?:成功)?(?:的?场合|的?場合|时|時|した|する|之际|际|の?際)', text):
            pass
        elif re.search(r'不能[^，。\n]{0,30}特殊召唤', text):
            pass
        else:
            rider = Rider.RIDER_IGNORE_SUMMON_COND if '无视召唤条件' in text else None
            if '墓地' in text or ('破坏' in text and '特殊召唤' in text):
                atoms.append(AtomEffect(type="SS_SELF_FROM_GY", base_value=1.5, source_locations={"GY"}, scopes_groups=scopes, rider=rider))
            elif '除外' in text:
                atoms.append(AtomEffect(type="SS_SELF_FROM_BANISH", base_value=1.8, source_locations={"BANISH"}, scopes_groups=scopes, rider=rider))
            else:
                atoms.append(AtomEffect(type="SS_SELF_FROM_HAND", base_value=0.8, source_locations={"HAND"}, scopes_groups=scopes, rider=rider))

    # Token / 衍生物
    if '衍生物' in text or 'token' in text.lower():
        qty = int(m.group(1)) if (m := re.search(r'(\d+)只', text)) else 1
        token_value = 1.3
        target_owner = TargetOwner.SELF
        if re.search(r'在双方场上', text) or re.search(r'各自.*?只', text):
            token_value = 1.3 + (-0.5 * 0.8)
            target_owner = TargetOwner.BOTH
        elif re.search(r'在对方场上', text):
            token_value = -0.5 * 0.8
            target_owner = TargetOwner.OPPONENT
        token_level = 0
        level_m = re.search(r'[星L星](\d+)', text) or \
                  re.search(r'Level[\s:]*?(\d+)', text, re.I) or \
                  re.search(r'Lv\.?\s*(\d+)', text, re.I) or \
                  re.search(r'レベル[\s:]*?(\d+)', text)
        if level_m:
            token_level = int(level_m.group(1))
        atoms.append(AtomEffect(type="SS_TOKEN", base_value=token_value * qty, quantity=qty,
                                scopes_groups=scopes, target_owner=target_owner,
                                token_level=token_level))

    # 守备表示特召
    if '里侧守备表示特殊召唤' in text and atoms:
        atoms[-1].battle_position = BattlePosition.FACEDOWN_DEFENSE
    elif '守备表示特殊召唤' in text and atoms:
        atoms[-1].battle_position = BattlePosition.FACEUP_DEFENSE
    elif '攻击表示特殊召唤' in text and atoms:
        atoms[-1].battle_position = BattlePosition.FACEUP_ATTACK
