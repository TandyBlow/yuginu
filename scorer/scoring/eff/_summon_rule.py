from model.card import get_trigger_condition

"""_summon_rule — 由 scoring/eff.py 拆出"""

import re
from typing import Optional


from model.card import Card, TriggerCondition, ROW_MAIN
from utils import clamp, converge_factor_for_threshold
from probability_tables import STAT_EXPECT

def extract_summon_rule_text(card: Card) -> str:
    """提取SUMMON_RULE/INHERENT_SUMMON的文本部分

    2026-08-11 Type1/Type2 拆分后：Type 2（INHERENT_SUMMON）的召唤 cost 文本
    也计入 EFF 分母（如门之守护神"解放三魔神"）。
    """
    for eff in card.ceffects[ROW_MAIN]:
        if get_trigger_condition(eff) in (
            TriggerCondition.SUMMON_RULE, TriggerCondition.INHERENT_SUMMON,
        ):
            return eff.effect_text or ''
    return ''


def calculate_summon_rule_cost(card: Card, deck: list[Card] | None) -> float:
    """计算SUMMON_RULE中资源消耗的EFF成本

    spec §7 P50-FIX-4
    """
    if deck is None:
        return 0.0
    sr_text = extract_summon_rule_text(card)
    if not sr_text:
        return 0.0

    cost = 0.0
    # 模式1："从手卡·卡组把1只「XX」除外"→COST_BANISH_FROM_DECK_NAMED
    m = re.search(r'从(?:手卡·卡组|卡组)把(\d+)只「([^」]+)」除外', sr_text)
    if m:
        card_name = m.group(2)
        target_count = sum(1 for c in deck if c.cname == card_name)
        if target_count == 0:
            cost += 5.0
        elif target_count == 1:
            cost += 3.5
        else:
            cost += 2.0
    # 模式2："从手卡把1只「XX」送去墓地"
    if re.search(r'从手卡把(\d+)只「([^」]+)」送去墓地', sr_text):
        cost += 2.0
    # 模式3："把自己墓地X只「XX」除外"
    if re.search(r'把自己墓地的.{0,10}「([^」]+)」除外', sr_text):
        cost += 1.5
    # 模式4：COST_TRIBUTE_THRESHOLD已有icp计分，这里仅叠加卡位成本
    if '解放' in sr_text or 'COST_TRIBUTE' in sr_text:
        cost += 1.0
    return cost


# ============================================================
# P40-2: calculate_stat_opportunity_cost（通常怪兽stat机会成本）
# ============================================================
