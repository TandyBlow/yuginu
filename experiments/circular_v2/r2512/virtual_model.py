"""P3 independent exact virtual-host resource model (abstract rule model)."""
from itertools import product
from math import comb

N_CARDS = 40
HAND = 5
CATS = ("Fa", "Fb", "Fc", "Fd", "N", "S", "L", "G", "B", "Ddisc", "I", "Z")
F_KEYS = ("Fa", "Fb", "Fc", "Fd")
RES_KEYS = ("N", "S", "L", "G", "B", "Ddisc", "I")
HIGHLIGHT = ("1000", "1100", "1110", "1101", "1111", "2111", "3110",
             "3311", "0000")


def deck_counts(vector, cfg):
    """Return per-category counts; None if total active exceeds 40."""
    c = {k: 0 for k in CATS}
    for k, v in zip(F_KEYS, vector):
        if not 0 <= int(v) <= 3:
            return None
        c[k] = int(v)
    for k in RES_KEYS:
        c[k] = int(cfg.get(k, 0) or 0)
    used = sum(c[k] for k in CATS if k != "Z")
    if used > N_CARDS:
        return None
    c["Z"] = N_CARDS - used
    return c


def hand_dist(counts):
    """Exact 5-card hand count distribution from 40 distinct cards."""
    cats = [(i, counts[k]) for i, k in enumerate(CATS) if counts[k] > 0]
    total = comb(N_CARDS, HAND)
    out = []
    buf = [0] * len(CATS)

    def rec(pos, left, ways):
        if pos == len(cats):
            if left == 0:
                out.append((tuple(buf), ways / total))
            return
        i, c = cats[pos]
        for k in range(min(c, left) + 1):
            buf[i] = k
            rec(pos + 1, left - k, ways * comb(c, k))
        buf[i] = 0

    rec(0, HAND, 1)
    return out


def _flags_for(h, counts, cfg, normal_spent):
    """OR of model outcomes over feasible normal-summon allocations."""
    keys = {k: h[i] for i, k in enumerate(CATS)}
    fa, fb, fc, fd = (keys["Fa"], keys["Fb"], keys["Fc"], keys["Fd"])
    n, s, l, g, rb, disc, i = (
        keys["N"], keys["S"], keys["L"], keys["G"], keys["B"],
        keys["Ddisc"], keys["I"])
    other_cards = (fa + fb + fc + fd + n + s + l + g + rb + disc + i +
                   keys["Z"])
    discard_src = other_cards >= 2 or disc > 0 or fb > 0 or fa > 0
    extra_cap = int(cfg.get("extra_cap", 3))
    allocs = ["none"]
    if not normal_spent:
        if n + l + g > 0:
            allocs.append("host")
        if fd > 0:
            allocs.append("fd")
    flags = {"host": False, "fs_solo": False, "joint": False,
             "any": False, "bonus": False, "normal_preserved": False,
             "recover": False, "plain_bonus": False}
    for alloc in allocs:
        host_fielded = s + (1 if alloc == "host" else 0)
        fs_body = (alloc == "fd") or (fc > 0 and discard_src)
        fs_entry = (fa > 0 or fb > 0 or (fc > 0 and discard_src) or
                    (alloc == "fd"))
        fs_solo = bool(fs_entry and (fs_body or host_fielded > 0) and
                       extra_cap >= 2)
        joint_body_ok = bool(fs_body or host_fielded >= 2)
        joint = bool(fs_entry and joint_body_ok and host_fielded >= 1 and
                     extra_cap >= 3)
        host_kept = host_fielded >= 1
        any_term = host_kept or fs_solo or joint
        grave_bonus = bool(g > 0 and fs_solo and (joint or host_fielded >= 1))
        discard_bonus = bool(disc > 0 and (fa > 0 or fb > 0 or fc > 0) and
                             any_term)
        bonus = grave_bonus or discard_bonus
        plain_bonus = bool(rb > 0 and fs_solo)
        normal_preserved = bool(any_term and alloc == "none" and
                                (not normal_spent or s > 0))
        recover = bool(any_term and (i >= 1 or bonus or plain_bonus))
        flags["host"] |= host_kept
        flags["fs_solo"] |= fs_solo
        flags["joint"] |= joint
        flags["any"] |= any_term
        flags["bonus"] |= bonus
        flags["plain_bonus"] |= plain_bonus
        flags["normal_preserved"] |= normal_preserved
        flags["recover"] |= recover
    flags["disrupt1"] = i >= 1
    flags["disrupt2"] = i >= 2
    flags["disrupt_count"] = i
    return flags


def evaluate_vector(vector, cfg, counts=None):
    counts = counts or deck_counts(vector, cfg)
    if counts is None:
        return None
    p_spent = float(cfg.get("normal_spent", 0.0))
    keys = ("host", "fs_solo", "joint", "any", "bonus", "plain_bonus",
            "normal_preserved", "recover", "disrupt1", "disrupt2")
    acc = {k: 0.0 for k in keys}
    expected_bodies = 0.0
    for h, prob in hand_dist(counts):
        f0 = _flags_for(h, counts, cfg, False)
        f1 = _flags_for(h, counts, cfg, True)
        for k in keys:
            acc[k] += prob * ((1.0 - p_spent) * float(f0[k]) +
                              p_spent * float(f1[k]))
        expected_bodies += prob * (((1.0 - p_spent) * f0["disrupt_count"] +
                                    p_spent * f1["disrupt_count"]))
    acc["expected_disrupt"] = round(expected_bodies, 4)
    acc["slot_cost"] = int(sum(vector))
    acc["vector"] = "".join(str(int(x)) for x in vector)
    return acc


def all_vectors():
    return list(product(range(4), repeat=4))


def _better_or_equal(a, b, obj_keys):
    return all(a.get(k, 0.0) >= b.get(k, 0.0) - 1e-12 for k in obj_keys)


def pareto_front(rows, obj_keys=None, cost_key="slot_cost"):
    """Non-dominated vectors (max objectives, min slot cost)."""
    rows = [r for r in rows if r]
    obj_keys = obj_keys or ("any", "joint", "fs_solo", "bonus",
                            "normal_preserved", "recover")
    front = []
    for r in rows:
        dominated = False
        for q in rows:
            if q is r:
                continue
            ge = _better_or_equal(q, r, obj_keys) and \
                q.get(cost_key, 0) <= r.get(cost_key, 0) + 1e-12
            strict = any(q.get(k, 0.0) > r.get(k, 0.0) + 1e-12
                         for k in obj_keys) or \
                q.get(cost_key, 0) < r.get(cost_key, 0) - 1e-12
            if ge and strict:
                dominated = True
                break
        if not dominated:
            front.append(r)
    return sorted(front, key=lambda r: (r.get("slot_cost", 0),
                                        r.get("vector", "")))


def objective_summary(r):
    if not r:
        return {}
    return {k: round(float(r.get(k, 0.0)), 6) for k in
            ("host", "fs_solo", "joint", "any", "bonus", "normal_preserved",
             "recover", "disrupt1", "disrupt2", "slot_cost")}
