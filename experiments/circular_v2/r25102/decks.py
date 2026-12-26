"""Concrete deck construction, YDK parsing and deck availability counters."""
from collections import Counter
from pathlib import Path

from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r2510 import pool as PL

from experiments.circular_v2.r25102 import paths as P

_FRESH = {}


def fresh_pool():
    """Pool whose actions are rebuilt from current semantics code."""
    p = _FRESH.get("p")
    if p is None:
        base = PL.load_pool("all")
        p = PL.Pool("all_r25102", base.main, base.extra, actions={},
                    source="r25102-fresh-semantics")
        _FRESH["p"] = p
    return p

COMPONENT_CIDS = (98567237, 60764609, 97651498, 96576187, 28803166,
                  19000848, 71593652)
COMPONENT_NAMES = {
    98567237: "刻魔的咏圣", 60764609: "刻印群魔的刻魔锻冶师",
    97651498: "魔轰神 路里", 96576187: "光道恶魔 魏丝",
    28803166: "红泪之魔 落泪", 19000848: "夜明之光 布幽",
    71593652: "天国之乱"}
EXTRA_CORE = (2463794, 49867899, 28143384)
EXTRA_UNLOCK = (46640168,)
WEI = 96576187
LURRIE = 97651498
TARGET = 98567237

FILLER_EXCLUDE_FILTERS = (
    {"race_groups": [{"bits": 8}]},
    {"race_groups": [{"bits": 4}]},
    {"attr_groups": [{"bits": 16}]},
    {"setcards": [432]},
    {"setcards": [56]},
)


def _filler_ok(cid):
    m = C.meta(int(cid))
    typ = int(m.get("type") or 0)
    if (typ & 0x21) != 0x1:
        return False
    if typ & (0x4000 | 0x40 | 0x2000 | 0x800000 | 0x4000000 | 0x1000000):
        return False
    lv = int(m.get("level") or 0)
    if not (1 <= lv <= 4):
        return False
    if int(m.get("race") or 0) in (4, 8):
        return False
    if int(m.get("attribute") or 0) == 16:
        return False
    sc = int(m.get("setcode") or 0)
    codes = [(sc >> (16 * i)) & 0xFFFF for i in range(4)]
    if any(c in (432, 56) for c in codes if c):
        return False
    return True


def neutral_fillers(pool, n=40):
    out = []
    for cid in pool.main:
        if not _filler_ok(cid):
            continue
        if any(pool.matches(cid, f) for f in FILLER_EXCLUDE_FILTERS):
            continue
        out.append(int(cid))
        if len(out) >= n:
            break
    return out


def build_component_deck(pool, counts=None, extra=None, size=40,
                         fillers=None):
    counts = counts or {}
    fillers = list(fillers or neutral_fillers(pool, 60))
    main, fi = [], 0
    for cid in COMPONENT_CIDS:
        main += [int(cid)] * int(counts.get(cid, 0))
    while len(main) < int(size):
        main.append(int(fillers[fi % len(fillers)]))
        fi += 1
    if extra is None:
        extra = list(EXTRA_CORE)
    extra = [int(c) for c in extra]
    return {"name": "component_deck", "main": main, "extra": extra,
            "fillers": sorted(set(fillers[:fi]) or
                              set(neutral_fillers(pool, 60)))}


def deck_from_counts(pool, counts=None, extra=None, size=40):
    """Uniform component deck; defaults to 1 copy of each component."""
    if counts is None:
        counts = {c: 1 for c in COMPONENT_CIDS}
    return build_component_deck(pool, counts=counts, extra=extra, size=size)


def parse_ydk(path):
    main, extra, side = [], [], []
    cur = main
    raw = Path(path).read_text(encoding="utf-8-sig", errors="replace")
    for line in raw.splitlines():
        s = line.strip()
        if not s:
            continue
        if s.startswith("#"):
            if s == "#main":
                cur = main
            elif s == "#extra":
                cur = extra
            elif s == "!side":
                cur = side
            continue
        if s.startswith("!"):
            if s == "!side":
                cur = side
            continue
        try:
            cur.append(int(s))
        except ValueError:
            continue
    return {"name": Path(path).stem, "main": main, "extra": extra,
            "side": side, "path": str(path)}


def load_ydk(name_or_path):
    p = Path(name_or_path)
    if not p.exists():
        for base in (P.V2 / "r23" / "decks", P.V2 / "r25_results" / "decks",
                     P.V2 / "r259_results" / "decks"):
            for ext in (".ydk", ""):
                q = base / (str(name_or_path) + ext)
                if q.exists():
                    p = q
                    break
            if p.exists():
                break
    if not p.exists():
        raise FileNotFoundError(str(name_or_path))
    return parse_ydk(p)


def counts(cids):
    return Counter(int(c) for c in cids)


def validate_hand(deck, hand):
    mc, hc = counts(deck["main"]), counts(hand)
    missing = {c: int(n - mc.get(c, 0)) for c, n in hc.items()
               if n > mc.get(c, 0)}
    return {"ok": not missing and len(hand) <= 5,
            "missing_from_deck": missing, "hand_size": len(hand)}


def deck_availability(deck, hand):
    av = counts(deck["main"]) - counts(hand)
    return {int(k): int(v) for k, v in av.items() if v > 0}


def extra_availability(deck):
    return {int(k): int(v) for k, v in counts(deck.get("extra") or ()).items()
            if v > 0}


def deck_signature(deck):
    return {"main": sorted((int(c), int(n)) for c, n in
                           counts(deck["main"]).items()),
            "extra": sorted((int(c), int(n)) for c, n in
                            counts(deck.get("extra") or ()).items())}


def deck_id(deck):
    return P.short_hash(deck_signature(deck))


def hand_id(hand):
    return P.short_hash(sorted(int(c) for c in hand))


def fillers_in(hand, fillers):
    fs = set(int(c) for c in fillers)
    return [int(c) for c in hand if int(c) in fs]


def name_of(cid):
    return COMPONENT_NAMES.get(int(cid)) or P.card_name(cid)
