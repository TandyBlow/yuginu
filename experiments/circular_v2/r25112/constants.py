"""Fixed four-card pool, extra pool and hand-space constants (R25.11.2)."""
from itertools import product

COMPONENTS = (60764609, 98567237, 97651498, 28803166)
LABELS = ("A_duanzao", "B_yongsheng", "C_lurrie", "D_luolei")
NAMES_ZH = ("刻印群魔的刻魔锻冶师", "刻魔的咏圣", "魔轰神 路里",
            "红泪之魔 落泪")
N = len(COMPONENTS)
MAX_COPIES = 3
DECK_SIZE = 40
HAND_SIZE = 5

EXTRA_BASE = (2463794, 49867899, 46640168, 82135803, 11464648, 79559912)
EXTRA_LOOSE = tuple(EXTRA_BASE) + tuple(EXTRA_BASE)
EXTRA_NAMES_ZH = {
    2463794: "刻魔的镇魂棺", 49867899: "刻魔的大圣棺",
    46640168: "刻魔 落泪之日", 82135803: "刻魔 震怒之日",
    11464648: "刻魔 赫赫君王", 79559912: "DDD 怒涛大王 决策凯撒"}
EXTRA_CAPS = {"base": {c: 1 for c in EXTRA_BASE},
              "loose": {c: 2 for c in EXTRA_BASE}}
MODES = ("strict", "cost_only")


def all_vectors():
    return list(product(range(MAX_COPIES + 1), repeat=N))


def all_hand_multisets(max_total=HAND_SIZE):
    return [h for h in product(range(MAX_COPIES + 1), repeat=N)
            if sum(h) <= max_total]


def vector_sum(v):
    return int(sum(v))


def hand_key(h):
    return "".join(str(int(x)) for x in h)


def comp_index(cid):
    try:
        return COMPONENTS.index(int(cid))
    except ValueError:
        return None


def extra_deck(variant="base"):
    return list(EXTRA_BASE if variant == "base" else EXTRA_LOOSE)


def extra_caps(variant="base"):
    return dict(EXTRA_CAPS[variant])


def names_table():
    return {"cids": list(COMPONENTS), "labels": list(LABELS),
            "names_zh": list(NAMES_ZH), "extra_base": list(EXTRA_BASE),
            "extra_names_zh": {str(k): v for k, v in EXTRA_NAMES_ZH.items()}}
