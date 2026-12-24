"""Fixed deck identities and data splits for R22 experiments."""
from . import paths

DEV_SEEDS = list(range(15001, 15021))
EVAL_SEEDS = list(range(14201, 14301))
DEBUG_SEEDS = list(range(14101, 14131))

DECKS = {
    "zhanji": {
        "deck": paths.USER_ZHANJI,
        "opp": paths.USER_YAOSHENG,
        "r21_key": "zhanji_human",
        "label": "斩机",
    },
    "yaosheng": {
        "deck": paths.USER_YAOSHENG,
        "opp": paths.USER_ZHANJI,
        "r21_key": "yaosheng_human",
        "label": "耀圣",
    },
    "hero": {
        "deck": paths.ROOT / "experiments/circular_v2/r22/decks/hero_third.ydk",
        "opp": paths.USER_ZHANJI,
        "r21_key": None,
        "label": "英雄",
    },
}


def deck_paths(tag):
    d = DECKS[tag]
    return str(d["deck"]), str(d["opp"])


def parse_seeds(spec):
    out = []
    for part in str(spec).split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            out.extend(range(int(a), int(b) + 1))
        else:
            out.append(int(part))
    return out
