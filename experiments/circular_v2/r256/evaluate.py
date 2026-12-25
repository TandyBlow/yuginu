"""Exact opening-hand sweep and multi-dimensional deck metrics."""
from collections import Counter
from math import comb

from . import eval_sem as ESEM, eval_slots as ES



def evaluate(deck, tactics, sem, deep=True, hand_size=5, groups=None):
    groups = {k: set(v) for k, v in (groups or {}).items()}
    mc, ec = ES.deck_counts(deck)
    total = sum(mc.values())
    denom = comb(total, hand_size)
    active = ES.active_tactics(tactics, ec)
    classes, pre, cid_cls = ES.build_classes(mc, active, sem=sem)
    counts = [c["count"] for c in classes]
    hands = ES.enumerate_hands(counts, hand_size)
    any_w = startup_w = joint_no_single_w = hand_sat_miss_w = 0
    multi_route_w = robust_w = extra_used_w = 0
    expected_routes = expected_caps = expected_max_used = 0
    expected_extra = 0
    no_full_comp = no_full_brick = 0
    cat_any, cat_startup, tag_w = Counter(), Counter(), Counter()
    route_hist, cap_sig = Counter(), Counter()
    per_tactic_w = [0] * len(pre)
    unique_w = [0] * len(pre)
    e_target_w = Counter()
    group_w = Counter()
    for h, w in hands:
        rem = tuple(counts[i] - h[i] for i in range(len(classes)))
        hits = []
        for ti, p in enumerate(pre):
            if ES.alloc(p["H"], h) and ES.alloc(p["D"], rem):
                hits.append(ti)
        if not hits:
            if any(ES.alloc(p["H"], h) for p in pre):
                hand_sat_miss_w += w
            if any(h[i] > 0 and classes[i]["compromise"]
                   for i in range(len(classes))):
                no_full_comp += w
            if any(h[i] > 0 and classes[i]["brick"]
                   for i in range(len(classes))):
                no_full_brick += w
            continue
        any_w += w
        if len(hits) == 1:
            unique_w[hits[0]] += w
        tags, et = set(), set()
        cats_any, cats_startup = set(), set()
        for gname, ids in groups.items():
            if any(pre[ti]['tactic'].get('id') in ids for ti in hits):
                group_w[gname] += w
        max_used = 0
        has_startup = has_single_startup = False
        for ti in hits:
            p = pre[ti]
            per_tactic_w[ti] += w
            cats_any.add(p["category"])
            if p["startup"]:
                has_startup = True
                cats_startup.add(p["category"])
                if p["category"] in ("one_card", "pseudo_one"):
                    has_single_startup = True
            tags.update(p["tags"])
            et.update(p["e_targets"])
            max_used = max(max_used, p["h_len"])
        for c in cats_any:
            cat_any[c] += w
        for c in cats_startup:
            cat_startup[c] += w
        if has_startup:
            startup_w += w
            if not has_single_startup:
                joint_no_single_w += w
        for t in tags:
            tag_w[t] += w
        for c in et:
            e_target_w[c] += w
        if et:
            extra_used_w += w
        routes = len(hits)
        route_hist[min(routes, 10)] += w
        expected_routes += routes * w
        expected_caps += len(tags) * w
        expected_max_used += max_used * w
        expected_extra += len(et) * w
        cap_sig[tuple(sorted(tags))] += w
        if routes >= 2:
            multi_route_w += w
        if deep:
            robust = True
            for i in range(len(h)):
                if h[i] <= 0:
                    continue
                h2 = list(h)
                h2[i] -= 1
                if not any(ES.alloc(pre[ti]["H"], h2) for ti in hits):
                    robust = False
                    break
            if robust:
                robust_w += w
    def prob(w):
        return w / denom if denom else 0.0
    analytic = ESEM.analytic(mc, ec, sem, active, hand_size=hand_size)
    d = analytic["handtraps"]
    ht_cids = {int(x["cid"]) for x in d["cards"]}
    ev_union = sorted({e for c in ht_cids
                       for e in (sem.get(c) or {}).get("trigger_events") or ()})
    d["event_type_union"] = ev_union
    d["prob_usable_ht"] = d["prob_at_least_one"]
    out = {
        "schema": "r256_eval_v1",
        "main_size": total, "extra_size": sum(ec.values()),
        "distinct_main": len(mc), "distinct_extra": len(ec),
        "denominator": denom,
        "n_tactics": len(tactics), "n_active_tactics": len(active),
        "n_startup_tactics": sum(1 for p in pre if p["startup"]),
        "n_classes": len(classes), "n_hands_enumerated": len(hands),
        "A": {
            "prob_any_tactic": prob(any_w), "any_num": any_w,
            "prob_any_startup": prob(startup_w),
            "startup_num": startup_w,
            "prob_one_card": prob(cat_startup.get("one_card", 0)),
            "prob_pseudo_one": prob(cat_startup.get("pseudo_one", 0)),
            "prob_two_card": prob(cat_startup.get("two_card", 0)),
            "prob_three_card": prob(cat_startup.get("three_card", 0)),
            "prob_multi_card": prob(cat_startup.get("multi_card", 0)),
            "prob_joint_no_single": prob(joint_no_single_w),
            "joint_no_single_num": joint_no_single_w,
            "prob_no_tactic": 1.0 - prob(any_w),
            "prob_hand_sat_deck_missing": prob(hand_sat_miss_w),
            "any_category": {k: prob(v) for k, v in cat_any.items()},
            "startup_category": {k: prob(v) for k, v in
                                 cat_startup.items()},
        },
        "B": {
            "capability_prob": {k: prob(v) for k, v in sorted(tag_w.items())},
            "capability_weight": dict(sorted(tag_w.items())),
            "expected_distinct_capabilities": expected_caps / denom,
            "expected_routes": expected_routes / denom,
            "prob_multi_route": prob(multi_route_w),
            "route_histogram": {str(k): prob(v)
                                for k, v in sorted(route_hist.items())},
            "top_capability_sets": [
                {"caps": list(k), "prob": prob(v)}
                for k, v in cap_sig.most_common(8)],
        },
        "C": {
            "expected_tactic_cards_used": expected_max_used / denom,
            "expected_unused_cards": hand_size - expected_max_used / denom,
            "prob_no_tactic": 1.0 - prob(any_w),
            "prob_no_full_but_compromise": prob(no_full_comp),
            "prob_no_full_and_brick": prob(no_full_brick),
            "normal_summon_tactics": sum(1 for p in pre
                                         if p["normal_summons"] > 0),
            "normal_summon_fraction": (sum(1 for p in pre
                                           if p["normal_summons"] > 0) /
                                       len(pre) if pre else 0.0),
            "duplicates": analytic["duplicates"],
            "bricks": analytic["bricks"],
            "deck_target_in_hand": analytic["deck_target_in_hand"],
            "normal_summon": analytic["normal_summon"],
            "unexplained_cards": analytic["unexplained_cards"],
        },
        "D": d,
        "E": {
            "prob_two_routes": prob(multi_route_w),
            "prob_robust_single_loss": prob(robust_w) if deep else None,
            "prob_no_full_but_compromise": prob(no_full_comp),
            "compromise": analytic["compromise"],
            "backup_ratio": (prob(multi_route_w) / prob(any_w)
                             if any_w else 0.0),
        },
        "F": {
            "prob_extra_used": prob(extra_used_w),
            "expected_distinct_extra_used": expected_extra / denom,
            "remaining_extra_avg": sum(ec.values()) - expected_extra / denom,
            "capability_prob": {k: prob(v) for k, v in sorted(tag_w.items())},
        },
        "per_tactic": [
            {"id": p["tactic"].get("id"), "category": p["category"],
             "startup": p["startup"], "tags": list(p["tags"]),
             "h_len": p["h_len"], "d_len": p["d_len"],
             "prob_covered": prob(per_tactic_w[i]),
             "prob_unique": prob(unique_w[i]),
             "covered_weight": per_tactic_w[i]}
            for i, p in enumerate(pre)],
        "per_extra": [
            {"cid": c, "count": ec[c],
             "tactic_count": sum(1 for p in pre if c in p["e_targets"]),
             "prob_reachable": prob(e_target_w.get(c, 0))}
            for c in sorted(ec)],
        "groups": {g: prob(group_w.get(g, 0)) for g in groups},
        "analytic": analytic,
    }

    return out
