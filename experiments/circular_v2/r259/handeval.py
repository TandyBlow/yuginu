"""Exact 5-card hand metrics from deck counts and tactic slot templates."""
import random
from collections import Counter
from math import comb

from experiments.circular_v2.r253 import prob as R253
from experiments.circular_v2.r253 import tactic as T


def _slots(t):
    if t.get("slots"):
        return t["slots"]
    si = t.get("slots_info") or {}
    return {"H": t.get("H") or si.get("H") or [],
            "D": t.get("D") or si.get("D") or [],
            "E": t.get("E") or si.get("E") or []}


def utility_cards(index):
    out = set()
    if index is None:
        return out
    for cid, f in index.feat.items():
        for a in f.get("actions") or ():
            zs = [str(z).upper() for z in (a.get("zones") or ())]
            if "HAND" in zs and str(a.get("kind")).startswith("quick") and \
                    a.get("tkind") is None and not a.get("external"):
                out.add(int(cid))
                break
    return out


def extender_cards(index):
    out = set()
    if index is None:
        return out
    for cid, f in index.feat.items():
        if f.get("hand_self_special") or (f.get("normal_summonable") and
                                          f.get("actions")):
            if not f.get("is_extra"):
                out.add(int(cid))
    return out


def _card_role(cid, tactics, index, util, ext):
    # H/D/E match signature keeps class representative exact for all slots
    sig = []
    for t in tactics:
        sl = _slots(t)
        sig.append(tuple(
            tuple(T.slot_matches(s, cid) for s in sl[z])
            for z in ("H", "D", "E")))
    f = (index.feat.get(int(cid)) or {}) if index is not None else {}
    hopt = any(a.get("hopt") for a in f.get("actions") or ())
    is_util = int(cid) in util
    is_ext = int(cid) in ext
    is_spell_trap = f.get("is_spell") or f.get("is_trap")
    return (tuple(sig), bool(hopt), bool(is_util), bool(is_ext),
            bool(is_spell_trap))


def exact_metrics(deck_counts, extra_counts, tactics, index=None,
                  hand_size=5):
    """Exact hypergeometric metrics over all 5-card hands (multiset classes)."""
    deck_c = Counter({int(k): int(v) for k, v in deck_counts.items()
                      if int(v) > 0})
    extra_c = Counter({int(k): int(v) for k, v in (extra_counts or {}).items()
                       if int(v) > 0})
    total = sum(deck_c.values())
    denom = comb(total, hand_size)
    util = utility_cards(index)
    ext = extender_cards(index)
    groups = {}
    for cid, n in deck_c.items():
        role = _card_role(cid, tactics, index, util, ext)
        groups.setdefault(role, []).append((cid, n))
    classes = []
    for role, items in sorted(groups.items(), key=lambda kv: str(kv[0])):
        classes.append({"role": role, "cids": [c for c, _ in items],
                        "count": sum(n for _, n in items)})
    # precompute slot masks per class per tactic
    masks = []
    for t in tactics:
        sl = _slots(t)
        hm = [tuple(bool(T.slot_matches(s, cl["cids"][0])) for cl in classes)
              for s in sl["H"]]
        dm = [tuple(bool(T.slot_matches(s, cl["cids"][0])) for cl in classes)
              for s in sl["D"]]
        em = [tuple(cl["cids"][0] == int(s.get("cid", -1)) or
                    (int(s.get("cid", -1)) in cl["cids"]) for cl in classes)
              for s in sl["E"]]
        masks.append({"H": hm, "D": dm, "E": em, "t": t})
    hands = R253.enumerate_hands(classes, hand_size)
    counts_vec = [c["count"] for c in classes]
    stat = Counter()
    n_active = 0
    extra_ok = []
    for m in masks:
        ok = True
        for s in (m["t"].get("slots") or _slots(m["t"])).get("E") or []:
            if extra_c.get(int(s.get("cid", 0)), 0) < 1:
                ok = False
        extra_ok.append(ok)
        if ok:
            n_active += 1
    per_tactic_hit = [0] * len(masks)
    for h, w in hands:
        rest = tuple(counts_vec[i] - h[i] for i in range(len(classes)))
        hits = 0
        for i, m in enumerate(masks):
            if not extra_ok[i]:
                continue
            if not R253.alloc(m["H"], h):
                continue
            per_tactic_hit[i] += w
            if R253.alloc(m["D"], rest):
                hits += 1
        if hits:
            stat["p_combo_num"] += w
        if hits >= 2:
            stat["p_multi_line_num"] += w
        one = any(masks[i]["H"] and len(masks[i]["H"]) == 1 and
                  extra_ok[i] and R253.alloc(masks[i]["H"], h)
                  for i in range(len(masks)))
        if one:
            stat["p_one_card_num"] += w
        roles_in = [classes[i]["role"] for i in range(len(classes)) if h[i] > 0]
        has_starter = any(all(any(r[0][j][0]) for r in roles_in) for j in
                          range(len(tactics))) if roles_in else False
        if has_starter or any(r[2] or r[3] for r in roles_in):
            stat["p_has_starter_or_ext_num"] += w
        else:
            stat["p_brick_num"] += w
        if any(r[2] for r in roles_in):
            stat["p_util_num"] += w
        dup_hopt = False
        for i in range(len(classes)):
            if h[i] >= 2 and classes[i]["role"][1] and any(
                    any(classes[i]["role"][0][j][0])
                    for j in range(len(tactics))):
                dup_hopt = True
        if dup_hopt:
            stat["p_dup_hopt_num"] += w
    per = [{"tactic": masks[i]["t"].get("id"),
            "p_have": per_tactic_hit[i] / denom if denom else 0.0,
            "extra_ok": extra_ok[i]} for i in range(len(masks))]
    return {
        "deck_size": total, "extra_size": sum(extra_c.values()),
        "hand_size": hand_size, "denominator": denom,
        "n_classes": len(classes), "n_multisets": len(hands),
        "n_active_tactics": n_active, "n_tactics": len(tactics),
        "p_combo": stat["p_combo_num"] / denom if denom else 0.0,
        "p_multi_line": stat["p_multi_line_num"] / denom if denom else 0.0,
        "p_one_card": stat["p_one_card_num"] / denom if denom else 0.0,
        "p_has_starter_or_ext": (stat["p_has_starter_or_ext_num"] / denom
                                 if denom else 0.0),
        "p_brick": stat["p_brick_num"] / denom if denom else 0.0,
        "p_utility": stat["p_util_num"] / denom if denom else 0.0,
        "p_dup_hopt": stat["p_dup_hopt_num"] / denom if denom else 0.0,
        "per_tactic": per,
        "utility_cards": sorted(util),
        "extender_cards": sorted(ext),
    }


def sample_hands(deck_arr, n=200, seed=259, hand_size=5):
    """Seeded natural 5-card hands without replacement from a 40-card deck."""
    rng = random.Random(int(seed))
    arr = list(int(c) for c in deck_arr)
    out = []
    for _ in range(int(n)):
        out.append(Counter(rng.sample(arr, hand_size)))
    return out


def hand_enables(hand, tactics):
    """Tactic ids whose H slots are satisfied by this concrete hand."""
    out = []
    for t in tactics:
        sl = _slots(t)
        if not sl.get("H"):
            continue
        ok = all(any(T.slot_matches(s, c) for c in hand)
                 for s in sl["H"])
        # multiplicity: slots with same named cid need enough copies
        need = Counter()
        for s in sl["H"]:
            if s.get("k") == "named":
                need[int(s["source_cid"] if s.get("source_cid") is not None
                         else s["cid"])] += 1
        ok = ok and all(hand.get(c, 0) >= k for c, k in need.items())
        if ok:
            out.append(t.get("id"))
    return sorted(out)
