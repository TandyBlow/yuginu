"""_core — 由 cost_extractor.py 拆出"""


import re
from model.card import CostAtom, ScopeCondition
from ._estimates import _cost_avail, _rarity_penalty
from ._extract import _extract_threshold_costs, _extract_material_costs
from ._deck_named import extract_deck_named_cost
from ._scope import _postprocess_costs
from ._discard import _discard_cost_subtype


def extract_costs(text: str) -> list[CostAtom]:
    """从效果文本提取cost，P52-ARCH-1: 填充availability因子，P52-ARCH-2: 填充triggers_ti_events
    P49-FIX-6: COST_BANISH_SELF按来源位置区分(FROM_FIELD vs FROM_GY)
    """
    costs = []
    has_continuous_st_cost = False  # 标记以避免重复匹配
    has_send_self_hand = False      # 标记COST_SEND_SELF_TO_GY_FROM_HAND已匹配
    has_banish_self_location = False  # 标记已匹配具体位置的BANISH_SELF
    has_threshold_cost = False
    has_deck_named_cost = False     # P50-FIX-8: 标记已匹配指定卡名除外cost

    # ===== 高优先级：特定模式（必须在泛用模式之前检测） =====
    
    # P52-FIX-1: COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY（含「送入墓地」变体）
    if re.search(r'把自己场上.{0,20}(?:永续魔法|永续陷阱|魔法·陷阱).{0,10}(?:送去墓地|送入墓地)', text):
        has_continuous_st_cost = True
        av = 0.60
        rp = 0.30
        if re.search(r'表侧表示', text):
            rp += 0.15
            av -= 0.08
        if re.search(r'永续魔法或者永续陷阱', text):
            rp += 0.12
            av -= 0.08
        costs.append(CostAtom(type="COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY", quantity=1,
                            availability_factor=av, condition_rarity_penalty=rp))

    # COST_SEND_SELF_TO_GY_FROM_HAND: "把手卡的这张卡送去墓地" / "把这张卡从手卡送去墓地"（必须在泛用"送去墓地"之前）
    if re.search(r'(?:把手卡(?:·|的)这张卡|把(?:这张卡|此卡)从手卡)(?:送去墓地|送入墓地)', text):
        has_send_self_hand = True
        costs.append(CostAtom(type="COST_SEND_SELF_TO_GY_FROM_HAND", quantity=1,
                            availability_factor=1.0, condition_rarity_penalty=0.0))

    # P49-FIX-6: COST_BANISH_SELF来源位置区分（必须在泛用"除外"之前检测）
    import sys
    if re.search(r'(?:自己)?墓地的这张卡除外', text) or re.search(r'从墓地.{0,5}这张卡除外', text) or re.search(r'(?:自己)?墓地的?存在的?这张卡.{0,15}除外', text):
        has_banish_self_location = True
        costs.append(CostAtom(type="COST_BANISH_SELF_FROM_GY", quantity=1,
                            availability_factor=0.65, condition_rarity_penalty=0.0))
    elif re.search(r'(?:自己)?场上的这张卡除外', text):
        has_banish_self_location = True
        costs.append(CostAtom(type="COST_BANISH_SELF_FROM_FIELD", quantity=1,
                            availability_factor=1.0, condition_rarity_penalty=0.0))

    # COST_SELF_LP_HALF: "基本分变成一半"（须在泛用LP支付之前）
    # P??-FIX: 排除"对方基本分变成一半"（对方LP减半是收益，不是己方cost）
    m_lp_half = re.search(r'基本分变成一半', text)
    if m_lp_half:
        pre_text = text[:m_lp_half.start()]
        if '对方' not in pre_text and '对手' not in pre_text:
            costs.append(CostAtom(type="COST_SELF_LP_HALF", quantity=1,
                                availability_factor=1.0, condition_rarity_penalty=0.0))

    # ===== 高优先级：指定卡名cost（须在泛用cost之前检测） =====

    # P50-FIX-8: COST_BANISH_FROM_DECK_NAMED（从卡组除外指定卡名，见 _deck_named.py）
    _deck_named_cost, has_deck_named_cost = extract_deck_named_cost(text)
    if _deck_named_cost is not None:
        costs.append(_deck_named_cost)

    # ===== 标准cost模式 =====
    
    if m := re.search(r'(?:把自己场上|把(?:自己|对方)场上)(\d+)只.{0,10}怪兽(?:解放|作为祭品)', text):
        costs.append(CostAtom(type="COST_TRIBUTE", quantity=int(m.group(1)),
                            availability_factor=_cost_avail(text, 'field_monster'),
                            condition_rarity_penalty=_rarity_penalty(text, 'field_monster')))
    # 非标准「祭掉」表述的解放cost（旧卡翻译变体）
    # 例：「祭掉其中2只」→ tribute 2 monsters
    if not costs and (m := re.search(r'祭掉[^。，\n]{0,30}(\d+)只?', text)):
        costs.append(CostAtom(type="COST_TRIBUTE", quantity=int(m.group(1)),
                            availability_factor=_cost_avail(text, 'field_monster'),
                            condition_rarity_penalty=_rarity_penalty(text, 'field_monster')))
    # P??-FIX: 宾语前置/混合源解放——"把这张卡以外的自己的手卡·场上1只「恶魔」怪兽解放"
    # （parser.md CostVerbPattern 解放行：把自己场上N只怪兽解放 的宾语前置变体）
    if not costs and (m := re.search(r'把[^。，\n]{0,30}?(?:手卡·)?场上(\d+)只[^。，\n]{0,12}怪兽(?:解放|作为祭品)', text)):
        costs.append(CostAtom(type="COST_TRIBUTE", quantity=int(m.group(1)),
                            availability_factor=_cost_avail(text, 'field_monster'),
                            condition_rarity_penalty=_rarity_penalty(text, 'field_monster')))
    # §3.2.2 L5885-5890: 丢弃限定子类型（从手卡把/将N张/只X丢弃、从手卡丢弃N张/只X、丢弃N张手卡）
    if m := re.search(r'从手卡(?:把|将)(\d+)[张只][^，。\n]{0,12}丢弃', text):
        costs.append(CostAtom(type=_discard_cost_subtype(m.group(0)), quantity=int(m.group(1)),
                            availability_factor=0.90, condition_rarity_penalty=0.0))
    elif m := re.search(r'从手卡丢弃(\d+)[张只][^。\n]{0,30}才能发动', text):
        # 丢弃短语取首个逗号前（排除"以...为对象"目标子句对限定词判定的干扰）
        costs.append(CostAtom(type=_discard_cost_subtype(m.group(0).split('，')[0]), quantity=int(m.group(1)),
                            availability_factor=0.90, condition_rarity_penalty=0.0))
    elif m := re.search(r'丢弃(\d+)张手卡', text):
        costs.append(CostAtom(type="COST_DISCARD", quantity=int(m.group(1)),
                            availability_factor=0.90, condition_rarity_penalty=0.0))
    elif re.search(r'把(?:这张卡|此卡)从手卡丢弃', text):
        # P??-FIX: 自指手卡丢弃（手坑发动代价，无数量词形式）
        costs.append(CostAtom(type="COST_DISCARD", quantity=1,
                            availability_factor=0.90, condition_rarity_penalty=0.0))
    # COST_REVEAL_WITH_ATTRIBUTE: 把手卡的X属性怪兽给对方观看才能发动（蛟龙②）
    # 仅当属性可确定时建成本——避免"展示额外怪兽/魔法卡给对手确认"等确认机制误报
    #（爆裂狙击手/电子龙二型类，无 availability 依赖）。属性从"X属性"或 ●属性 标记提取。
    if re.search(r'手卡[^，。\n]{0,15}?(?:的)?[^，。\n]{0,8}?(?:怪兽|卡)[^，。\n]{0,15}?(?:给对方|给人)(?:观看|确认)', text) \
       or re.search(r'(?:把|将)[^，。\n]{0,12}?(?:那|该|相同)?属性[^，。\n]{0,8}?手卡[^，。\n]{0,10}?(?:给对方|给人)(?:观看|确认)', text):
        _attr = ""
        _attr_m = re.search(r'(光|暗|水|火|风|地|炎|神)属性', text)
        if _attr_m:
            _attr = _attr_m.group(1)
        else:
            _bullets = set(re.findall(r'●([光暗水火风地炎神])', text))
            if len(_bullets) == 1:
                _attr = _bullets.pop()
        if _attr:
            _qty_m = re.search(r'各(\d+)只', text)
            _qty = int(_qty_m.group(1)) if _qty_m else 1
            costs.append(CostAtom(type="COST_REVEAL_WITH_ATTRIBUTE", quantity=_qty,
                                availability_factor=0.60, condition_rarity_penalty=0.30,
                                scope_constraints=[ScopeCondition(scope_type="ATTRIBUTE", value=_attr)]))
    # 泛用"送去/送入墓地才能发动"（跳过已匹配的特定子类型）
    # P??-FIX: 任意数量检测——「任意数量」cost采用期望值3
    # P??-FIX: 从卡组送墓→source_location=DECK（EFF按"卡组候选卡是否有墓地效果"定±1）
    if re.search(r'(?:送去|送入)墓地才能发动', text) and not has_continuous_st_cost and not has_send_self_hand:
        _send_qty = 3 if '任意数量' in text else 1
        costs.append(CostAtom(type="COST_SEND_TO_GY", quantity=_send_qty,
                            source_location="DECK" if re.search(r'从(?:自己)?的?卡组', text) else "FIELD",
                            availability_factor=_cost_avail(text, 'send_to_gy'),
                            condition_rarity_penalty=_rarity_penalty(text, 'send_to_gy')))
    # P65-FIX: cost_text 不含「才能发动」（已被 parse_effect_parts 剥离）时回退匹配
    # 例如「从手卡·卡组把1只「青眼」怪兽送去墓地，以...为对象」中的送去墓地是cost
    # P??-FIX: 任意数量检测——「任意数量」cost采用期望值3
    if ('才能发动' not in text and not has_continuous_st_cost and not has_send_self_hand
            and re.search(r'(?:从|把).{0,80}(?:送去|送入)墓地', text)
            and not any(c.type == 'COST_SEND_TO_GY' for c in costs)):
        _send_qty = 3 if '任意数量' in text else 1
        costs.append(CostAtom(type="COST_SEND_TO_GY", quantity=_send_qty,
                            source_location="DECK" if re.search(r'从(?:自己)?的?卡组', text) else "FIELD",
                            availability_factor=_cost_avail(text, 'send_to_gy'),
                            condition_rarity_penalty=_rarity_penalty(text, 'send_to_gy')))
    if m := re.search(r'支付(\d+)(?:基本分|生命值)', text):
        costs.append(CostAtom(type="COST_LP", quantity=int(m.group(1)),
                            availability_factor=1.0, condition_rarity_penalty=0.0))
    # P??-FIX: 变量LP支付——"支付[描述性短语]基本分"（金额由非数字的短语指定，
    # 如"支付那个攻击力差的数值的基本分"）
    # 使用期望值1500LP（基于平均ATK差~1000+弹性余量）
    if not any(c.type == 'COST_LP' for c in costs):
        _m_var_pay = re.search(r'支付[^。\d]{1,40}基本分', text)
        if _m_var_pay and '发动' not in _m_var_pay.group(0):
            costs.append(CostAtom(type="COST_LP", quantity=1500,
                                availability_factor=0.90, condition_rarity_penalty=0.10))
    # 泛用"除外才能发动"（跳过已匹配的BANISH_SELF位置子类型和自除外模式以及指定卡名除外cost）
    # 注：该门因 cost_text 被 parse_effect_parts 剥离"才能发动"而为死代码（遗留，勿改回裸 '除外'
    # 匹配——全池 461 张新增 COST_BANISH 且带 scope 者样本 D 无支持卡→availability 0→icp/acc/eff
    # 全维度归零，变化面过大，见 audit-full-pool.md 待办）。
    is_self_banish = bool(re.search(r'(?:这张卡|此卡).{0,5}(?:从游戏中除外|除外)', text))
    if '除外才能发动' in text and not has_banish_self_location and not is_self_banish and not has_deck_named_cost:
        costs.append(CostAtom(type="COST_BANISH", quantity=1,
                            source_location="DECK" if re.search(r'从(?:自己)?的?卡组', text) else "FIELD",
                            availability_factor=_cost_avail(text, 'banish'),
                            condition_rarity_penalty=_rarity_penalty(text, 'banish')))
    # P30-GAP-3: COST_DETACH_XYZ_MATERIAL_MULTI「任意数量」期望策略估值模型
    # 正则覆盖: 把超量素材取除 / 把超量素材2个取除 / 把超量素材任意数量取除 / 把这张卡的超量素材取除（含「XYZ」变体）
    if re.search(r'(?:把(?:这张卡的)?(?:超量|XYZ)素材(?:\d+个|任意数量)?取除)', text):
        m = re.search(r'(\d+)个取除', text)
        if m:
            costs.append(CostAtom(type="COST_DETACH_XYZ_MATERIAL", quantity=int(m.group(1)),
                                availability_factor=0.85, condition_rarity_penalty=0.0))
        elif re.search(r'任意数量', text):
            # 「任意数量」取除——期望策略估值：玩家通常取除2个(效益曲线顶峰)
            costs.append(CostAtom(type="COST_DETACH_XYZ_MATERIAL_MULTI", quantity=2,
                                availability_factor=0.85, condition_rarity_penalty=0.0))
        else:
            costs.append(CostAtom(type="COST_DETACH_XYZ_MATERIAL", quantity=1,
                                availability_factor=0.85, condition_rarity_penalty=0.0))
    if re.search(r'(?:自己场上|这张卡)(?:的)?回到手卡才能发动', text):
        costs.append(CostAtom(type="COST_RETURN_TO_HAND", quantity=1,
                            availability_factor=0.75, condition_rarity_penalty=0.1))
    if m := re.search(r'(?:从手卡|把手卡).{0,5}(\d+)张.{0,5}(?:除外|从游戏中除外)', text):
        costs.append(CostAtom(type="COST_BANISH_FROM_HAND", quantity=int(m.group(1)),
                            availability_factor=0.80, condition_rarity_penalty=0.0))
    if re.search(r'把(?:这张卡|此卡)解放', text):
        costs.append(CostAtom(type="COST_TRIBUTE_SELF", quantity=1,
                            availability_factor=1.0, condition_rarity_penalty=0.0))
    if re.search(r'把自己场上的卡.{0,5}破坏', text):
        costs.append(CostAtom(type="COST_DESTROY_OWN", quantity=1,
                            availability_factor=_cost_avail(text, 'destroy_own'),
                            condition_rarity_penalty=_rarity_penalty(text, 'destroy_own')))
    # 2026-10-02 全池完整性: 卡组顶N张里侧除外 cost——目录已有 COST_BANISH_DECK_TOP 但无提取器
    # （强欲而贪欲之壶"从自己卡组上面把10张卡里侧表示除外才能发动"型，全池抽检 455 张缺原子段 2/16 此家族）
    if m := re.search(r'从(?:自己)?的?卡组(?:上面|最上面|顶端)把(\d+)张卡[^。]{0,8}除外', text):
        costs.append(CostAtom(type="COST_BANISH_DECK_TOP", quantity=int(m.group(1)),
                            availability_factor=1.0, condition_rarity_penalty=0.0))
    # 多来源怪兽除外 cost——"从手卡以及自己场上的表侧表示怪兽之中把2只不能通常召唤的怪兽里侧表示除外"（极超辰醒型）
    if (m := re.search(r'从[^。]{0,30}之中把(\d+)只[^。]{0,30}怪兽[^。]{0,8}(?:里侧表示)?除外', text)) \
            and not is_self_banish and not has_banish_self_location:
        costs.append(CostAtom(type="COST_BANISH", quantity=int(m.group(1)),
                            source_location="FIELD",
                            availability_factor=_cost_avail(text, 'banish'),
                            condition_rarity_penalty=_rarity_penalty(text, 'banish')))
    if m := re.search(r'(?:取除(\d+)个.{0,5}指示物|(\d+)个.{0,5}指示物取除)', text):
        qty = int(m.group(1) or m.group(2))
        costs.append(CostAtom(type="COST_REMOVE_COUNTERS", quantity=qty,
                            availability_factor=0.70, condition_rarity_penalty=0.15))
    if re.search(r'把(?:这张卡|此卡)从游戏中除外', text) and not has_banish_self_location:
        # 回退：未明确来源→默认从场上（保守估值）
        costs.append(CostAtom(type="COST_BANISH_SELF", quantity=1,
                            availability_factor=1.0, condition_rarity_penalty=0.0))

    costs.extend(_extract_threshold_costs(text))

    costs.extend(_extract_material_costs(text))

    _postprocess_costs(costs, text)
    
    return costs
