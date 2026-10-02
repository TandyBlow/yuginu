"""_scope — 由 cost_extractor.py 拆出"""


import re
from model.card import CostAtom, ScopeCondition, DISCARD_SUBTYPE_COST_TYPES
from ._events import _build_cost_events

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
    } | DISCARD_SUBTYPE_COST_TYPES)
    for c in costs:
        # 自指向cost跳过scope约束提取（卡支付自身，不依赖外部卡）
        if c.type in _SELF_COST_TYPES:
            continue
        # COST_REVEAL_WITH_ATTRIBUTE: 保留 extract 阶段填的属性 scope（观看需求）
        if c.type == "COST_REVEAL_WITH_ATTRIBUTE":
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
        # 字段约束——优先取紧邻目标名词的括号（「斩机 圆武」以外的1只「斩机」怪兽 → 「斩机」），
        # 避免把"以外的"子句里的卡名误当字段；无名词限定则回退首个括号（旧行为）
        field_m = re.search(r'「([^」]+)」\s*(?:怪兽|魔法|陷阱|卡)', text)
        if not field_m:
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
        "ATTRIBUTE": 0.17,  # 单属性候选池占比（光暗水火风地炎神~1/6）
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
        # 含 COST_DISCARD 限定子类型（P58）：基础惩罚已编码收窄池，availability 保持 1.0
        if c.type in ("COST_DISCARD", "COST_TRIBUTE_SELF", "COST_BANISH_SELF",
                       "COST_SEND_SELF_TO_GY_FROM_HAND", "COST_SELF_LP_HALF",
                       "COST_BANISH_DECK_TOP",
                       "COST_LP") or c.type in DISCARD_SUBTYPE_COST_TYPES:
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


def _postprocess_costs(costs, text):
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
