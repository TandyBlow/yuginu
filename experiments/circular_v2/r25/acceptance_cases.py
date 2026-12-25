"""Acceptance-only card/deck data (never imported by generic solvers)."""
from pathlib import Path

V2 = Path(__file__).resolve().parent.parent
R23_DECKS = V2 / "r23/decks"
R6_ACCEPT = V2 / "r6_acceptance"
R5_DECKS = V2 / "r5_decks"

ZHANJI_ORIGINAL = R23_DECKS / "zhanji.ydk"
ZHANJI_CANDIDATE = R6_ACCEPT / "原神_candidate.ydk"
YAOSHENG_ORIGINAL = R23_DECKS / "yaosheng.ydk"
YAOSHENG_CANDIDATE = R6_ACCEPT / "耀圣_candidate.ydk"

# Player hypothesis pieces (verification data, not generic rules).
ZHANJI = {
    "spell_trap_negate": [64211118, 92422871],
    "field_core": [64211118, 39138610],
    "set_trap": [87804365],
    "opponent_xyz": [88021907],
    "opponent_material": [17946349],
    "accel_driver": [74652966, 13203964],
    "darkfluid": [68934651],
    "six_impedance_cards": [64211118, 92422871, 39138610, 88021907,
                            17946349, 13203964, 68934651],
    "all_cards": [64211118, 92422871, 39138610, 87804365, 88021907,
                  17946349, 74652966, 13203964, 68934651],
    "overlay_only": [13203964],
    "expected_impedance_units": 6,
    "expected_discard_units": 1,
    "expected_discard_cards": 1,
}

YAOSHENG = {
    "base": [84815190, 50954680, 24092792],
    "common_extra": [33158448, 79606837],
    "lower": [13597785, 59581480, 56651978, 85976588],
    "jail_axis": [25661743, 70488851, 10266279, 12375297, 97556336,
                  5914858],
    "overlay_only": [5559570],
    "all_cards": [84815190, 50954680, 24092792, 33158448, 79606837,
                  13597785, 59581480, 56651978, 85976588, 5559570,
                  10266279, 70488851, 25661743, 12375297, 97556336,
                  5914858],
    "soritsu_present": False,
    "soritsu_id": 48546368,
    "nikko_id": 79606837,
    "nickname_notes": {
        "小绿": "耀圣之风诗 蕾吉娜 56651978 (R6 play_around hypothesis)",
        "红阵": "耀圣之诗～狂奏之狂想曲～ 24092792",
        "公式": "方程式运动员 电光赛道名将 33158448",
        "崇光": "不在卡组；卡组含虹光之宣告者 79606837，不能等同",
    },
}
