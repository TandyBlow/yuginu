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
    # 除外自身（从场上）
    (r'(?:自己)?场上的这张卡除外', "COST_BANISH_SELF_FROM_FIELD", -3.0),
    # 除外自身（来源未指定）
    (r'把这张卡从游戏中除外', "COST_BANISH_SELF", -2.0),
    # 除外自身（场上/墓地复合·旧卡变体）
    (r'把自己(?:场上|墓地).{0,10}除外', "COST_BANISH_SELF", -2.0),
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
    if '可以作为代替' in effect_text:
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
        elif not found_cost or re.search(r'(?:发动|使用|适用|效果|伤害|破坏|特殊召唤|加入手卡|抽卡|回到|变成|攻击|表示|无效|选择|放置|加入|得到|解放|送去|进行)', sent):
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
        # 常规cost提取器已成功提取cost时，不覆盖effect_text，
        # 仅补充可能遗漏的cost类型。
        if not effect.costs:
            effect.effect_text = effect_text
            effect.costs = costs
            effect.is_mandatory = legacy_is_mandatory(effect.trigger_condition, effect.effect_text)
        else:
            # 常规提取器已有cost→仅补充遗漏类型
            existing_types = {c.type for c in effect.costs}
            for lc in costs:
                if lc.type not in existing_types:
                    effect.costs.append(lc)
    return True
