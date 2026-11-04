"""_summon_rule — 由 scoring/eff.py 拆出"""

from model.card import Card, TriggerCondition, ROW_MAIN, iter_effect_groups_full
from model.card import get_trigger_condition, meta_value

def extract_summon_rule_cost(card: Card) -> dict:
    """提取 INHERENT_SUMMON（Type 2 固有自召）的召唤资源成本（结构化 payload）。

    2026-08-13 迁移：Type 1 SUMMON_RULE 是纯限制声明（无玩家动作、无 cost），其
    资源成本已随 Type 1/Type 2 拆分归入 INHERENT_SUMMON（含玩家动作的召唤 cost，
    如门之守护神"解放三魔神"）。SUMMON_RULE 迁为声明原子后不再出现在 row1，
    此处只读 INHERENT_SUMMON 的 INHERENT_SUMMON_COST 原子（parser 已语义化）。
    """
    for _, full, _ in iter_effect_groups_full(card, ROW_MAIN):
        if get_trigger_condition(full) == TriggerCondition.INHERENT_SUMMON:
            return meta_value(full, 'INHERENT_SUMMON_COST', {}) or {}
    return {}


def calculate_summon_rule_cost(card: Card, deck: list[Card] | None) -> float:
    """计算SUMMON_RULE中资源消耗的EFF成本

    spec §7 P50-FIX-4
    """
    if deck is None:
        return 0.0
    isc = extract_summon_rule_cost(card)
    if not isc:
        return 0.0

    cost = 0.0
    # 模式1："从手卡·卡组把1只「XX」除外"→COST_BANISH_FROM_DECK_NAMED
    card_name = isc.get('banish_deck_named')
    if card_name:
        target_count = sum(1 for c in deck if c.cname == card_name)
        if target_count == 0:
            cost += 5.0
        elif target_count == 1:
            cost += 3.5
        else:
            cost += 2.0
    # 模式2："从手卡把1只「XX」送去墓地"
    if isc.get('send_to_gy_from_hand'):
        cost += 2.0
    # 模式3："把自己墓地X只「XX」除外"
    if isc.get('banish_own_gy'):
        cost += 1.5
    # 模式4：COST_TRIBUTE_THRESHOLD已有icp计分，这里仅叠加卡位成本
    if isc.get('tribute'):
        cost += 1.0
    return cost
