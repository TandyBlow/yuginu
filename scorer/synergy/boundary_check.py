"""
synergy/boundary_check.py — §9 边界情况穷举验证
"""

from model.card import Card, CardType, MonsterType


# §9.1: "离场"的完整穷举 (21 cases)
LEAVE_FIELD_SCENARIOS = [
    ("BATTLE_DESTROYED", "被战斗破坏", True, "送墓/除外"),
    ("EFFECT_DESTROYED", "被效果破坏", True, ""),
    ("SENT_TO_GY_BY_EFFECT", "被效果直接送墓", True, "非破坏"),
    ("BANISHED_FROM_FIELD", "从场上除外", True, ""),
    ("RETURNED_TO_HAND", "回到手卡", True, ""),
    ("RETURNED_TO_DECK", "回到卡组", True, ""),
    ("RETURNED_TO_EXTRA", "回到额外卡组", True, "仅额外怪兽"),
    ("TRIBUTED", "被解放", True, ""),
    ("USED_AS_SYNCHRO", "作为同调素材送去墓地", True, ""),
    ("USED_AS_LINK", "作为链接素材送去墓地", True, ""),
    ("USED_AS_FUSION", "作为融合素材", True, "视情况"),
    ("XYZ_MATERIAL_DETACHED", "超量素材被取除", False, "超量素材不算在场上"),
    ("CONTROL_TRANSFER", "控制权转移", False, "怪兽仍留在场上"),
    ("FLIPPED_FACEDOWN", "变成里侧守备", False, "仍在场上"),
    ("ABSORBED_AS_EQUIP", "被装备卡吸收", True, "从怪兽区移到魔陷区"),
    ("SELF_RETURN_COST", "自身回手(cost)", True, "作为cost"),
    ("TEMPORARY_BANISH", "暂时除外", True, "暂时性"),
    ("PERMANENT_EFFECT_LEAVE", "因永续效果离场", False, "不触发"),
    ("FUSION_MATERIAL_SENT", "融合召唤素材送墓", False, "通常不算离场触发"),
    ("FROM_GY_TO_DECK", "从墓地回卡组", False, "不在场上"),
    ("FROM_GY_BANISH", "从墓地除外", False, "不在场上"),
]


# §9.3: "抽卡次数"提取的完整覆盖 (8 patterns)
DRAW_PATTERNS = [
    (r"从(自己)?卡组抽(\d+)张", "标准抽卡"),
    (r"抽(\d+)张.*(丢弃|舍弃)(\d+)张", "抽后丢弃"),
    (r"直到手卡变成(\d+)张.*抽", "定向补牌"),
    (r"对方.*抽(\d+)张", "对方抽卡"),
    (r"双方.*抽(\d+)张", "双方抽卡"),
    (r"(每次|每).*(准备阶段|结束阶段).*抽(\d+)张", "阶段抽卡"),
    (r"抽(\d+)张.*(给.*观看|展示)", "抽卡展示"),
    (r"抽.*(每个|每\d+).*(\d+)张", "条件抽卡"),
]


# §9.4: "不能通常召唤"相关文本的完整处理 (10 patterns)
CANNOT_NORMAL_SUMMON_PATTERNS = [
    (r"这张卡不能通常召唤", "完全不能通召", "isd_only_special"),
    (r"这张卡不能特殊召唤", "完全不能特召", "isd_only_normal"),
    (r"这张卡不能从卡组特殊召唤", "仅不能从卡组特召", "isd_partial"),
    (r"这张卡不用融合召唤不能特殊召唤", "仅能融合召唤", "isd_fusion_only"),
    (r"这张卡不用同调召唤不能特殊召唤", "仅能同调召唤", "isd_synchro_only"),
    (r"这张卡不用超量召唤不能特殊召唤", "仅能超量召唤", "isd_xyz_only"),
    (r"这张卡不用链接召唤不能特殊召唤", "仅能链接召唤", "isd_link_only"),
    (r"这张卡从额外卡组只能通过.*特殊召唤", "正规出场限制", "isd_formal"),
    (r"这张卡可以.*从手卡特殊召唤", "有自特召手段", "isd_improved"),
    (r"这张卡召唤·反转召唤·特殊召唤成功时", "不限召唤方式", "isd_trigger"),
    (r"这张卡不用.*不能特殊召唤.*这个方法特殊召唤成功时", "限定方式+效果绑定", "isd_bound"),
]


def validate_boundary_coverage(cards: list[Card]) -> dict:
    """验证§9边界情况是否在卡池中被覆盖"""
    results = {
        "leave_field_cases_covered": 0,
        "draw_patterns_matched": 0,
        "cannot_ns_cases_found": 0,
        "unhandled_cards": [],
    }
    
    import re
    
    for card in cards:
        text = card.effect_text
        card_issues = []
        
        # Check leave field scenarios
        for scenario, pattern, _, _ in LEAVE_FIELD_SCENARIOS:
            if pattern in text:
                results["leave_field_cases_covered"] += 1
        
        # Check draw patterns
        for pat, desc in DRAW_PATTERNS:
            if re.search(pat, text):
                results["draw_patterns_matched"] += 1
        
        # Check cannot normal summon patterns
        for pat, desc, _ in CANNOT_NORMAL_SUMMON_PATTERNS:
            if re.search(pat, text):
                results["cannot_ns_cases_found"] += 1
        
        if card_issues:
            results["unhandled_cards"].append((card.name, card_issues))
    
    return results
