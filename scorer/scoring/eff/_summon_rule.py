"""scoring.eff._summon_rule — 固有自召(INHERENT_SUMMON)的召唤资源成本。

Type 1 SUMMON_RULE 是纯限制声明,已迁为 ceffects[0] 声明原子,不再出现在 row1;
此处只读 Type 2 INHERENT_SUMMON 的 INHERENT_SUMMON_COST 结构化 payload(parser 语义化,
正则与 parser/text_parser/_metadata_atoms._extract_inherent_summon_cost 逐字一致,零漂移)。
"""

from model.card import Card, TriggerCondition, ROW_MAIN
from model.card import get_trigger_condition, iter_effect_groups_full, meta_value
from probability_tables import (
    SUMMON_RULE_BANISH_NAMED_DECK_1, SUMMON_RULE_BANISH_NAMED_DECK_2PLUS,
    SUMMON_RULE_SEND_GY_FROM_HAND, SUMMON_RULE_BANISH_OWN_GY, SUMMON_RULE_TRIBUTE,
)


def extract_summon_rule_cost(card: Card) -> dict:
    """提取 INHERENT_SUMMON 的召唤资源成本(结构化 payload),无则空 dict。"""
    for _, full, _ in iter_effect_groups_full(card, ROW_MAIN):
        if get_trigger_condition(full) == TriggerCondition.INHERENT_SUMMON:
            return meta_value(full, 'INHERENT_SUMMON_COST', {}) or {}
    return {}


def _inherent_summon_unpayable(card: Card, deck: list[Card] | None) -> bool:
    """死卡谓词:固有自召的指名代价在 D 中 0 供给 → 召唤发不出来。

    与 scoring/icp/_cost._has_unpayable_cost 同一裁决:付不起 ≠ 成本更大,
    是效果发不出来 → 收益归零。此前该事实只走分母 +5 罚款,COSTS 原子却判死,
    同一事实两套判决——2026-10-02 统一入闸门。
    已知局限:send_to_gy_from_hand 的 payload 未存指名卡名,无法查 D 供给,不在本谓词范围。
    """
    if deck is None:
        return False
    isc = extract_summon_rule_cost(card)
    card_name = isc.get('banish_deck_named')
    if not card_name:
        return False
    return sum(1 for c in deck if c.cname == card_name) == 0


def calculate_summon_rule_cost(card: Card, deck: list[Card] | None) -> float:
    """召唤资源成本折算进 EFF 分母(P50-FIX-4)。deck 为 None 时不计。"""
    if deck is None:
        return 0.0
    isc = extract_summon_rule_cost(card)
    if not isc:
        return 0.0

    cost = 0.0
    # 模式1:"从手卡·卡组把1只「XX」除外"→按 D 中存量分档;
    # 0 张为付不起,由 _inherent_summon_unpayable 闸门归零收益(EFF 恒 0),分母不再计价
    card_name = isc.get('banish_deck_named')
    if card_name:
        target_count = sum(1 for c in deck if c.cname == card_name)
        if target_count == 1:
            cost += SUMMON_RULE_BANISH_NAMED_DECK_1
        elif target_count >= 2:
            cost += SUMMON_RULE_BANISH_NAMED_DECK_2PLUS
    # 模式2:"从手卡把1只「XX」送去墓地"
    if isc.get('send_to_gy_from_hand'):
        cost += SUMMON_RULE_SEND_GY_FROM_HAND
    # 模式3:"把自己墓地X只「XX」除外"
    if isc.get('banish_own_gy'):
        cost += SUMMON_RULE_BANISH_OWN_GY
    # 模式4:解放——COST_TRIBUTE_THRESHOLD 已有 ICP 计分,此处仅叠加卡位成本
    if isc.get('tribute'):
        cost += SUMMON_RULE_TRIBUTE
    return cost
