"""Reconstruct abstract post-interference state from real-engine snapshots."""
import re
from collections import Counter

from experiments.circular_v2.r25102 import decks as DK
from experiments.circular_v2.r25102 import hand_state as HST

ZONE_MAP = (("hand", "hand"), ("field", "mzone"), ("grave", "grave"),
            ("banished", "removed"), ("szone", "szone"))


def _act(pool, step):
    cid, eid = step.get("card"), step.get("effect")
    if cid is None or eid is None:
        return None
    for a in pool.actions(int(cid)):
        if a.get("eid") == eid:
            return a
    return None


def executed_indices(offer):
    idx = int(offer.get("self_idx") or 0)
    n = idx + (1 if offer.get("self_started") else 0)
    return list(range(max(0, n)))


def hopt_locks_from_prefix(pool, route, offer):
    hopt, locks = {}, []
    steps = route.get("steps") or []
    for i in executed_indices(offer):
        if i >= len(steps):
            continue
        act = _act(pool, steps[i])
        if act is None:
            continue
        h = act.get("hopt")
        if h and int(act.get("hopt_n") or 1) <= 90:
            k = re.sub(r"\*\d+$", "", str(h))
            hopt[k] = hopt.get(k, 0) + 1
        for lk in act.get("locks") or ():
            if isinstance(lk, dict):
                locks.append(dict(lk))
    return hopt, locks


def zone_diff(pre_zones, post_zones):
    if not pre_zones or not post_zones:
        return {}
    a, b = pre_zones.get("0") or {}, post_zones.get("0") or {}
    out = {}
    for k in ("hand", "mzone", "szone", "grave", "removed", "extra"):
        ca, cb = Counter(int(x) for x in a.get(k) or []), \
            Counter(int(x) for x in b.get(k) or [])
        if ca != cb:
            out[k] = {
                "before": dict(sorted(ca.items())),
                "after": dict(sorted(cb.items())),
                "added": dict(sorted((cb - ca).items())),
                "removed": dict(sorted((ca - cb).items()))}
    return out


def rebuild_state(pool, deck, hand, post_zones, post_meta, hopt, locks,
                  trap_key):
    z0 = post_zones["0"]
    zones = {"hand": Counter(int(x) for x in z0.get("hand") or []),
             "field": Counter(int(x) for x in z0.get("mzone") or []),
             "grave": Counter(int(x) for x in z0.get("grave") or []),
             "banished": Counter(int(x) for x in z0.get("removed") or []),
             "szone": Counter(int(x) for x in z0.get("szone") or [])}
    dav_raw = DK.deck_availability(deck, hand)
    dav = Counter({int(k): int(v) for k, v in dav_raw.items()}) \
        if isinstance(dav_raw, dict) else Counter(int(c) for c in dav_raw)
    rem = Counter(int(x) for x in post_meta.get("deck_remaining_codes") or [])
    dav_adj = Counter()
    for cid in set(dav) | set(rem):
        dav_adj[int(cid)] = max(int(dav.get(cid, 0)), int(rem.get(cid, 0)))
    dused = {}
    for cid, n in dav_adj.items():
        used = int(n) - int(rem.get(cid, 0))
        if used > 0:
            dused[cid] = used
    eav_raw = DK.extra_availability(deck)
    eav = Counter({int(k): int(v) for k, v in eav_raw.items()}) \
        if isinstance(eav_raw, dict) else Counter(int(c) for c in eav_raw)
    erem = Counter(int(x) for x in z0.get("extra") or [])
    eused = {}
    for cid, n in eav.items():
        used = int(n) - int(erem.get(cid, 0))
        if used > 0:
            eused[cid] = used
    act = post_meta.get("normal_summon_activity") or [0, 0]
    normal_used = bool(int(act[0]) > 0) if len(act) > 0 else False
    st = HST.from_snapshot(zones, hopt=hopt, normal_used=normal_used,
                           locks=locks, deck_used=dused, extra_used=eused)
    opts_add = {"deck_avail": {int(k): int(v) for k, v in
                               dav_adj.items() if int(v) > 0}}
    dis = [int(x) for x in post_meta.get("disabled_mzone") or []]
    if dis:
        fe = set()
        for cid in dis:
            for a in pool.actions(int(cid)):
                if a.get("eid") is not None:
                    fe.add((cid, a["eid"]))
        if fe:
            opts_add["forbid_effects"] = fe
    if trap_key == "droll":
        opts_add["no_add_from_deck"] = True
    flags = {
        "deck_negative": any(v < 0 for v in dused.values()),
        "extra_negative": any(v < 0 for v in eused.values()),
        "extra_over_avail": any(erem.get(c, 0) > n for c, n in eav.items()),
        "deck_returned_cards": sorted(
            int(cid) for cid in rem if int(rem.get(cid, 0)) > int(
                dav.get(cid, 0))),
        "disabled_mzone": dis,
        "normal_summon_activity": act,
        "no_add_from_deck": bool(opts_add.get("no_add_from_deck")),
        "forbid_effects": sorted("%d:%s" % (c, e) for c, e in
                                 opts_add.get("forbid_effects") or ()),
    }
    return st, opts_add, flags


def cards_used_in_steps(steps):
    used = set()
    for s in steps or ():
        for k in ("card", "target"):
            if s.get(k) is not None:
                used.add(int(s[k]))
        for k in ("search", "discard", "materials", "targets"):
            for c in s.get(k) or ():
                if c is not None:
                    used.add(int(c))
        for c in s.get("costs") or ():
            if c.get("cid") is not None:
                used.add(int(c["cid"]))
    return sorted(used)


def new_uses_after(post_hand_cids, executed_steps, replan_agg):
    before = set(cards_used_in_steps(executed_steps))
    after = set(int(c) for c in (replan_agg or {}).get("hand_cards_used") or [])
    return sorted(c for c in after if c in set(post_hand_cids) and c not in before)
