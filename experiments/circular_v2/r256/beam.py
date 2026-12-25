"""From-empty incremental beam construction using proxy tactic support."""
from collections import Counter

from . import constraints as K, deckspace as DS, eval_slots as ES


def _proxy_key(main_c, tactics, sem, priority_ids, part):
    prio = startup = total = capn = 0
    tags = set()
    for t in tactics:
        if not DS.tactic_support(main_c, t):
            continue
        total += 1
        if t.get("id") in priority_ids:
            prio += 1
        if ES.is_startup(t):
            startup += 1
        tags.update(t.get("tags") or ())
    ht = sum(n for c, n in main_c.items()
             if (sem.get(c) or {}).get("hand_trap"))
    return (prio, startup, total, ht, len(tags))


def _choose_extra(main_c, tactics, pool, rules):
    extras = set(DS.extra_cids(pool))
    cnt = Counter()
    for t in tactics:
        if not DS.tactic_support(main_c, t):
            continue
        for s in t.get("E") or ():
            c = s.get("cid") if s.get("k") == "named" else s.get("source_cid")
            if c is not None and int(c) in extras:
                cnt[int(c)] += 1
    extra = {}
    maxe = int(rules.get("extra_max", 15))
    for c, _ in sorted(cnt.items(), key=lambda kv: (-kv[1], kv[0])):
        if len(extra) >= maxe:
            break
        if DS.cap_for(rules, c) > 0:
            extra[c] = 1
    return extra


def beam_build(pool, tactics, sem, rules, beam_width=4, branch=12,
               priority_ids=None, max_extra=None):
    priority_ids = set(priority_ids or ())
    mains = DS.main_cids(pool)
    _, part = DS.priority_pool(tactics, pool, sem)
    size = int(rules.get("main_size", 40))
    extra_max = int(rules.get("extra_max", 15)) if max_extra is None else \
        int(max_extra)
    states = [Counter()]
    empty_key = _proxy_key(Counter(), tactics, sem, priority_ids, part)
    for step in range(size):
        children = {}
        for st in states:
            cur_key = _proxy_key(st, tactics, sem, priority_ids, part)
            scored = []
            for c in mains:
                if st.get(c, 0) >= DS.cap_for(rules, c):
                    continue
                ns = Counter(st)
                ns[c] += 1
                key = _proxy_key(ns, tactics, sem, priority_ids, part)
                delta = tuple(a - b for a, b in zip(key, cur_key))
                fl = sem.get(c) or {}
                scored.append((delta + (0 if fl.get("hand_trap") else -1,
                                         part.get(c, 0)), c, ns))
            scored.sort(key=lambda x: (x[0], -x[1]), reverse=True)
            for _, c, ns in scored[:branch]:
                ck = tuple(sorted(ns.items()))
                if ck not in children:
                    children[ck] = ns
        if not children:
            break
        ranked = sorted(children.values(),
                        key=lambda s: _proxy_key(s, tactics, sem,
                                                 priority_ids, part),
                        reverse=True)
        states = ranked[:beam_width]
    out = []
    seen = set()
    for st in states:
        extra = _choose_extra(st, tactics, pool, rules)
        if len(extra) > extra_max:
            extra = dict(sorted(extra.items(),
                                key=lambda kv: (-kv[1], kv[0]))[:extra_max])
        key = (tuple(sorted(st.items())), tuple(sorted(extra.items())))
        if key in seen:
            continue
        seen.add(key)
        out.append({"main": dict(st), "extra": extra,
                    "proxy_key": list(_proxy_key(st, tactics, sem,
                                                 priority_ids, part))})
    return out
