"""_ss — 由 atom_extractor.py 拆出"""

import re
from model.card import (
    Card, CardType, AtomEffect, ScopeCondition, Rider, BattlePosition, TargetOwner,
)
from parser.scope_extractor import extract_scope
from parser.anaphoric_resolver import resolve_anaphoric_references, extract_antecedent_scope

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
