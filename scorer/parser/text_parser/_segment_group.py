"""_segment_group — 由 text_parser.py 拆出"""

import re
from typing import Dict, List, Optional
from model.card import (
    Card, CardType, MonsterType, SpellType, Effect, TriggerCondition,
    FrequencyRestriction, ActivationSource, AtomEffect, MetaEffectType,
    OptionalAlternativeActivationCost, ConditionalChoiceUpgrade,
    ConditionalEffectGrant, CostAtom, MaterialCondition, MaterialConditionType,
    ScopeCondition,
    SummonMaterialCondition,
    RelationalConstraint, RelationalConstraintType,
    MaterialRequirement,
)
T = TriggerCondition  # shorthand

from ._effect import _parse_single_effect
from parser.atom_extractor import extract_atoms
from parser.trigger_detector import detect_trigger

def _segment_text(card: Card, text: str) -> List[Effect]:

    """按编号/CHOOSE_ONE/此外分段"""

    if not text.strip():

        return []

    # 1) 先按编号①-⑳切分（仅匹配带冒号的编号——避免把效果文本内的引用编号也切开）
    # 例："②：这张卡的①的方法特殊召唤时才能发动。"中的①是引用，不切开

    segments = re.split(r'(?=[\u2460-\u2473][：:])', text)

    segments = [s.strip() for s in segments if s.strip()]

    # 无编号时尝试"此外"分段

    # re.split 在无匹配时返回 [text]（非空列表），故不依赖 not segments

    if not any(re.match(r'[\u2460-\u2473][：:]', s) for s in segments):

        parts = re.split(r'此外[，。]', text)

        if len(parts) > 1:

            # P??-FIX: 检查"此外"前的部分是否仅为发动cost/条件（无实际效果动作）

            # 若仅含cost动作+才能发动，且无效果结果关键词，则合并为一个效果

            # 典型：烈焰加农炮-三叉戟式(21420702) — "把自己场上XX送去墓地才能发动。此外，..."

            _pre_text = parts[0].strip()

            # cost-only sentence patterns: actions that affect the player's own cards as activation cost

            _cost_action_re = re.compile(

                r'(?:支付[^。]*?基本分'

                r'|(?:把|让|将)自己[^。]*?(?:送去墓地|解放|除外|丢弃|破坏|回到|支付)'

                r'|(?:把|让|将)(?:自己)?[^。，]*?(?:手卡|卡组|墓地)[^。，]*?(?:送去墓地|解放|除外|丢弃|破坏|回到|支付)'

                r'|从(?:自己)?[^。]*?(?:手卡|卡组|墓地|场上)[^。]*?(?:送去墓地|解放|除外|丢弃|破坏|支付|回到)'

                r')'

            )

            # effect result keywords: actions that target opponent or generate advantage

            _effect_action_re = re.compile(

                r'(?:给与[^。]*?(?:对方|对手)'

                r'|(?:对方|对手)[^。]*?(?:破坏|除外|丢弃|抽|特殊召唤|无效|加入)'

                r'|抽[卡\d]|加入手卡'

                r'|特殊召唤[^。，]*?$'

                r')'

            )

            _is_preamble = (

                bool(re.search(r'才能发动[。，]?\s*$', _pre_text))

                and bool(_cost_action_re.search(_pre_text))

                and not _effect_action_re.search(_pre_text)

            )

            if _is_preamble:

                segments = [text.strip()]  # 合并所有部分为一个效果

            else:

                segments = [p.strip() for p in parts if p.strip()]

                # P??-FIX: Split "此外" segments containing mixed IGNITION + TRIGGER
                # sentences (e.g. "1回合1次，LP恢复。场上...的场合，效果。")
                _refined = []
                for seg in segments:
                    subs = [s.strip() for s in seg.split('。') if s.strip()]
                    if len(subs) > 1:
                        # Detect independent IGNITION sentence followed by TRIGGER sentence
                        split_indices = set()
                        for i in range(len(subs) - 1):
                            if ('1回合1次' in subs[i] and '的场合' in subs[i+1]
                                and not subs[i+1].startswith('这个效果')
                                and not subs[i+1].startswith('那个效果')
                                # Don't split when the '的场合' clause is a conditional branch
                                # checking the result of the preceding action (e.g.
                                # '翻开的卡之中有...的场合' after a '翻开' action).
                                # These are part of the same IGNITION effect, not
                                # independent TRIGGER effects.
                                and not (
                                    '翻开' in subs[i]
                                    and subs[i+1].startswith('翻开的卡')
                                    and '之中' in subs[i+1]
                                )):
                                split_indices.add(i)
                        if split_indices:
                            current = subs[0]
                            for i in range(1, len(subs)):
                                if i - 1 in split_indices:
                                    _refined.append(current)
                                    current = subs[i]
                                else:
                                    current += '。' + subs[i]
                            _refined.append(current)
                            continue
                    _refined.append(seg)
                segments = _refined

    if not segments and text:

        segments = [text]

    effects: List[Effect] = []

    for idx, seg in enumerate(segments):

        # CHOOSE_ONE 检测："从以下选择N个...发动/适用/使用"
        # 允许"效果"缺失（"从以下选择1个"而非"从以下效果中选择1个"）
        # 允许"选择N个"与"发动/适用/使用"之间隔最多 30 字符（如霍丽苏"选择1个，把那属性...发动"）
        choose = re.search(r'从以下(?:的?效果?中?)?(?:选择|选)(\d+)个.{0,30}?(?:发动|适用|使用)', seg)

        has_bullets = bool(re.search(r'[●\*]', seg))

        if has_bullets and choose:

            bullet_effects = _parse_choose_one(card, seg, choose)

            for e in bullet_effects:

                e.id = len(effects) + 1

                effects.append(e)

        elif has_bullets:

            bullet_effects = _parse_bullets(card, seg)

            for e in bullet_effects:

                e.id = len(effects) + 1

                effects.append(e)

        else:
            # §2.6 规则8: ConditionalEffectGrant（P35新增·GAP-CRITICAL修复）
            # 检测素材条件解锁模式："这张卡有「XX」在作为超量素材的场合，得到以下效果"
            ceg_match = re.search(
                r'这张卡有「([^」]+)」在作为超量素材的场合，得到以下效果[。．.](.*)',
                seg, re.DOTALL
            )
            if not ceg_match:
                # 日文模式
                ceg_match = re.search(
                    r'このカードが「([^」]+)」を(?:Ｘ|エクシーズ)素材としている場合、以下の効果を得る[。](.*)',
                    seg, re.DOTALL
                )
            if not ceg_match:
                # 英文模式
                ceg_match = re.search(
                    r'If this card has "([^"]+)" as (?:Xyz )?material, it gains the following effect\. (.*)',
                    seg, re.DOTALL
                )
            if not ceg_match:
                # 被动语态变体："持有「XX」作为超量素材的这张卡得到以下效果"
                ceg_match = re.search(
                    r'持有「([^」]+)」作为超量素材的这张卡得到以下效果[。．.](.*)',
                    seg, re.DOTALL
                )
            if not ceg_match:
                # 融合素材条件解锁变体："这张卡有「XX」在作为融合素材的场合"
                ceg_match = re.search(
                    r'这张卡有「([^」]+)」在作为融合素材的场合[，,](.*)',
                    seg, re.DOTALL
                )
            if ceg_match:
                card_name = ceg_match.group(1).strip()
                post_text = ceg_match.group(2).strip()
                # 将"得到以下效果"之后的文本拆分为独立Effect
                granted_eff = _parse_single_effect(card, post_text, idx + 1)
                if granted_eff:
                    granted_eff.conditional_effect_grant = ConditionalEffectGrant(
                        material_condition=MaterialCondition(
                            type=MaterialConditionType.HAS_SPECIFIC_MATERIAL,
                            card_name=card_name,
                            location="ATTACHED_AS_XYZ_MATERIAL",
                            is_continuous_check=True,
                        ),
                        granted_effect_ref=granted_eff.id if granted_eff else None,
                        P_material_satisfied=0.50,  # 默认中等概率
                    )
                    granted_eff.id = len(effects) + 1
                    effects.append(granted_eff)
            else:
                e = _parse_single_effect(card, seg, idx + 1)
                if e:
                    e.id = len(effects) + 1
                    effects.append(e)

    return effects


def _parse_choose_one(card: Card, text: str, choose_match) -> List[Effect]:
    # §2.6 规则9/P45新增·GAP-1修复: ●bullet CHOOSE_ONE——多选一子Effect
    # 每个●子项视为一个独立子Effect，frequency_restriction强制设为CHOOSE_ONE_PER_TURN
    # ICP聚合时取max(各子项ICP)而非求和
    bullets = re.findall(r'[●\*](.+?)(?=[●\*]|$)', text, re.DOTALL)

    if not bullets:

        return _parse_numbered(card, text)

    preamble_ignition = bool(re.search(r'(?:才能|可以).{0,40}(?:发动|适用|使用)', text))

    # 检查前导文本（●子弹之前的部分）是否有非IGNITION触发条件
    _preamble_text = re.split(r'[●\*]', text)[0].strip()
    _preamble_tc = detect_trigger(_preamble_text, card) if _preamble_text else T.UNKNOWN

    effects = []

    # 使用固定group_id标记同属一个CHOOSE_ONE组的子Effect
    from model.card import FrequencyRestriction
    choose_one_group_id = id(text)  # 以text内存地址作为组标识，同段子弹共享同一组ID
    for i, bt in enumerate(bullets):

        e = _parse_single_effect(card, bt.strip(), i + 1)

        if e:

            if e.trigger_condition == T.UNKNOWN and preamble_ignition:

                e.trigger_condition = T.IGNITION
            elif e.trigger_condition == T.UNKNOWN and _preamble_tc not in (T.UNKNOWN, T.IGNITION):
                e.trigger_condition = _preamble_tc
            # P45强制设置: CHOOSE_ONE子Effect的频率限制
            e.frequency_restriction = FrequencyRestriction.CHOOSE_ONE_PER_TURN
            e.choose_one_group_id = choose_one_group_id
            effects.append(e)

    return effects


def _parse_bullets(card: Card, text: str) -> List[Effect]:

    # §2.6 规则7/P20修复·新增: 检测●阈值分支——"●N张以上：效果"
    # 解析为 ConditionalAtomGroup 列表，存入单个 Effect.conditional_groups
    # P??-FIX: 扩展匹配 ●N张以下: 和 ●N至M张: 模式

    # 匹配 ●N张以上 / ●N张以下 / ●N至M张 / ●N张 的阈值分支模式
    bullet_matches = list(re.finditer(
        r'[●\*](\d+)(?:至(\d+))?张(?:以上|以下)?[：:](.+?)(?=[●\*]|$)',
        text, re.DOTALL
    ))

    if bullet_matches:

        from model.card import ConditionalAtomGroup, ThresholdSource
        from parser.atom_extractor import extract_atoms

        # 前段文本：第一个●/*之前的内容（含"那之后"之前的部分）
        preceding_text = re.split(r'[●\*]', text)[0] if re.search(r'[●\*]', text) else text

        groups = []
        for m in bullet_matches:
            threshold_str = m.group(1)
            threshold_max_str = m.group(2)
            bt = m.group(3)
            full_match_text = m.group(0)

            threshold = int(threshold_str)
            threshold_max = int(threshold_max_str) if threshold_max_str else None

            # 确定比较方式
            comparator = "gte"  # 默认 ≥
            if threshold_max is not None:
                comparator = "range"  # N至M张 (N ≤ count ≤ M)
            elif '以下' in full_match_text:
                comparator = "lte"    # N张以下 (count ≤ N)

            atoms = extract_atoms(bt.strip(), card)
            has_optional = '可以' in bt
            # 阈值来源推断：检查前段文本（"那之后"之前），而非子弹文本
            threshold_source = ThresholdSource.PRECEDING_COUNT
            if '破坏' in preceding_text:
                threshold_source = ThresholdSource.PRECEDING_DESTROY_COUNT
            elif '特殊召唤' in preceding_text:
                threshold_source = ThresholdSource.PRECEDING_SPECIAL_SUMMON_COUNT
            elif '送去墓地' in preceding_text:
                threshold_source = ThresholdSource.PRECEDING_SENT_TO_GY_COUNT
            groups.append(ConditionalAtomGroup(
                threshold=threshold,
                threshold_max=threshold_max,
                comparator=comparator,
                atoms=atoms,
                has_optional=has_optional,
                threshold_source=threshold_source,
            ))

        e = _parse_single_effect(card, text, 1)
        if e:
            e.conditional_groups = groups
            # 原子效果移至conditional_groups，但同时存入e.atoms
            # 使len(e.atoms)等检查能正确感知到原子存在，避免ANOMALY_EMPTY_ATOMS
            e.atoms = []
            for _g in groups:
                e.atoms.extend(_g.atoms)
            return [e]
        return []

    # 普通●bullet（无阈值）

    bullets = re.findall(r'[●\*](.+?)(?=[●\*]|$)', text, re.DOTALL)

    if not bullets:

        return _parse_numbered(card, text)

    # P??-FIX: 描述性子弹检测——当子弹仅为条件/类型说明（非独立效果）时，
    # 合并整个文本为一个效果，避免因子弹被拆分为独立效果而丢失前文效果原子。
    # 如「星宵龙转（6278008）」的子弹只是对特殊召唤条件的类型说明，
    # 而实际效果动作（特殊召唤、回额外卡组）均在前文中。
    _preamble_text2 = re.split(r'[●\*]', text)[0].strip()

    # P??-FIX: 条件描述性子弹检测——当前导文本含"以下条件"时，
    # 子弹为条件说明而非独立效果（如"娱乐决斗（19162134）"的条件型效果）
    # 合并整个文本为一个效果
    if re.search(r'以下条件', _preamble_text2):
        _e = _parse_single_effect(card, text, 1)
        if _e:
            if _e.trigger_condition == T.UNKNOWN:
                _e.trigger_condition = T.IGNITION
            return [_e]

    # P??-FIX: 选择列表描述性子弹检测——当前导文本含"选以下的"时，
    # 子弹为选择列表项而非独立效果（如"七皇升格(23153227)"的选择列表）
    # 合并整个文本为一个效果
    if re.search(r'选以下的', _preamble_text2):
        _e = _parse_single_effect(card, text, 1)
        if _e:
            if _e.trigger_condition == T.UNKNOWN:
                _e.trigger_condition = T.IGNITION
            return [_e]

    # P??-FIX: 条件分支描述性子弹检测——当主效果前导文本含"以下效果适用"时，
    # 子弹为条件分支描述而非独立效果（如"洗脑解放"的持有者分支效果）。
    # 类似"以下条件"和"选以下的"，合并整个文本为一个效果，使原子提取器
    # 能看到完整上下文（如前导句中的"对方"关键词用于TAKE_CONTROL判定）。
    if re.search(r'以下效果(?:各自)?适用|以下效果的适用', _preamble_text2):
        _e = _parse_single_effect(card, text, 1)
        if _e:
            if _e.trigger_condition == T.UNKNOWN:
                _e.trigger_condition = T.IGNITION
            return [_e]

    _has_activation = bool(re.search(r'才能发动|可以发动', _preamble_text2))

    # APF-FIX: 子弹描述性检测不再仅限 _has_activation——前导句为
    # 「以下效果各适用」等非发动句式时也应合并描述性子弹为一个效果。
    # 解决卡61822419「拥抱过咎的魔瞳」：3个●为效果说明而非独立效果。
    _any_independent = False
    for _bt in bullets:
        _bt_s = _bt.strip()
        # 独立效果子弹包含动作动词或来源标记
        if (re.search(r'(?:从卡组|从手卡|从墓地|从除外|从场上|从额外)', _bt_s)
            or re.search(r'(?:特殊召唤|加入手卡|抽卡|破坏|除外|无效化?|给与|回复|放置|盖放|通常召唤)', _bt_s)
            or re.search(r'把[^。，]*?(?:破坏|除外|无效|特殊召唤|加入|送去|回到|返回|放置|盖放)', _bt_s)
            or re.search(r'(?:作为代替|替代|当作|视为|上升|下降)', _bt_s)
            or re.search(r'可以将?[^。，]*?(?:特殊召唤|加入|破坏|除外)', _bt_s)
            or re.search(r'才能发动|可以发动|可以选择|可以适用', _bt_s)):
            _any_independent = True
            break
    if not _any_independent:
        # 所有子弹均为描述性——将整体文本作为一个效果处理
        _e = _parse_single_effect(card, text, 1)
        if _e:
            if _e.trigger_condition == T.UNKNOWN:
                _e.trigger_condition = T.IGNITION
            return [_e]

    preamble_ignition = bool(re.search(r'(?:才能|可以).{0,40}(?:发动|适用|使用)', text))
    # P62-FIX: Coin-toss/dice-roll outcome bullets — bullets like "\d+次(?:都是)?[表里]的场合"
    # are conditional outcomes of a single IGNITION activation, not independent trigger conditions.
    # Check if the preamble describes a coin-toss/dice-roll action, or if any bullet
    # matches a coin-flip outcome condition pattern.
    if not preamble_ignition:
        if re.search(r'(?:进行|掷|投掷|抛|猜).{0,10}硬币|掷骰子|骰子', text) or \
           re.search(r'\d+次(?:都是)?[表里]的场合', text):
            preamble_ignition = True

    # 检测前导段（首个●前的文本）的触发条件，用于子弹继承
    # 典型场景："这张卡在主要阶段反转的场合发动。以下效果各适用。" → ON_FLIP
    _preamble_tc = detect_trigger(_preamble_text2, card) if _preamble_text2 else T.UNKNOWN

    effects = []

    for i, bt in enumerate(bullets):

        e = _parse_single_effect(card, bt.strip(), i + 1)

        if e:

            # 子弹继承前导段的触发条件
            # 1) IGNITION优先：前导段含"才能发动/可以发动"且子弹UNKNOWN→IGNITION
            if e.trigger_condition == T.UNKNOWN and preamble_ignition:

                e.trigger_condition = T.IGNITION

            # 2) 非IGNITION触发继承：前导段有明确触发条件时覆盖所有子弹
            #    （子弹文本可能含"对方场上...特殊召唤"等导致误检测的效果动作描述词）
            elif _preamble_tc is not None and _preamble_tc not in (T.UNKNOWN, T.IGNITION):

                e.trigger_condition = _preamble_tc

            effects.append(e)

    # P??-FIX: 当bullet前导段含"得到以下效果"时，bullet是授予(rider)效果而非卡片自身效果。
    # 授予效果的成本由被授予的怪兽承担，从卡片ICP中清除以避免双重扣分。
    # 典型卡例：8778267「渗透融合」— ①融合召唤 + ●授予效果
    if re.search(r'得到以下效果|获得以下效果', _preamble_text2):
        for _e in effects:
            _e.costs = []

    # P??-FIX: 当bullet前导段含编号效果标记(①-⑳)且含发动关键词(才能发动/可以发动)时，
    # 前导段本身是独立效果（如「①：条件才能发动。[动作]」），不应因bullet独立而丢失。
    # 典型卡例：8778267「渗透融合」— ①融合召唤 + ●授予效果
    _pre_has_numbered = bool(re.match(r'[\u2460-\u2473][：:]', _preamble_text2))
    _pre_has_activation = bool(re.search(r'才能发动|可以发动', _preamble_text2))
    if _pre_has_numbered and _pre_has_activation:
        _pre_eff = _parse_single_effect(card, _preamble_text2, 0)
        if _pre_eff and _pre_eff.atoms:
            for _idx, _e in enumerate(effects):
                _e.id = _idx + 2
            _pre_eff.id = 1
            effects.insert(0, _pre_eff)

    return effects


def _parse_numbered(card: Card, text: str) -> List[Effect]:

    segments = re.split(r'(?=[\u2460-\u2473])', text)

    segments = [s.strip() for s in segments if s.strip()]

    if not segments and text:

        segments = [text]

    return [e for i, s in enumerate(segments)

            for e in [_parse_single_effect(card, s, i + 1)] if e]
