"""Linked-filler ranking and deterministic copy allocation (split from recipes)."""
from collections import Counter

from experiments.circular_v2.r251 import cards as C

from . import composition_rel as CR
from .recipes_req import _h


def linked_fillers(index, core_tactics, core_counts, pool_main):
    """Pool cards semantically linked to core tactics, ordered."""
    effs = [CR.tactic_effect(t, index=index) for t in core_tactics]
    events = set()
    filters = []
    named = set()
    for e in effs:
        events |= set(e["events_produce"]) | set(e["events_listen"])
        named |= set(e["named"])
        for p in e["produces"]:
            if p.get("cid") is not None:
                named.add(int(p["cid"]))
        for z in e["zone_need"]:
            named.add(int(z["cid"]))
    setcodes = {s for c in named for s in C.setcodes(c)}
    attrs = {C.meta(c).get("attribute") for c in named}
    races = {C.meta(c).get("race") for c in named}
    rows = []
    for cid in pool_main:
        if core_counts.get(cid, 0) > 0:
            continue
        f = index.feat.get(cid) or {}
        score = 0
        for ev in events:
            if cid in index.cards_with_event(ev, main_only=True):
                score += 2
            if cid in index.cards_emitting(ev, main_only=True):
                score += 1
        sc = set(C.setcodes(cid))
        if sc and sc & setcodes:
            score += 3
        if f.get("attr") in attrs:
            score += 1
        if f.get("race") in races:
            score += 1
        if f.get("hand_self_special"):
            score += 2
        if f.get("normal_summonable"):
            score += 1
        rows.append((score, _h(index.name, "fill", cid), cid))
    rows.sort(key=lambda r: (-r[0], r[1]))
    return [c for _, _, c in rows]


def allocate_fill(fillers, need, max_copies=3, current=None):
    cur = Counter(current or {})
    out = Counter()
    if need <= 0:
        return out
    # deterministic uneven spread: 2 for top linked, then round-robin up to cap
    idx = 0
    caps = []
    for c in fillers:
        caps.append(min(max_copies - int(cur.get(c, 0)), max_copies))
    passes = [2] + [1] * 6 + [2] * 6 + [1] * 6
    pi = 0
    while need > 0 and any(caps):
        step = passes[min(pi, len(passes) - 1)]
        pi += 1
        progressed = False
        for i, c in enumerate(fillers):
            if need <= 0:
                break
            if caps[i] <= 0:
                continue
            take = min(step, caps[i], need)
            out[c] += take
            caps[i] -= take
            need -= take
            progressed = True
        if not progressed:
            break
    return out, need
