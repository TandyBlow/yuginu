"""Deck construction, inert fillers, supports and YDK export for R25.3."""
from collections import Counter

from experiments.circular_v2.r252 import paths as P252

from . import paths as P

CANDIDATES_5 = (36521307, 17946349, 16360142, 27182739, 57160136)
ADDON = 80965043
TARGET = 88021907
GRANT = 17946349
EQUATION = 14025912
MAGE = 3723262
FILLER_POOL = (126218, 212652, 259314, 296499, 473469, 596051, 847915,
               981540, 1005587, 1082946, 1224927, 1259814, 1344018,
               1637760, 1825445, 1918087, 2148918, 2371506, 2572890)
FILLER_PROXY = FILLER_POOL[0]
DEFAULT_FILL_RATE = 3


def base_deck_path():
    return P25_DIR() / "decks" / "zhanji_r25_40_15.ydk"


def P25_DIR():
    return P.R25_OUT


def load_base_deck():
    return P.read_ydk(base_deck_path())


def filler_list(n, pool=FILLER_POOL, limit=DEFAULT_FILL_RATE):
    out = []
    i = 0
    while len(out) < n:
        cid = pool[i % len(pool)]
        used = out.count(cid)
        if used >= limit:
            i += 1
            if i > len(pool) * limit:
                raise ValueError("filler pool exhausted")
            continue
        out.append(cid)
        i += 1
    return out


def build_deck(x, supports, limit=DEFAULT_FILL_RATE, extra=None,
               total=40, pool=FILLER_POOL):
    """x/supports: dict cid->n; returns deck dict + metadata."""
    if any(int(n) > limit for n in list(x.values()) + list(supports.values())):
        raise ValueError("copy limit exceeded")
    fixed = Counter({int(k): int(v) for k, v in x.items() if int(v) > 0})
    fixed += Counter({int(k): int(v) for k, v in supports.items()
                      if int(v) > 0})
    n_fill = total - sum(fixed.values())
    if n_fill < 0:
        raise ValueError("component slots exceed deck size")
    fills = filler_list(n_fill, pool=pool, limit=limit)
    main = list(fixed.elements()) + fills
    ex = list(extra) if extra is not None else list(load_base_deck()["extra"])
    return {"main": main, "extra": ex,
            "counts": Counter(main), "slots": sum(fixed.values()),
            "fillers": Counter(fills)}


def deck_class_vector(x, supports, class_cids, total=40, filler_cid=FILLER_PROXY):
    """Count vector aligned to class_cids for the probability sweep."""
    vec = []
    fixed = 0
    for cid in class_cids:
        if cid == filler_cid:
            vec.append(0)
            continue
        n = int(x.get(cid, 0)) + int(supports.get(cid, 0))
        vec.append(n)
        fixed += n
    for i, cid in enumerate(class_cids):
        if cid == filler_cid:
            vec[i] = total - fixed
    return vec


def deck_counts_for_prob(x, supports, total=40, filler_cid=FILLER_PROXY):
    c = Counter()
    for k, v in list(x.items()) + list(supports.items()):
        if int(v) > 0:
            c[int(k)] += int(v)
    n_fill = total - sum(c.values())
    if n_fill < 0:
        raise ValueError("component slots exceed deck size")
    if n_fill:
        c[filler_cid] += n_fill
    return c


def spec_cards(x, supports):
    rows = []
    for zone, src in (("var", x), ("support", supports)):
        for cid, n in src.items():
            if int(n):
                rows.append({"zone": zone, "cid": int(cid),
                             "name": P.name(int(cid)), "copies": int(n)})
    return rows


def spec_text(x, supports):
    rows = spec_cards(x, supports)
    return "、".join(f"{r['name']}({r['cid']})x{r['copies']}" for r in rows) or "无"


def detect_supports(tactics, candidates=CANDIDATES_5):
    """Infer non-candidate named supports and concrete body supports."""
    cand = set(int(c) for c in candidates)
    named, bodies = {}, {}
    for t in tactics:
        for z in ("H", "D"):
            for s in t.get(z) or []:
                if s.get("k") == "named" and int(s["cid"]) not in cand:
                    named[int(s["cid"])] = named.get(int(s["cid"]), 0) + 1
                elif s.get("k") == "match":
                    src = s.get("source_cid")
                    fl = s.get("filters") or []
                    body_like = any(not (set(f.keys()) <= {
                        "type_groups", "race_groups", "attr_groups", "setcards",
                        "codes", "not_codes", "abilities", "level_min",
                        "level_max", "level_eq", "rank_min", "rank_max",
                        "rank_eq", "link_min", "link_max", "link_eq",
                        "attack_min", "attack_max", "defense_min",
                        "defense_max", "tuner", "faceup", "locations",
                        "seq_eq", "wrapped", "negated", "or_groups", "raw",
                        "unmodeled"})
                        or any(k in f for k in ("level_eq", "race_groups",
                                                "setcards", "normal_summonable"))
                        for f in fl)
                    if src is not None and int(src) not in cand and body_like:
                        bodies[int(src)] = bodies.get(int(src), 0) + 1
    return {"named": named, "body_candidates": bodies}


def write_deck_ydk(name, deck):
    return P.write_ydk(name, deck["main"], deck["extra"])
