"""
context/banlist.py — 禁限卡表权重修正
"""

# 2024.10 OCG 禁限卡表 (部分)
# 格式: {card_id: status}
# status: 0=禁止, 1=限制, 2=准限制

BANLIST_OCG_2024_10 = {
    # 禁止卡
    82301904: 0,  # 胜利龙
    85602018: 0,  # 黑森林的魔女
    34103615: 0,  # 电子壶
    # ... (完整列表需外部数据源)
    
    # 限制卡 (1张)
    23434538: 1,  # 增殖的G
    14558127: 1,  # 灰流丽
    24224830: 1,  # 墓穴的指名者
    83764718: 1,  # 死者苏生
    18144506: 1,  # 鹰身女妖的羽毛扫
    41420027: 1,  # 神之宣告
    10045474: 1,  # 无限泡影
    14532163: 1,  # 闪电风暴
    # 准限制卡 (2张)
}

BANLIST_STATUS_WEIGHT = {
    0: 0.0,   # 禁止: 不可用
    1: 0.85,  # 限制: 只能带1张，权重降低
    2: 0.95,  # 准限制: 可带2张
    None: 1.0, # 无限制
}


def get_banlist_weight(card_id: int, banlist: dict | None = None) -> float:
    """获取禁限卡表权重"""
    if banlist is None:
        banlist = BANLIST_OCG_2024_10
    status = banlist.get(card_id)
    return BANLIST_STATUS_WEIGHT.get(status, 1.0)


def apply_banlist_to_scores(scores: list[dict], banlist: dict | None = None) -> list[dict]:
    """对评分结果应用禁限卡表修正"""
    for s in scores:
        weight = get_banlist_weight(s.get("card_id", 0), banlist)
        s["total"] = round(s["total"] * weight, 1)
        s["banlist_weight"] = weight
    return scores
