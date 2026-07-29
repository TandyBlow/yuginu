"""
parser/cost_extractor.py — 费用提取（含P52-ARCH-1成本二维修正+P52-ARCH-2 Cost-to-TI桥接）
从卡片效果文本中提取 CostAtom 列表，并计算 availability_factor 和 condition_rarity_penalty。
P52-ARCH-2: 为每个cost原子填充 triggers_ti_events（cost动作注册为CostEvent纳入SYN/TI匹配）
"""

import re
from typing import Optional
from model.card import CostAtom, CostEvent, ScopeCondition, ThresholdConvergeInfo


# P52-FIX-10: 默认成本可得性因子表
# 无条件成本→总是可支付；有条件成本→'from_scope'表示取决于scope_constraints
DEFAULT_AVAILABILITY_FACTORS: dict[str, float | str] = {
    "COST_DISCARD": 1.0,                                # 手上有卡就可行
    "COST_LP": 1.0,                                     # LP总是可支付（除非LP<成本）
    "COST_SELF_LP_HALF": 1.0,                           # LP总是可支付
    "COST_DETACH_XYZ_MATERIAL": 0.90,                   # 超量素材通常在出场时即存在
    "COST_DETACH_XYZ_MATERIAL_MULTI": 0.85,             # 多素材移除
    "COST_TRIBUTE": 'from_scope',                       # 取决于scope（场上需有符合条件的怪兽）
    "COST_TRIBUTE_SELF": 1.0,                           # 自身总是在场上
    "COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY": 'from_scope',  # P52-FIX-1
    "COST_DESTROY_OWN": 'from_scope',
    "COST_BANISH_SELF_FROM_FIELD": 1.0,                 # 自身总是在场上（出场后）
    "COST_SEND_SELF_TO_GY": 1.0,                        # 自身总是在场上
    "COST_SEND_SELF_TO_GY_FROM_HAND": 1.0,              # 手卡可付
    "COST_BANISH_SELF": 1.0,
    "COST_BANISH_SELF_FROM_GY": 0.65,                   # 需先送墓
    "COST_BANISH": 0.65,                                # 墓地cost
    "COST_BANISH_FROM_HAND": 0.80,
    "COST_SEND_TO_GY": 'from_scope',
    "COST_RETURN_TO_HAND": 0.75,
    "COST_RETURN": 0.75,
    "COST_REMOVE_COUNTERS": 0.70,
    "COST_TRIBUTE_THRESHOLD": 'from_scope',
    "COST_BANISH_FROM_DECK_NAMED": 0.50,                # 需在卡组中
}


# P52-ARCH-2: cost事件类型映射表
def _build_cost_events(cost_type: str, text: str, quantity: int = 1,
                       scope_constraints: list[ScopeCondition] | None = None) -> list[CostEvent]:
    """根据cost类型和文本，生成对应的TI事件列表
    P52-ARCH-2: 将scope_constraints复制到CostEvent.target_scope，
    使cost→TI桥接层能在匹配D中卡时使用精确的scope过滤。
    """
    events = []
    target_scope = list(scope_constraints) if scope_constraints else []
    if cost_type == "COST_TRIBUTE":
        events.append(CostEvent(event_type="TRIBUTE", target_card_type="MONSTER", target_scope=target_scope))
    elif cost_type == "COST_TRIBUTE_SELF":
        events.append(CostEvent(event_type="TRIBUTE", target_card_type="SELF", target_scope=target_scope))
    elif cost_type == "COST_TRIBUTE_THRESHOLD":
        events.append(CostEvent(event_type="TRIBUTE", target_card_type="THRESHOLD", target_scope=target_scope))
    elif cost_type == "COST_DISCARD":
        events.append(CostEvent(event_type="DISCARD", target_card_type="ANY", target_scope=target_scope))
    elif cost_type == "COST_SEND_TO_GY":
        events.append(CostEvent(event_type="SEND_TO_GY", target_card_type="MONSTER", target_scope=target_scope))
    elif cost_type in ("COST_DESTROY_OWN",):
        events.append(CostEvent(event_type="DESTROY", target_card_type="OWN_FIELD", target_scope=target_scope))
    elif cost_type == "COST_BANISH":
        events.append(CostEvent(event_type="BANISH", target_card_type="GY", target_scope=target_scope))
    elif cost_type in ("COST_BANISH_SELF",):
        events.append(CostEvent(event_type="BANISH", target_card_type="SELF", target_scope=target_scope))
    elif cost_type == "COST_BANISH_SELF_FROM_FIELD":
        events.append(CostEvent(event_type="BANISH_FROM_FIELD", target_card_type="SELF_FIELD", target_scope=target_scope))
    elif cost_type == "COST_BANISH_SELF_FROM_GY":
        events.append(CostEvent(event_type="BANISH_FROM_GY", target_card_type="SELF_GY", target_scope=target_scope))
    elif cost_type == "COST_BANISH_FROM_HAND":
        events.append(CostEvent(event_type="BANISH", target_card_type="HAND", target_scope=target_scope))
    elif cost_type == "COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY":
        events.append(CostEvent(event_type="SEND_TO_GY", target_card_type="CONTINUOUS_ST", target_scope=target_scope))
    elif cost_type == "COST_BANISH_FROM_DECK_NAMED":
        events.append(CostEvent(event_type="BANISH", target_card_type="DECK_NAMED", target_scope=target_scope))
    elif cost_type == "COST_RETURN":
        events.append(CostEvent(event_type="RETURN_TO_HAND", target_card_type="SELF", target_scope=target_scope))
        events.append(CostEvent(event_type="RETURN_TO_DECK", target_card_type="SELF", target_scope=target_scope))
    elif cost_type == "COST_RETURN_TO_HAND":
        events.append(CostEvent(event_type="RETURN_TO_HAND", target_card_type="SELF", target_scope=target_scope))
    elif cost_type == "COST_RETURN_TO_DECK":
        events.append(CostEvent(event_type="RETURN_TO_DECK", target_card_type="SELF", target_scope=target_scope))
    elif cost_type == "COST_DETACH_XYZ_MATERIAL":
        events.append(CostEvent(event_type="DETACH_XYZ_MATERIAL", target_card_type="XYZ", target_scope=target_scope))
    elif cost_type == "COST_DETACH_XYZ_MATERIAL_MULTI":
        events.append(CostEvent(event_type="DETACH_XYZ_MATERIAL", target_card_type="XYZ", target_scope=target_scope))
    elif cost_type == "COST_REMOVE_COUNTERS":
        events.append(CostEvent(event_type="REMOVE_COUNTERS", target_card_type="COUNTER", target_scope=target_scope))
    elif cost_type == "COST_SEND_SELF_TO_GY_FROM_HAND":
        events.append(CostEvent(event_type="SEND_TO_GY", target_card_type="SELF_HAND", target_scope=target_scope))
    return events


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

    # COST_SEND_SELF_TO_GY_FROM_HAND: "把手卡的这张卡送去墓地"（必须在泛用"送去墓地"之前，含「·」变体）
    if re.search(r'把手卡(?:·|的)这张卡(?:送去墓地|送入墓地)', text):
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

    # P50-FIX-8: COST_BANISH_FROM_DECK_NAMED——从卡组除外指定卡名
    # "从卡组把1张「XX」除外" / "从自己卡组把1张「XX」除外"
    # 区别于COST_BANISH_DECK_TOP（里侧随机除外→-1.5），指定卡名的表侧除外是确定性永久损失→-3.5
    # 若D中仅1张该卡名→永久性不可逆损失
    deck_named_match = re.search(r'从(?:自己)?卡组把(\d+)张?「([^」]+)」除外', text)
    if deck_named_match:
        qty = int(deck_named_match.group(1))
        card_name = deck_named_match.group(2)
        # 指定卡名cost——若D中仅1张→永久损失，高惩罚
        costs.append(CostAtom(
            type="COST_BANISH_FROM_DECK_NAMED", quantity=qty,
            scope=ScopeCondition(scope_type="EXACT_NAME", value=card_name),
            availability_factor=0.80,  # 若D中有该卡
            condition_rarity_penalty=0.40,  # 确定性损失→额外惩罚
            deckbuilding_availability=0.33,  # 需要投入该卡名
            gameplay_availability=0.80,  # 在卡组中即可
        ))
        # 跳过后续cost匹配，避免重复
        has_deck_named_cost = True
    else:
        has_deck_named_cost = False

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
    if m := re.search(r'从手卡(?:把|将)(\d+)张卡?丢弃', text):
        costs.append(CostAtom(type="COST_DISCARD", quantity=int(m.group(1)),
                            availability_factor=0.90, condition_rarity_penalty=0.0))
    elif m := re.search(r'丢弃(\d+)张手卡', text):
        costs.append(CostAtom(type="COST_DISCARD", quantity=int(m.group(1)),
                            availability_factor=0.90, condition_rarity_penalty=0.0))
    # 泛用"送去/送入墓地才能发动"（跳过已匹配的特定子类型）
    # P??-FIX: 任意数量检测——「任意数量」cost采用期望值3
    if re.search(r'(?:送去|送入)墓地才能发动', text) and not has_continuous_st_cost and not has_send_self_hand:
        _send_qty = 3 if '任意数量' in text else 1
        costs.append(CostAtom(type="COST_SEND_TO_GY", quantity=_send_qty,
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
    is_self_banish = bool(re.search(r'(?:这张卡|此卡).{0,5}(?:从游戏中除外|除外)', text))
    if '除外才能发动' in text and not has_banish_self_location and not is_self_banish and not has_deck_named_cost:
        costs.append(CostAtom(type="COST_BANISH", quantity=1,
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
    if m := re.search(r'(?:取除(\d+)个.{0,5}指示物|(\d+)个.{0,5}指示物取除)', text):
        qty = int(m.group(1) or m.group(2))
        costs.append(CostAtom(type="COST_REMOVE_COUNTERS", quantity=qty,
                            availability_factor=0.70, condition_rarity_penalty=0.15))
    if re.search(r'把(?:这张卡|此卡)从游戏中除外', text) and not has_banish_self_location:
        # 回退：未明确来源→默认从场上（保守估值）
        costs.append(CostAtom(type="COST_BANISH_SELF", quantity=1,
                            availability_factor=1.0, condition_rarity_penalty=0.0))

    # P53-ARCH-6: COST_TRIBUTE_THRESHOLD——阈值型解放成本
    # 使用简化但鲁棒的匹配：在解放语境中寻找大数值(4+位)后面跟"以上"/"为止"
    # 对于等级阈值，使用更宽松的匹配(等级通常为个位数)
    # 模式1: "解放怪兽直到攻击力·守备力合计变成10000以上为止"
    # 模式2: "攻击力·守备力合计直到10000以上为止把自己场上怪兽解放"
    thresh_match = re.search(
        r'(?:攻击力|守备力|ATK|DEF).{0,30}?(?:合计|之和)?.{0,20}?(\d{4,})(?:以上|为止)', text)
    if not thresh_match:
        # 等级阈值：等级数值通常较小，用不同的匹配策略
        thresh_match = re.search(
            r'等级.{0,20}?(?:合计|之和)?.{0,15}?(\d+)(?:以上|为止)', text)
    if thresh_match:
        threshold_val = int(thresh_match.group(1))
        if threshold_val > 0 and ('解放' in text or '把' in text):  # 有效阈值且在解放语境中
            # 推断threshold_type
            if '攻击力' in text and '守备力' in text:
                th_type = "ATK_DEF_SUM"
            elif '等级' in text:
                th_type = "LEVEL_SUM"
            elif '守备力' in text:
                th_type = "DEF_SUM"
            else:
                th_type = "ATK_SUM"
            n_exp = _estimate_tributes_for_threshold(threshold_val, th_type)
            sf_name = _TYPE_TO_STAT_FUNC.get(th_type, th_type)  # spec 风格 stat_func 名
            tc_info = ThresholdConvergeInfo(
                threshold_type=th_type,
                threshold_value=threshold_val,
                stat_function=sf_name,
                stat_pool_source="FIELD",
                stat_pool_scope="OWN_FIELD_MONSTER",
                N_expected=n_exp,
            )
            # P53-ARCH-6-SPEC: 按公式计算 availability_factor 和 condition_rarity_penalty
            # availability_factor = 0.85 × min(1.0, N/avg_field_monsters)  默认avg_field_monsters=5
            # condition_rarity_penalty = 0.15 + 0.05 × floor(N/2)
            av = 0.85 * min(1.0, n_exp / 5.0)
            rp = 0.15 + 0.05 * (n_exp // 2)
            costs.append(CostAtom(type="COST_TRIBUTE_THRESHOLD", quantity=1,
                                 availability_factor=av, condition_rarity_penalty=rp,
                                 threshold_converge=tc_info))
            has_threshold_cost = True

    # P53-ARCH-6: COUNT_MULTIPLY——数量×系数阈值检测
    # 模式: "墓地的爬虫类族怪兽数量×500" → 数量×系数≥X
    # ⚠️ 仅在cost语境中匹配（有解放/支付等关键词），避免误匹配ATK增益描述或
    # LP伤害计算（如"对方手卡数量×300伤害"）被当作cost。
    # 注意：不能仅用"才能发动"作为语境判定，因为"数量×N伤害"在才能发动之后
    # 的效果文本中也会被误匹配（如卡片7102732效果③）。
    count_multiply_match = re.search(r'(\S+?)数量×?(\d+)', text)
    if count_multiply_match and ('解放' in text or '支付' in text):
        count_desc = count_multiply_match.group(1)
        coefficient = int(count_multiply_match.group(2))
        # 期望 N_expected = ceil(阈值总量 / coefficient)
        # 假设默认阈值总量为5000 LP的价值量
        th_type = "COUNT_MULTIPLY"
        tc_info = ThresholdConvergeInfo(
            threshold_type=th_type,
            threshold_value=coefficient,
            stat_function="count_x_coefficient",
            stat_pool_source="GY",
            stat_pool_scope=count_desc.strip("「」'"),
            N_expected=_estimate_tributes_for_threshold(coefficient, th_type),
        )
        costs.append(CostAtom(
            type="COST_TRIBUTE_THRESHOLD", quantity=1,
            availability_factor=0.70, condition_rarity_penalty=0.25,
            threshold_converge=tc_info,
        ))
        has_threshold_cost = True

    # ===== 素材消耗cost（融合/同调/超量/链接素材） =====
    # 从效果文本中提取融合/同调/超量/链接召唤的素材消耗信息
    # 用于 FUSION_SUMMON / SYNCHRO_SUMMON / XYZ_SUMMON / LINK_SUMMON 等正规召唤的素材成本建模
    # P63-FIX: 仅当召唤关键词在cost语境中出现时才提取素材消耗cost。
    # 当召唤关键词出现在"才能发动"之后（效果描述部分）时，素材消耗是效果输出的一部分，
    # 不应重复计为cost（如"为同调素材作同调召唤"效果本身即为同调召唤）。
    if ('融合召唤' in text or '同调召唤' in text or '超量召唤' in text or '链接召唤' in text or '连接召唤' in text) \
       and '无视召唤条件' not in text:

        # P63-FIX: 当"才能发动"在文本中时，检查召唤关键词是否出现在cost部分
        _skip_material_cost = False
        if '才能发动' in text:
            _cost_before = text.split('才能发动', 1)[0]
            _summon_in_cost = any(kw in _cost_before for kw in ['融合召唤', '同调召唤', '超量召唤', '链接召唤', '连接召唤'])
            if not _summon_in_cost:
                _skip_material_cost = True
        else:
            # 无"才能发动"时，整个文本是效果描述，素材消耗是效果输出的一部分而非cost
            _skip_material_cost = True

        if not _skip_material_cost:
            # 判断素材来源和数量
            # 默认：手卡·场上各1只（总和2只）
            has_hand = '手卡' in text
            has_field = '场上' in text
            has_deck = '卡组' in text

            # 提取素材数量
            qty_match = re.search(r'(?:作为素材|把)(?:自己|对方)?(?:的)?(?:手卡·场上|手卡|场上).{0,5}(?:的)?(?:\d+)只?', text)
            qty = 2  # 默认2只
            if qty_match:
                num_m = re.search(r'(\d+)只', qty_match.group())
                if num_m:
                    qty = int(num_m.group(1))
            elif re.search(r'1只', text):
                qty = 1
            elif re.search(r'2只|两只', text):
                qty = 2
            elif re.search(r'3只|三只', text):
                qty = 3

            # 单独'从手卡'或'从场上'模式
            if has_deck:
                # 从卡组取素材 → 素材消耗扣分减半（对应penalty中量减半）
                if '手卡' in text:
                    # 手卡+卡组素材
                    costs.append(CostAtom(type="COST_FUSION_MATERIAL_HAND" if '融合' in text else "COST_SYNCHRO_MATERIAL_HAND",
                                         quantity=max(1, qty // 2),
                                         availability_factor=0.70, condition_rarity_penalty=0.15))
                if '场上' in text:
                    costs.append(CostAtom(type="COST_FUSION_MATERIAL_FIELD" if '融合' in text else
                                           ("COST_SYNCHRO_MATERIAL_FIELD" if '同调' in text else
                                            "COST_LINK_MATERIAL_FIELD" if ('链接' in text or '连接' in text) else "COST_FUSION_MATERIAL_FIELD"),
                                         quantity=max(1, qty // 2),
                                         availability_factor=0.65, condition_rarity_penalty=0.20))
                if not has_hand and not has_field:
                    # 仅从卡组取素材
                    costs.append(CostAtom(type="COST_FUSION_MATERIAL_DECK",
                                         quantity=qty,
                                         availability_factor=0.50, condition_rarity_penalty=0.30))
            else:
                # 正常素材消耗
                if has_hand:
                    costs.append(CostAtom(type="COST_FUSION_MATERIAL_HAND" if '融合' in text else "COST_SYNCHRO_MATERIAL_HAND",
                                         quantity=qty // 2 if has_field else qty,
                                         availability_factor=0.85, condition_rarity_penalty=0.10))
                if has_field:
                    cost_type = "COST_FUSION_MATERIAL_FIELD"
                    if '同调' in text:
                        cost_type = "COST_SYNCHRO_MATERIAL_FIELD"
                    elif '超量' in text:
                        cost_type = "COST_XYZ_MATERIAL_FIELD"
                    elif '链接' in text or '连接' in text:
                        cost_type = "COST_LINK_MATERIAL_FIELD"
                    costs.append(CostAtom(type=cost_type,
                                         quantity=qty // 2 if has_hand else qty,
                                         availability_factor=0.75, condition_rarity_penalty=0.15))
                if not has_hand and not has_field:
                    # 未指定来源，默认场上
                    cost_type = "COST_FUSION_MATERIAL_FIELD"
                    if '同调' in text:
                        cost_type = "COST_SYNCHRO_MATERIAL_FIELD"
                    elif '超量' in text:
                        cost_type = "COST_XYZ_MATERIAL_FIELD"
                    elif '链接' in text or '连接' in text:
                        cost_type = "COST_LINK_MATERIAL_FIELD"
                    costs.append(CostAtom(type=cost_type,
                                         quantity=qty,
                                         availability_factor=0.75, condition_rarity_penalty=0.15))

    # P52-FIX-3: 从cost_text中提取scope_constraints（目标约束）
    # 为每个cost原子填充scope_constraints字段
    _populate_cost_scope_constraints(costs, text)

    # P52-FIX-3: 基于scope_constraints重新计算availability_factor和condition_rarity_penalty
    # cost_target_availability = product(各scope条件的候选池占比)
    # scope_constraints越窄→availability_factor越低→condition_rarity_penalty越高
    _recompute_availability_from_scope(costs)

    # P56-FIX-1: 区分deckbuilding_availability和gameplay_availability
    _populate_availability_layers(costs, text)

    # P52-ARCH-2: 为每个cost原子填充triggers_ti_events
    # 将scope_constraints传入以填充CostEvent.target_scope
    for c in costs:
        if not c.triggers_ti_events:
            c.triggers_ti_events = _build_cost_events(c.type, text, c.quantity, c.scope_constraints)
    
    return costs


def _cost_avail(text: str, cost_type: str) -> float:
    """估算cost的可得性因子 P52-ARCH-1"""
    # 手卡cost → 天然高可得性
    if cost_type in ('discard',):
        return 0.90
    # 场上cost → 需要先上场
    if cost_type in ('field_monster', 'destroy_own', 'send_to_gy'):
        base = 0.70
        if re.search(r'表侧表示', text):
            base -= 0.10  # 限定表侧→窄化
        if re.search(r'(?:永续魔法|永续陷阱|特定)', text):
            base -= 0.10  # 限定类型→窄化
        return max(base, 0.30)
    # 墓地cost
    if cost_type in ('banish',):
        return 0.65
    return 0.80


def _rarity_penalty(text: str, cost_type: str) -> float:
    """计算cost条件稀缺性惩罚 P52-FIX-3"""
    penalty = 0.0
    if re.search(r'表侧表示', text):
        penalty += 0.10
    if re.search(r'永续魔法|永续陷阱', text):
        penalty += 0.12
    if re.search(r'自己场上', text):
        penalty += 0.05  # 场上存在→需要先出
    return min(penalty, 0.50)


# ===== P53-ARCH-6: 阈值解放成本估算 =====

# spec §3.4.5 stat_func 命名↔代码 internal threshold_type 命名映射
_STAT_FUNC_TO_TYPE = {
    "atk + def": "ATK_DEF_SUM",
    "atk":       "ATK_SUM",
    "def":       "DEF_SUM",
    "level":     "LEVEL_SUM",
}
# 反向映射：type → spec 描述性 stat_func 名称
_TYPE_TO_STAT_FUNC = {v: k for k, v in _STAT_FUNC_TO_TYPE.items()}


def _estimate_tributes_for_threshold(threshold: int, threshold_type: str,
                                     candidates: Optional[list[int]] = None) -> int:
    """P53-ARCH-6: 估算阈值型解放cost所需的期望解放数量
    N_expected = ceil(threshold / avg_stat_in_pool)

    默认D中怪兽ATK+DEF期望≈3000（覆盖下级~2800~3200）
    等级期望≈4（下级为主）
    COUNT_MULTIPLY: 数量×系数≥X → N_expected = ceil(threshold / coefficient)

    当提供candidates时使用贪心算法（从大到小凑阈值）；否则使用默认统计值。
    threshold_type 同时接受 spec §3.4.5 的 stat_func 命名
    （"atk + def" / "atk" / "def" / "level"）和代码内部命名
    （"ATK_DEF_SUM" / "ATK_SUM" / "DEF_SUM" / "LEVEL_SUM"）。
    对应spec §3.4.5 estimate_tributes_for_threshold(threshold_info, D).
    """
    import math
    # 若有候选数据→贪心算法（spec §3.4.5 贪心：从大到小凑阈值）
    if candidates is not None and len(candidates) > 0:
        candidates.sort(reverse=True)
        accumulated = 0
        count = 0
        for val in candidates:
            accumulated += val
            count += 1
            if accumulated >= threshold:
                break
        if accumulated < threshold:
            avg = accumulated / max(1, count)
            count = math.ceil(threshold / max(1, avg))
        return max(1, count)

    # 统一 spec 风格 stat_func 命名与代码内部命名
    normalized = _STAT_FUNC_TO_TYPE.get(threshold_type, threshold_type)

    # 无D信息→使用默认统计值（spec §3.4.5）
    if normalized == "ATK_DEF_SUM":
        avg_stat = 3000  # 默认下级怪兽ATK+DEF≈3000
    elif normalized == "LEVEL_SUM":
        avg_stat = 4  # 默认等级期望
    elif normalized == "DEF_SUM":
        avg_stat = 1200  # spec: 默认守备力期望1200
    elif normalized == "ATK_SUM":
        avg_stat = 1500
    elif normalized == "COUNT_MULTIPLY":
        # threshold存储为系数（如500），期望数为该系数在卡组中的可支付次数
        # 默认假设D中有3张可消耗卡，每张提供1个单位
        coefficient = max(threshold, 1)
        return max(1, min(3, math.ceil(5000 / coefficient)))
    else:
        avg_stat = threshold / 4  # 保守：假设4只能凑满
    return max(1, math.ceil(threshold / max(1, avg_stat)))


# ===== P52-FIX-3: scope_constraints填充 =====

def _populate_cost_scope_constraints(costs: list[CostAtom], text: str):
    """P52-FIX-3/10: 从cost_text中提取目标scope约束
    为每个cost原子填充scope_constraints字段

    自指向cost（卡支付自身，非选择外部卡）不适用scope约束，
    因为cost总是可支付（如COST_TRIBUTE_SELF：自身在场上即可解放自己）。
    """
    # 自指向cost类型列表——这些cost不需要scope约束
    _SELF_COST_TYPES = frozenset({
        "COST_TRIBUTE_SELF",
        "COST_BANISH_SELF",
        "COST_BANISH_SELF_FROM_FIELD",
        "COST_BANISH_SELF_FROM_GY",
        "COST_SEND_SELF_TO_GY",
        "COST_SEND_SELF_TO_GY_FROM_HAND",
        "COST_SELF_LP_HALF",
        "COST_LP",
        "COST_DISCARD",
        "COST_RETURN_TO_HAND",
        "COST_REMOVE_COUNTERS",
    })
    for c in costs:
        # 自指向cost跳过scope约束提取（卡支付自身，不依赖外部卡）
        if c.type in _SELF_COST_TYPES:
            continue
        scopes: list[ScopeCondition] = []
        # 提取cost目标修饰词
        if re.search(r'表侧表示', text):
            scopes.append(ScopeCondition(scope_type="BATTLE_POSITION", value="FACEUP"))
        if re.search(r'里侧表示', text):
            scopes.append(ScopeCondition(scope_type="BATTLE_POSITION", value="FACEDOWN"))
        if re.search(r'永续魔法', text) and re.search(r'永续陷阱', text):
            scopes.append(ScopeCondition(scope_type="CARD_TYPE", value="CONTINUOUS_ST"))
        elif re.search(r'永续魔法', text):
            scopes.append(ScopeCondition(scope_type="CARD_TYPE", value="CONTINUOUS_SPELL"))
        elif re.search(r'永续陷阱', text):
            scopes.append(ScopeCondition(scope_type="CARD_TYPE", value="CONTINUOUS_TRAP"))
        if re.search(r'自己场上', text):
            scopes.append(ScopeCondition(scope_type="CONTROL", value="OWN"))
        elif re.search(r'对方场上', text):
            scopes.append(ScopeCondition(scope_type="CONTROL", value="OPPONENT"))
        if re.search(r'怪兽', text) and '永续' not in text:
            scopes.append(ScopeCondition(scope_type="CARD_TYPE", value="MONSTER"))
        # 字段约束
        field_m = re.search(r'「([^」]+)」', text)
        if field_m:
            scopes.append(ScopeCondition(scope_type="ARCHETYPE", value=field_m.group(1)))
        if scopes:
            c.scope_constraints = scopes


# ===== P56-FIX-1: availability二维分层 =====

def _recompute_availability_from_scope(costs: list[CostAtom]):
    """P52-FIX-3: 基于scope_constraints重新计算availability_factor和condition_rarity_penalty
    
    cost_target_availability = product(各scope条件的候选池占比)
    scope_constraints越窄→availability_factor越低→condition_rarity_penalty越高
    
    各scope条件类型的默认候选池占比:
      BATTLE_POSITION FACEUP:    0.70（里侧/表侧约70-30）
      BATTLE_POSITION FACEDOWN:  0.30
      CARD_TYPE MONSTER:         0.55（卡组中怪兽约占55%）
      CARD_TYPE CONTINUOUS_ST:   0.15（永续魔陷占比较低）
      CARD_TYPE CONTINUOUS_SPELL: 0.08
      CARD_TYPE CONTINUOUS_TRAP: 0.07
      CONTROL OWN:               0.50（需要C自身出场控制）
      CONTROL OPPONENT:          0.10（对方场上满足条件更难）
      ARCHETYPE:                 0.35（特定字段的候选池占比）
    """
    _SCOPE_POOL_RATIO: dict[str, float] = {
        "BATTLE_POSITION:FACEUP": 0.70,
        "BATTLE_POSITION:FACEDOWN": 0.30,
        "CARD_TYPE:MONSTER": 0.55,
        "CARD_TYPE:CONTINUOUS_ST": 0.15,
        "CARD_TYPE:CONTINUOUS_SPELL": 0.08,
        "CARD_TYPE:CONTINUOUS_TRAP": 0.07,
        "CONTROL:OWN": 0.50,
        "CONTROL:OPPONENT": 0.10,
        "ARCHETYPE": 0.35,  # 默认字段候选池
    }
    for c in costs:
        if not c.scope_constraints:
            continue
        # 计算product of pool ratios
        pool_product = 1.0
        rarity_penalty = 0.0
        for sc in c.scope_constraints:
            key = f"{sc.scope_type}:{sc.value}" if sc.value else sc.scope_type
            ratio = _SCOPE_POOL_RATIO.get(key, _SCOPE_POOL_RATIO.get(sc.scope_type, 0.80))
            pool_product *= ratio
            # 越窄的scope→越高的稀缺性惩罚
            rarity_penalty += (1.0 - ratio) * 0.5
        # availability_factor = max(原启发值, scope推导值)
        # 取更保守（更低）的值以反映scope约束的不确定性
        c.availability_factor = min(c.availability_factor, max(pool_product, 0.15))
        # condition_rarity_penalty = max(原启发值, scope推导值)
        c.condition_rarity_penalty = max(c.condition_rarity_penalty, min(rarity_penalty, 0.50))


def _populate_availability_layers(costs: list[CostAtom], text: str):
    """P56-FIX-1: 区分deckbuilding_availability（构筑中可得性）和
    gameplay_availability（游戏中动态可得性）
    
    deckbuilding_availability ∈ {0.0, 0.33, 0.67, 1.0}:
      0.0 = 完全不可得（如cost要求特定卡名但D中无该卡）
      0.33 = 难得（如cost要求稀有类型卡）
      0.67 = 中等（如cost要求常见场上类型）
      1.0 = 完全可得（如cost仅需自身或手卡资源）
    
    gameplay_availability: 游戏中该cost实际可被支付的动态概率
    """
    for c in costs:
        # 手卡cost → 构筑中总可投入，游戏中随时可支付
        if c.type in ("COST_DISCARD", "COST_TRIBUTE_SELF", "COST_BANISH_SELF",
                       "COST_SEND_SELF_TO_GY_FROM_HAND", "COST_SELF_LP_HALF",
                       "COST_LP"):
            c.deckbuilding_availability = 1.0
            c.gameplay_availability = 1.0
        # 场上特定类型cost → 构筑中需投入该类型卡，游戏中需先出场
        elif c.type in ("COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY",):
            c.deckbuilding_availability = 0.67  # 需投入永续魔陷
            c.gameplay_availability = c.availability_factor  # 场上存在概率
        # 场上任意怪兽cost → 构筑中总是有怪兽
        elif c.type in ("COST_TRIBUTE", "COST_DESTROY_OWN"):
            c.deckbuilding_availability = 0.67
            c.gameplay_availability = c.availability_factor
        # 墓地cost → 构筑中可投入，游戏中需先送墓
        elif c.type in ("COST_BANISH", "COST_BANISH_SELF_FROM_GY"):
            c.deckbuilding_availability = 1.0
            c.gameplay_availability = 0.65
        # 场上除外cost → 需先上场再除外
        elif c.type in ("COST_BANISH_SELF_FROM_FIELD",):
            c.deckbuilding_availability = 0.67
            c.gameplay_availability = c.availability_factor
        # 额外cost → 需先出场
        elif c.type in ("COST_DETACH_XYZ_MATERIAL", "COST_DETACH_XYZ_MATERIAL_MULTI"):
            c.deckbuilding_availability = 0.67
            c.gameplay_availability = 0.85
        # 阈值解放cost
        elif c.type == "COST_TRIBUTE_THRESHOLD":
            c.deckbuilding_availability = 0.67
            c.gameplay_availability = c.availability_factor
        # P50-FIX-8: 从卡组除外指定卡名→需投入该卡名，在卡组中即可
        elif c.type == "COST_BANISH_FROM_DECK_NAMED":
            c.deckbuilding_availability = 0.33  # 需投入指定卡名到卡组
            c.gameplay_availability = 0.80  # 卡在卡组中即可支付
        # P52-FIX-10: 文本型cost（无具体数值/未归类）→ 保守估计0.50
        # spec §4.1.1: 若cost为文本型（无具体数值）→ feasibility=0.50（默认，保守估计）
        else:
            c.deckbuilding_availability = 0.50  # 保守估计
            c.gameplay_availability = 0.50      # 保守估计
        # P56-FIX-1: availability_factor = deckbuilding_availability × gameplay_availability
        c.availability_factor = c.deckbuilding_availability * c.gameplay_availability
