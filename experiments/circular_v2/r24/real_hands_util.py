"""Specified-hand construction and aggregation for real decks."""
from experiments.circular_v2.r23 import identity as ID

from . import model as MD
from . import probability as PB
from . import solver as SV


def _fits(deck_main, hand):
    cnt, avail = {}, {}
    for c in hand:
        cnt[c] = cnt.get(c, 0) + 1
    for c in deck_main:
        avail[c] = avail.get(c, 0) + 1
    return all(avail.get(c, 0) >= n for c, n in cnt.items())


def _deck_target(deck, starters):
    from experiments.circular_v2.r231 import patches
    for cid in starters:
        try:
            cs = patches._semantics(cid)
        except Exception:
            continue
        for e in cs.get("effects") or ():
            for s in e.get("supplies") or ():
                if s.get("kind") in ("search", "to_hand", "summon") and \
                        "deck" in (s.get("zones") or ()):
                    f = s.get("filter") or {}
                    for c in deck["main"]:
                        try:
                            if ID.match_filter(ID.identity(c), f):
                                return c
                        except Exception:
                            continue
    return None


def _find_combo(deck, roles, max_checks=14):
    skip = set(roles["starter"]) | set(roles["ns_starters"]) |         set(roles["handtrap"])
    non = [c for c in roles["cids"] if c not in skip]
    sv = SV.Solver(choice_cap=1)
    alone = {}
    for c in non[:max_checks]:
        st = MD.build_state(deck, [c])
        r = sv.dfs(st, depth=2, budget=30)
        alone[c] = any(x["capability"]["effective"] for x in r["records"]
                       if not x.get("path_stochastic"))
    for i in range(len(non[:max_checks])):
        for j in range(i + 1, len(non[:max_checks])):
            a, b = non[i], non[j]
            if alone.get(a) or alone.get(b):
                continue
            if not _fits(deck["main"], [a, b]):
                continue
            st = MD.build_state(deck, [a, b])
            r = sv.dfs(st, depth=2, budget=40)
            if any(x["capability"]["effective"] for x in r["records"]
                   if not x.get("path_stochastic")):
                return [a, b]
    return None


def _fill(main, chosen, pool, total=5):
    avail = {}
    for c in main:
        avail[c] = avail.get(c, 0) + 1
    used = {}
    for c in chosen:
        used[c] = used.get(c, 0) + 1
        avail[c] = avail.get(c, 0) - 1
    if any(v < 0 for v in avail.values()):
        return None
    out = list(chosen)
    for allow_dup in (False, True):
        for c in pool:
            while len(out) < total and avail.get(c, 0) > 0:
                if not allow_dup and c in used:
                    break
                out.append(c)
                avail[c] -= 1
                used[c] = used.get(c, 0) + 1
    return out if len(out) == total else None


def _specified_hands(deck, roles):
    main = deck["main"]
    starters = roles["starter"]
    ht = roles["handtrap"]
    ns = roles["ns_starters"]
    cond = roles["conditional_starters"]
    pool = list(ht) + list(main)
    out = {}

    def add(name, chosen):
        hand = _fill(main, chosen or [], pool, 5)
        if hand:
            out[name] = hand

    if starters:
        add("deterministic_starter", [starters[0]])
        add("multiple_starters", starters[:3])
        dup = next((c for c in starters if main.count(c) >= 2), None)
        if dup is not None:
            add("duplicate_starters", [dup, dup])
        add("multiple_handtraps", [starters[0]] + ht[:4])
        cond_c = [c for c in cond if c != starters[0]]
        add("pseudo_one_card_diff_cost",
            ([cond_c[0], starters[0]] if cond_c else [starters[0]]))
    if len(ns) >= 2:
        add("multiple_ns_starters", ns[:2])
    tgt = _deck_target(deck, starters)
    if tgt and starters:
        add("deck_targets_in_hand", [tgt, starters[0]])
    combo = _find_combo(deck, roles)
    if combo:
        add("no_starter_but_combo", combo)
    return out


def _aggregate(rows):
    n = len(rows)
    if not n:
        return {}
    k_eff = sum(1 for r in rows if r["effective"])
    k_term = sum(1 for r in rows if r["terminal"])
    k_conf = sum(1 for r in rows if r.get("conflict_types"))
    fdist, udist, ctypes = {}, {}, {}
    for r in rows:
        fdist[str(r["max_field"])] = fdist.get(str(r["max_field"]), 0) + 1
        if "unused_count" in r:
            udist[str(r["unused_count"])] = udist.get(
                str(r["unused_count"]), 0) + 1
        for t in r.get("conflict_types") or ():
            ctypes[t] = ctypes.get(t, 0) + 1
    return {"n": n, "p_effective": round(k_eff / n, 4),
            "ci_effective": PB.wilson_ci(k_eff, n),
            "p_terminal": round(k_term / n, 4),
            "ci_terminal": PB.wilson_ci(k_term, n),
            "p_any_conflict": round(k_conf / n, 4),
            "mean_cap_count": round(
                sum(r["cap_count"] for r in rows) / n, 3),
            "field_distribution": fdist,
            "unused_entities_distribution": udist,
            "conflict_type_counts": ctypes}
