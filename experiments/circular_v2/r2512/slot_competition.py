"""P7 real slot competition with exact paired replacement decomposition."""
from math import comb
from collections import Counter

from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r2512 import constants as K
from experiments.circular_v2.r2512 import paths as P
from experiments.circular_v2.r2512 import runtime as RT
from experiments.circular_v2.r2512 import host_resources as HR

N = 40
HAND = 5
CATS = ("FM", "FS", "FA", "FB", "FC", "FD", "HT", "LH", "PB", "Z")
HT = {"ash": 14558127, "veiler": 97268402, "imperm": 10045474}
FS_CIDS = {K.COMPONENTS[0]: "FA", K.COMPONENTS[1]: "FB",
           K.COMPONENTS[2]: "FC", K.COMPONENTS[3]: "FD"}
MUSKET_M = set(K.MUSKET_MONSTERS)
MUSKET_ST = set(K.MUSKET_SPELLTRAPS)


def cat_of(cid):
    cid = int(cid)
    if cid in MUSKET_M:
        return "FM"
    if cid in MUSKET_ST:
        return "FS"
    if cid in FS_CIDS:
        return FS_CIDS[cid]
    if cid in HT.values():
        return "HT"
    if HR.is_light_fiend(cid):
        return "LH"
    if C.is_monster(cid):
        return "PB"
    return "Z"


def deck_base():
    """Fixed 40-card Musket host deck with host core, 3 handtraps, fillers."""
    main = []
    for cid, n in {5230799: 3, 31629407: 2, 32841045: 3, 68024506: 2,
                   68246154: 2, 94418111: 1, 30907810: 1,
                   20745268: 2, 29628180: 2, 47810543: 2, 66149377: 1,
                   67901914: 1, 92534075: 1, 93356623: 2}.items():
        main += [cid] * n
    main += [HT["ash"], HT["veiler"], HT["imperm"]]
    fill = [int(x) for x in RT.fillers("A")
            if int(x) not in set(main) | MUSKET_M | MUSKET_ST |
            set(K.COMPONENTS) | set(HT.values()) and
            cat_of(int(x)) in ("PB", "Z")]
    i = 0
    while len(main) < N and i < len(fill) * 4:
        c = fill[i % len(fill)]
        if main.count(c) < 3:
            main.append(c)
        i += 1
    if len(main) != N:
        raise ValueError("base deck build failed: %d fillers" % len(fill))
    return main


def cat_counts(main):
    out = Counter()
    for c in main:
        out[cat_of(c)] += 1
    return {k: out.get(k, 0) for k in CATS}


def flags_for(hand, full, cfg):
    h = {k: hand.get(k, 0) for k in CATS}
    rem = {k: max(0, full.get(k, 0) - h[k]) for k in CATS}
    fa, fb, fc, fd = h["FA"], h["FB"], h["FC"], h["FD"]
    fm, fst, ht, lh = h["FM"], h["FS"], h["HT"], h["LH"]
    normal_avail = not bool(cfg.get("normal_spent", False))
    extra_cap = int(cfg.get("extra_cap", 3))
    host_fielded = bool(fm > 0 and normal_avail)
    host_st = bool(host_fielded and fst > 0)
    discard_src = fa > 0 or fb > 0
    fs_entry = bool(fa > 0 or fb > 0 or
                    (fc > 0 and discard_src) or
                    (fd > 0 and normal_avail and not host_fielded))
    fs_body = bool((fc > 0 and discard_src) or
                   (fd > 0 and normal_avail and not host_fielded) or lh > 0)
    # Fiendsmith standalone may consume host body if no host kept
    fs_solo = bool(fs_entry and (fs_body or host_fielded) and extra_cap >= 2)
    joint = bool(host_st and fs_entry and fs_body and extra_cap >= 3)
    any_term = bool(host_fielded or fs_solo or joint)
    return {
        "host": host_fielded, "host_st": host_st, "fs": fs_solo,
        "joint": joint, "any": any_term, "disrupt1": ht >= 1,
        "normal_preserved": bool(any_term and not host_fielded),
        "recover": bool(any_term and (ht >= 1 or lh > 0 or fst > 0)),
    }


def _hand_combos(shared, forced, k_forced):
    """Cached list of (hand_counts, weight) drawing exactly k from forced."""
    items = [(i, shared[c]) for i, c in enumerate(CATS) if shared.get(c, 0) > 0]
    fitems = [(i, forced[c]) for i, c in enumerate(CATS)
              if forced.get(c, 0) > 0]
    total = comb(N, HAND)
    out = []
    buf = [0] * len(CATS)

    def rec_s(pos, left, ways):
        if pos == len(items):
            if left == 0:
                cur = {CATS[i]: buf[i] for i in range(len(CATS))
                       if buf[i]}
                out.append((cur, ways / total))
            return
        i, c = items[pos]
        for x in range(min(c, left) + 1):
            buf[i] += x
            rec_s(pos + 1, left - x, ways * comb(c, x))
            buf[i] -= x

    def rec_f(pos, left, ways):
        if pos == len(fitems):
            if left == 0:
                rec_s(0, HAND - k_forced, ways)
            return
        i, c = fitems[pos]
        for x in range(min(c, left) + 1):
            buf[i] += x
            rec_f(pos + 1, left - x, ways * comb(c, x))
            buf[i] -= x

    rec_f(0, k_forced, 1)
    return out


def _enum_all(shared, forced, k_forced, full, cfg, objs):
    out = {o: 0.0 for o in objs}
    for hand, w in _hand_combos(shared, forced, k_forced):
        fl = flags_for(hand, full, cfg)
        for o in objs:
            if fl.get(o):
                out[o] += w
    return out


def conditional_change(base_main, removed, added, cfg=None, objs=("host",
                                                                 "host_st",
                                                                 "fs", "joint",
                                                                 "any")):
    """Exact paired decomposition for replacing `removed` with `added`."""
    cfg = cfg or {}
    base = cat_counts(base_main)
    rem_c = Counter(cat_of(c) for c in removed)
    add_c = Counter(cat_of(c) for c in added)
    shared = {k: base.get(k, 0) - rem_c.get(k, 0) for k in CATS}
    old_full = {k: shared[k] + rem_c.get(k, 0) for k in CATS}
    new_full = {k: shared[k] + add_c.get(k, 0) for k in CATS}
    m = len(removed)
    if m != len(added):
        raise ValueError("paired swap size mismatch")
    layers = []
    total_delta = {o: 0.0 for o in objs}
    for k in range(m + 1):
        p_k = comb(m, k) * comb(N - m, HAND - k) / comb(N, HAND)
        p_new = _enum_all(shared, add_c, k, new_full, cfg, objs)
        p_old = _enum_all(shared, rem_c, k, old_full, cfg, objs)
        delta = {o: p_new[o] - p_old[o] for o in objs}
        for o in objs:
            total_delta[o] += delta[o]
        layers.append({"k_drawn": k, "weight": p_k,
                       "new": p_new, "old": p_old, "delta": delta})
    return {"removed": [int(x) for x in removed],
            "added": [int(x) for x in added],
            "m": m, "cfg": dict(cfg), "layers": layers,
            "delta_total": total_delta}
