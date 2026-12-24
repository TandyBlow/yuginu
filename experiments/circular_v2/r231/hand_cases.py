"""Static Chinese labels and R24 hand cases."""
ROLE_ZH = {
    "starter_direct": "直接动点", "starter_indirect": "间接动点",
    "starter_pseudo": "伪一卡动点", "starter_conditional": "条件动点",
    "starter_extender": "动补一体", "extender_pre": "前场补点",
    "extender_post": "后场补点", "extender_any": "补点",
    "search_access": "有可检索目标", "random_gain": "随机收益",
    "engine_piece": "展开件", "material_for_extra": "额外素材",
    "support": "辅助", "interaction": "交互", "terminal_resource": "终场资源",
    "revive_utility": "墓地苏生", "normal_summon_body": "通召身板",
    "hand_brick": "手牌废件/当前不可用状态",
}

SAMPLES = {
    "zhanji": [36521307, 16360142],
    "yaosheng": [13597785, 59581480],
    "hero": [40044918, 32807846],
    "icebarrier_built": [18319762, 9396662],
    "fiendsmith": [2463794, 57774843],
    "labrynth": [2347656, 2511],
}

HANDS = [
    ("h01_one_starter_4_bricks", "zhanji",
     [36521307, 94145021, 57160136, 3723262, 30118811], {}),
    ("h02_two_starters_contest_normal", "zhanji",
     [36521307, 16360142], {"normal_used": 0}),
    ("h03_starter_plus_legal_extender", "zhanji",
     [36521307, 16360142], {}),
    ("h04_starter_plus_mismatched", "hero",
     [40044918, 14558127], {}),
    ("h05_starter_two_same_name", "zhanji",
     [36521307, 36521307], {}),
    ("h06_pseudo_plus_usable_cost", "icebarrier_built",
     [18319762, 9396662], {}),
    ("h07_pseudo_plus_harmful_cost", "icebarrier_built",
     [18319762, 23950192], {}),
    ("h08_search_targets_in_hand", "hero",
     [32807846, 40044918, 14558127], {}),
    ("h09_deck_targets_in_hand", "icebarrier_built",
     [18319762, 9396662, 23950192], {"normal_used": 1}),
    ("h10_five_bricks_combine", "icebarrier_built",
     [9396662, 50088247, 23950192, 23950192, 18319762], {}),
]
