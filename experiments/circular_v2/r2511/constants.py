"""Fixed card pool, extra deck and hand-space constants (R25.11)."""
from itertools import product

# Order matches the experiment brief: A..G.
COMPONENTS = (60764609, 98567237, 97651498, 96576187, 28803166, 19000848,
              71593652)
LABELS = ("A_duanzao", "B_yongsheng", "C_lurrie", "D_wei", "E_luolei",
          "F_buyou", "G_tianguo")
NAMES_ZH = ("刻印群魔的刻魔锻冶师", "刻魔的咏圣", "魔轰神 路里",
            "光道恶魔 魏丝", "红泪之魔 落泪", "夜明之光 布幽", "天国之乱")
N = len(COMPONENTS)
MAX_COPIES = 3
DECK_SIZE = 40
HAND_SIZE = 5
EXTRA_FIXED = (2463794, 49867899, 28143384, 46640168, 46640168)
EXTRA_LABELS = {2463794: "刻魔的镇魂棺", 49867899: "刻魔的大圣棺",
                28143384: "大气吸收者", 46640168: "刻魔 落泪之日"}
FILLER_NEED = DECK_SIZE - N * MAX_COPIES  # 19 when 3 copies of each component


def all_vectors():
    for v in product(range(MAX_COPIES + 1), repeat=N):
        yield v


def all_hand_multisets(max_total=HAND_SIZE):
    """All component count vectors h with 0 <= h_i <= 3, sum <= 5.

    Fillers fill the remaining 5 - sum(h) hand slots.
    """
    out = []
    for h in product(range(MAX_COPIES + 1), repeat=N):
        if sum(h) <= max_total:
            out.append(h)
    return out


def vector_sum(v):
    return int(sum(v))


def comp_index(cid):
    try:
        return COMPONENTS.index(int(cid))
    except ValueError:
        return None


def names_table():
    return {"cids": list(COMPONENTS), "labels": list(LABELS),
            "names_zh": list(NAMES_ZH), "extra_fixed": list(EXTRA_FIXED)}
