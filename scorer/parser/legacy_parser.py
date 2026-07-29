"""
parser/legacy_parser.py — 旧卡文本回退解析器（P52-ARCH-3）
"""

import re
from model.card import Card, Effect, TriggerCondition, CostAtom


COST_VERB_PATTERNS: list[tuple[str, str, float]] = [
    # P52-ARCH-3 CostVerbPattern表 — §2.0 CostVerbPattern表（P52新增）
    # 送去墓地（永续魔陷专用型）
    (r'把自己场上.{0,10}(?:永续魔法|永续陷阱|魔法·陷阱).{0,10}送去墓地', "COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY", -2.0),
    # 送去墓地（泛用字段型）——旧卡变体支持「存在」可选 · 「送入墓地」变体
    (r'把自己场上(?:存在)?的.{0,30}(?:送去墓地|送入墓地)', "COST_SEND_TO_GY", -1.0),
    # 解放 / 作为祭品
    (r'(?:把自己场上|把(?:自己|对方)场上)(\d+)只怪兽(?:解放|作为祭品)', "COST_TRIBUTE", -2.0),
    # 丢弃
    (r'丢弃.{0,10}手卡', "COST_DISCARD", -2.5),
    (r'从手卡(?:把|将)(\d+)张卡?丢弃', "COST_DISCARD", -2.5),
    (r'(?:从手卡)?(?:把|将)(\d+)张手卡?送去墓地', "COST_SEND_TO_GY", -1.0),
    # 除外（从墓地）
    (r'(?:从自己|把)墓地的(\d+)张卡?除外', "COST_BANISH", -1.5),
    # 除外（从手卡）
    (r'(?:从手卡|把手卡)(\d+)张卡?除外', "COST_BANISH_FROM_HAND", -1.8),
    # 支付LP——含「生命值」变体
    (r'支付(\d+)(?:基本分|生命值)', "COST_LP", -0.0005),
    # LP减半
    (r'(?<!对方)基本分变成一半', "COST_SELF_LP_HALF", -4.0),
    # 解放自身
    (r'把这张卡解放', "COST_TRIBUTE_SELF", -1.0),
    # 破坏（自己场上）
    (r'把自己场上.{0,10}破坏', "COST_DESTROY_SELF", -3.0),
    # 送墓（手卡）——含「手卡·」变体（旧卡使用「·」而非「的」）
    (r'把手卡(?:·|的)这张卡送去墓地', "COST_SEND_SELF_TO_GY_FROM_HAND", -2.0),
    # 送墓（场上）
    (r'把场上的这张卡送去墓地', "COST_SEND_SELF_TO_GY", -2.5),
    # 除外自身（从墓地）
    (r'(?:自己)?墓地的这张卡除外', "COST_BANISH_SELF_FROM_GY", -1.5),
    (r'(?:自己)?墓地的?存在的?这张卡.{0,15}除外', "COST_BANISH_SELF_FROM_GY", -1.5),
    # 除外自身（从场上）
    (r'(?:自己)?场上的这张卡除外', "COST_BANISH_SELF_FROM_FIELD", -3.0),
    # 除外自身（来源未指定）
    (r'把这张卡从游戏中除外', "COST_BANISH_SELF", -2.0),
    # 除外自身（场上·旧卡变体）
    (r'把自己场上.{0,10}这张卡.{0,10}除外', "COST_BANISH_SELF_FROM_FIELD", -3.0),
    (r'把自己墓地.{0,10}除外', "COST_BANISH_SELF_FROM_GY", -1.5),
    # 回手——含「手卡」与「卡组」两段（旧卡合并变体）
    (r'让自己场上.{0,10}回到手卡', "COST_RETURN_TO_HAND", -1.2),
    # 回卡组
    (r'让自己.{0,10}回到卡组', "COST_RETURN_TO_DECK", -1.5),
    # 回手/回卡组旧卡合并变体（匹配任一方向）
    (r'让自己(?:场上|手卡).{0,10}回到(?:手卡|卡组)', "COST_RETURN", -1.2),
    # 取除超量素材——含「XYZ」变体
    (r'把这张卡.{0,10}(?:超量|XYZ)素材取除', "COST_DETACH_XYZ_MATERIAL", -0.8),
    # 取除指示物
    (r'取除(\d+)个.{0,5}指示物', "COST_REMOVE_COUNTERS", -0.3),
]


def _is_match_inside_quotes(text: str, match: re.Match) -> bool:
    """检查正则匹配是否完全位于一对「」引号内
    
    「」引号内的文本属于卡名/效果名引用，不是实际的cost动词。
    """
    for qm in re.finditer(r'「[^」]*」', text):
        if qm.start() <= match.start() and match.end() <= qm.end():
            return True
    return False


def detect_legacy_cost_need(effect_text: str, cost_text: str, full_text: str = "") -> bool:
    """P52-ARCH-3: 仅在PSCT无法解析时才回退。
    
    关键保护：若完整文本含"才能发动"，说明已按PSCT正确split，
    效果文本中的动词（如"回到手卡"）属于效果内容而非cost，不应回退。
    
    P54-FIX-10: 修正保护逻辑——仅当cost_text已被正确填充时才跳过回退。
    若"才能发动"存在于完整文本但cost_text仍为空，说明PSCT分割失败
    （如旧卡效果文本无"才能发动"但被条件检测误分割），此时仍需回退。
    
    P??-FIX: 跳过完全位于「」引号内的匹配——引号内的文本是卡名/效果名引用，
    不是实际的cost动词。例如「通过丢弃手卡来发动」中的"丢弃手卡"是效果描述的一部分。
    """
    if cost_text and cost_text.strip():
        return False  # cost_text已被正确解析，不需回退
    if not effect_text:
        return False
    # P??-FIX: 代替效果保护——"可以作为代替"后的动作是代替效果内容，非cost
    if '可以作为代替' in effect_text or re.search(r'可以作为[^。，\n]*?的代替', effect_text):
        return False
    # P54-FIX-10: 修正保护——仅当完整文本含"才能发动"且effect_text中仍有cost动词
    # 的歧义场景才保护。若effect_text以cost动词开头（如"把自己场上...送去墓地"），
    # 说明PSCT分割失败——效果文本被错误包含在effect_text中，需要回退。
    search_text = full_text if full_text else effect_text
    if '才能发动' in search_text:
        # 检查effect_text是否以cost动词开头（PSCT分割失败特征）
        effect_starts_with_cost = any(
            re.match(pattern, effect_text.strip())
            for pattern, _, _ in COST_VERB_PATTERNS
        )
        if not effect_starts_with_cost:
            return False  # PSCT已正确split，不回退
        # 否则effect_text以cost动词开头→PSCT分割失败→仍需回退
    for pattern, _, _ in COST_VERB_PATTERNS:
        m = re.search(pattern, effect_text)
        if m:
            # P??-FIX: 跳过完全位于「」引号内的匹配——引号内是卡名/效果名引用
            if _is_match_inside_quotes(effect_text, m):
                continue
            # P??-FIX: 召唤条件保护——若cost动词属于召唤条件的一部分
            # （如「把自己场上2只怪兽解放的场合可以特殊召唤」中的"解放"），
            # 则不计为cost。特征：cost动词匹配后60字符内出现
            # "的场合[可以/才能]特殊召唤/通常召唤"。
            _after = effect_text[m.end():m.end() + 60]
            if re.search(r'的场合(?:可以|才能)(?:特殊召唤|通常召唤)', _after):
                continue
            # P87-FIX: 特殊召唤条件保护——若cost动词后直接出现"才能特殊召唤"
            # （无"的场合"前缀），属于召唤规则而非cost+效果结构，不计为cost。
            # 如："把自己墓地存在的岩石族怪兽除外才能特殊召唤"。
            if re.search(r'才能特殊召唤', _after):
                continue
            # P??-FIX: 融合素材替代保护——"除外作为素材"是素材替代效果，非cost
            # 如"魔道骑龙 诅咒之龙"②：也能把自己墓地的怪兽除外作为融合素材。
            if re.search(r'除外', m.group()) and re.search(r'作为(?:融合|同调|超量|链接|连接|仪式)素材', _after):
                continue
            # P??-FIX: 分号分隔保护——若cost动词后紧跟"；"（PSCT cost/effect标准分隔符）
            # 说明该cost动词是标准IGNITION/TRIGGER效果中的cost（如"把这张卡解放；特殊召唤"），
            # 不是旧卡混搭文本中的cost动词，不应触发句子级cost剥离的回退。
            if _after.strip().startswith('\uff1b'):
                continue
            # P??-FIX: 仪式/融合/同调/超量/链接召唤流程保护——若cost动词匹配后
            # 60字符内出现仪式召唤/融合召唤/同调召唤/超量召唤/链接召唤，
            # 说明该cost动词是召唤素材/条件的描述，而非效果的发动cost。
            # 特征：cost动词在召唤流程句中担任素材条件，不计为cost。
            # 如仪式魔法效果中的"把自己墓地的灵魂怪兽除外"是仪式召唤的代替解放,非cost。
            if re.search(r'(?:仪式召唤|融合召唤|同调召唤|超量召唤|链接召唤|连接召唤)', _after):
                continue
            # P??-FIX: 发动时机描述保护——当cost动词前有"发动之际"/"发动时"等激活时机描述时，
            # 说明该动词描述的是效果激活时的操作（如"那个发动之际把这张卡1个超量素材取除"），
            # 而非独立cost。应跳过旧卡回退解析，让atom_extractor正常提取。
            _preceding = effect_text[max(0, m.start()-25):m.start()]
            if re.search(r'(?:发动之际|发动时)', _preceding):
                continue
            # P??-FIX: 限制前缀保护——"不能/无法/不可" + cost动词是封锁限制效果，非cost
            # 如「青眼究极灵龙」①: "对方不能把自己墓地的卡除外"
            # — "不能把自己墓地的卡除外"是封锁限制效果（LOCK_GY_BANISH），不是cost动作。
            # 
            _preceding_12 = effect_text[max(0, m.start()-12):m.start()]
            if re.search(r'(?:不能|无法|不可)[^。，\n]{0,6}$', _preceding_12):
                continue
            # P??-FIX: Within-sentence cost+effect protection — when a cost verb is
            # followed by a separate effect action (把/让/将 + 破坏/特殊召唤等)
            # within the same unbroken sentence (no 。or ，before the effect action),
            # skip legacy parser. This is an old-style IGNITION cost+effect structure
            # without "才能发动" or "；" separator. The legacy parser would
            # incorrectly classify the entire sentence as cost, losing effect atoms.
            # Example: "可以丢弃1张手卡把场上1张魔法·陷阱卡破坏"
            _sentence_remainder = effect_text[m.end():]
            _sentence_end = re.search(r'[。，]', _sentence_remainder)
            if _sentence_end:
                _sentence_remainder = _sentence_remainder[:_sentence_end.start()]
            # Check if the rest of the same sentence contains a separate effect action
            if re.search(r'(?:把|让|将).{0,30}(?:破坏|除外|特殊召唤|无效化?[^。，]{0,10}|给与|回复|加入手卡|抽[^。，]{0,5}张|放置|盖放|变成|回到|送去)', _sentence_remainder):
                continue
            # P??-FIX: 对手丢弃保护——'对方/对手丢弃手卡'是手札破坏效果，非cost
            # 旧卡回退解析中COST_VERB_PATTERNS的'丢弃'模式会误匹配
            # 对方丢弃效果（如'对方随机丢弃1张手卡'）为cost，导致效果原子
            # 被剥离到cost_text，atom_extractor无法提取到MILL_HAND原子。
            # 特征：'对方'或'对手'出现在丢弃动词前30字符内→效果而非cost
            if any(cv in m.group() for cv in ('丢弃', '舍弃')):
                _before_start = max(0, m.start() - 30)
                _before = effect_text[_before_start:m.start()]
                # 检查'对方/对手'是否出现在丢弃动词前15字符内
                # 匹配模式如'对方随机丢弃' / '对手丢弃' / '对方丢弃'等
                # 限制15字符避免误匹配同一句但非主语关系的'对方'（如'选择对方场上1只怪兽，丢弃1张手卡'）
                _closest = _before[-15:] if len(_before) > 15 else _before
                if re.search(r'(?:对方|对手)', _closest):
                    continue

            # P??-FIX: LP支付语境判别——"支付XX基本分"可能是cost或效果
            if '支付' in m.group() and '基本分' in m.group():
                _before_start = max(0, m.start() - 30)
                _before = effect_text[_before_start:m.start()]
                # 攻击宣言支付保护：攻击宣言时的LP支付需求不计为cost
                if re.search(r'(?:攻击宣言|攻击时|攻撃|バトル)', _before):
                    continue
                # 攻击宣言后文保护：攻击宣言限制（"若不支付...则不能攻击"）中的LP支付不计为cost
                if re.search(r'(?:攻击宣言|不能攻击)', _after):
                    continue
                # 对方支付保护："对方/对手支付XX基本分"是效果(LP伤害)，非cost
                if re.search(r'(?:对方|对手)\s*$', _before):
                    continue
            return True
    return False


def legacy_parse_cost_effect(effect_text: str) -> tuple[str, str, list[CostAtom]]:
    costs: list[CostAtom] = []
    sentences = re.split(r'[。，]', effect_text)
    cost_text_parts = []
    effect_text_parts = []
    found_cost = False
    for sent in sentences:
        sent = sent.strip()
        if not sent:
            continue
        is_cost = False
        for pattern, cost_type, base_cost in COST_VERB_PATTERNS:
            m = re.search(pattern, sent)
            if m:
                # P??-FIX: 对方支付保护——"对方/对手支付XX基本分"是效果(LP伤害)，非cost
                if '支付' in m.group() and '基本分' in m.group():
                    _before_start = max(0, m.start() - 20)
                    _before = sent[_before_start:m.start()]
                    if re.search(r'(?:对方|对手)\s*$', _before):
                        break  # matched but not cost — skip to next sentence
                    # P??-FIX: 攻击宣言后文保护——"若不支付...则不能攻击宣言"中的LP支付不计为cost
                    _after = sent[m.end():m.end() + 60]
                    if re.search(r'(?:攻击宣言|不能攻击)', _after):
                        break
                # P87-FIX: 特殊召唤条件保护——含"才能特殊召唤"的句子是召唤规则，非cost
                # 如："把自己墓地存在的岩石族怪兽除外才能特殊召唤"中的"除外"不是cost。
                if re.search(r'才能特殊召唤', sent[m.end():m.end()+60]):
                    break
                # P??-FIX: LP减半语境保护——COST_SELF_LP_HALF出现在非首句时是效果而非cost
                # 如"②：自己结束阶段发动。自己基本分变成一半。"中后半句是效果内容。
                if cost_type == 'COST_SELF_LP_HALF' and effect_text_parts:
                    break  # not cost — previous sentence already classified as effect
                qty = 1
                if m.lastindex and m.lastindex >= 1:
                    try:
                        qty = int(m.group(1))
                    except (ValueError, IndexError):
                        qty = 1
                costs.append(CostAtom(type=cost_type, quantity=qty))
                is_cost = True
                break
        if is_cost:
            cost_text_parts.append(sent)
            found_cost = True
        elif not found_cost or re.search(r'(?:发动|使用|适用|效果|伤害|破坏|特殊召唤|加入手卡|抽卡|回到|变成|攻击|表示|无效|选择|放置|加入|得到|解放|送去|进行|确认|放回|回复|基本分)', sent):
            effect_text_parts.append(sent)
    cost_text = '。'.join(cost_text_parts)
    remaining_effect = '。'.join(effect_text_parts)
    return cost_text, remaining_effect, costs


def legacy_is_mandatory(trigger_condition: TriggerCondition, text: str) -> bool:
    has_optional = '可以' in text
    if has_optional:
        return False
    if trigger_condition in (
        TriggerCondition.IGNITION, TriggerCondition.IGNITION_FROM_HAND,
        TriggerCondition.IGNITION_FROM_PENDULUM_ZONE,
        TriggerCondition.CONDITIONAL_IGNITION_FROM_HAND,
        TriggerCondition.CONDITIONAL_IGNITION_FROM_GY,
        TriggerCondition.CONDITIONAL_IGNITION_FROM_HAND_GY,
        TriggerCondition.CONDITIONAL_IGNITION_FROM_BANISH,
        TriggerCondition.UNKNOWN,
    ):
        return False
    return True


def apply_legacy_fallback(effect: Effect, card, full_text: str = "") -> bool:
    """对Effect应用旧卡回退解析。返回True表示已应用。

    P66-FIX: 当常规cost提取器已成功提取cost时，不再覆盖effect_text。
    旧卡回退解析中句子级别的cost切分对PSCT时代卡片过于激进，
    会误将效果内容（如「把那1只怪兽的等级上升1星」）剥离出effect_text，
    因为同一句中出现了cost动词（如「支付500基本分」）。
    这导致LEVEL_CHANGE等原子丢失，ICP被低估为0。
    现在仅在常规提取器未找到cost时进行完整覆盖，
    否则仅补充常规提取器遗漏的cost类型。
    """
    if not detect_legacy_cost_need(effect.effect_text, effect.cost_text, full_text):
        return False
    cost_text, effect_text, costs = legacy_parse_cost_effect(effect.effect_text)
    if costs and effect_text.strip():
        effect.cost_text = cost_text
        # 始终更新effect_text为剥离cost后的部分：
        # 当parse_effect_parts未做分割（无"才能发动"）时，
        # effect_text仍包含cost动词，会导致atom_extractor错误提取
        # 为正面去除原子（如从"除外"误提取BANISH而非ATK_GAIN）。
        effect.effect_text = effect_text
        if not effect.costs:
            effect.costs = costs
            effect.is_mandatory = legacy_is_mandatory(effect.trigger_condition, effect.effect_text)
        else:
            # 补充可能遗漏的cost类型
            existing_types = {c.type for c in effect.costs}
            for lc in costs:
                if lc.type not in existing_types:
                    effect.costs.append(lc)
    return True
