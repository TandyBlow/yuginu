"""Card pools, IDs and hand-space constants for R25.12."""

# Fiendsmith four main-deck components (A,B,C,D order kept from R25.11.2)
COMPONENTS = (60764609, 98567237, 97651498, 28803166)
LABELS = ("A_duanzao", "B_yongsheng", "C_lurrie", "D_luolei")
NAMES_ZH = ("刻印群魔的刻魔锻冶师", "刻魔的咏圣", "魔轰神 路里",
            "红泪之魔 落泪")
N = 4
MAX_COPIES = 3
DECK_SIZE = 40
HAND_SIZE = 5

REQUIEM = 2463794
SEQ = 49867899
LACRIMA_F = 46640168
DESIRAE = 82135803
REX = 11464648
CAESAR = 79559912
EXTRA_FS = (REQUIEM, SEQ, LACRIMA_F, DESIRAE, REX, CAESAR)
NECROQUIP = 93860227
EXTRA_FS_NEC = EXTRA_FS + (NECROQUIP,)
EXTRA_NAMES_ZH = {
    REQUIEM: "刻魔的镇魂棺", SEQ: "刻魔的大圣棺", LACRIMA_F: "刻魔 落泪之日",
    DESIRAE: "刻魔 震怒之日", REX: "刻魔 赫赫君王",
    CAESAR: "DDD 怒涛大王 决策凯撒", NECROQUIP: "优丽的灵镜姬"}

# Magical Musket setcode 264
MUSKET_MONSTERS = (5230799, 31629407, 32841045, 68024506, 68246154,
                   94418111, 30907810)
MUSKET_LINKS = (71791814, 3287359)
MUSKET_SPELLTRAPS = (20745268, 29628180, 47810543, 66149377, 67901914,
                     92534075, 93356623)
MUSKET_NAMES_ZH = {
    5230799: "魔弹射手 小子", 31629407: "魔弹射手 斯塔尔",
    32841045: "魔弹射手 卡斯帕", 68024506: "魔弹射手 灾星",
    68246154: "魔弹射手 医生", 94418111: "魔弹射手 狂野",
    30907810: "魔弹恶魔 萨米尔", 71791814: "魔弹射手 马克斯",
    3287359: "魔弹恶魔 卡斯帕", 20745268: "魔弹-亡命之徒",
    29628180: "魔弹-死者连发", 47810543: "魔弹-血色之冠",
    66149377: "魔弹-舞动之针", 67901914: "魔弹-无尽内啡肽",
    92534075: "魔弹-恶魔交易", 93356623: "魔弹-交叉统治者"}

ASH = 14558127
VEILER = 97268402
IMPERM = 10045474
MAXXC = 23434538
HANDTRAPS = (ASH, VEILER, IMPERM)
HANDTRAP_NAMES = {ASH: "灰流丽", VEILER: "效果遮蒙者",
                  IMPERM: "无限泡影", MAXXC: "增殖的G"}

# Other light-fiends used in R25.12 probes
WEI = 96576187
BUYOU = 19000848
TIANGUO = 71593652
CHAI = 89631139

MODES = ("strict", "cost_only")

# P0 representative count vectors
P0_VECTORS = ("1002", "1111", "1112", "2111", "3110", "3311")

# Host resource classes (P2/P3)
RES_CLASSES = ("N", "S", "L", "G", "B", "D", "I", "Z")


def vec_from_key(key):
    return tuple(int(c) for c in str(key))


def vec_key(vec):
    return "".join(str(int(x)) for x in vec)


def comp_index(cid):
    try:
        return COMPONENTS.index(int(cid))
    except ValueError:
        return None


def name_zh(cid):
    cid = int(cid)
    return (EXTRA_NAMES_ZH.get(cid) or MUSKET_NAMES_ZH.get(cid) or
            HANDTRAP_NAMES.get(cid) or str(cid))
