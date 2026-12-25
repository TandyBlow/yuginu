"""Incremental main/extra slot cost of a tactic relative to a host deck."""
from collections import Counter

from experiments.circular_v2.r251 import cards as C
from . import deckbuild as DB, paths as P


def _base(cid):
    return int(P.base_cid(int(cid)))


def by_base(cids):
    out = Counter()
    for c in cids or ():
        out[_base(c)] += 1
    return out


def host_counts(host):
    return by_base(host.get("main") or ()), by_base(host.get("extra") or ())


def host_size(host):
    return len(host.get("main") or ()), len(host.get("extra") or ())


def incremental(host, req_main, req_extra=None, filler_pool=None):
    """C(T|D) = sum_i max(0, r_i - x_i(D)) over main and extra slots."""
    xm, xe = host_counts(host)
    rm = by_base(int(k) for k, n in (req_main or {}).items()
                 for _ in range(int(n)))
    re = by_base(int(k) for k, n in (req_extra or {}).items()
                 for _ in range(int(n)))
    add_main = {str(k): int(rm[k] - xm.get(k, 0))
                for k in sorted(rm) if rm[k] > xm.get(k, 0)}
    add_extra = {str(k): int(re[k] - xe.get(k, 0))
                 for k in sorted(re) if re[k] > xe.get(k, 0)}
    shared_main = {str(k): int(min(rm[k], xm.get(k, 0)))
                   for k in sorted(rm) if xm.get(k, 0) > 0}
    shared_extra = {str(k): int(min(re[k], xe.get(k, 0)))
                    for k in sorted(re) if xe.get(k, 0) > 0}
    c_main, c_extra = sum(add_main.values()), sum(add_extra.values())
    ms, es = host_size(host)
    remove_needed = max(0, ms + c_main - DB.MAIN_SIZE)
    filler_set = set(_base(f) for f in DB.neutral_fillers())
    removable_fillers = sum(n for b, n in xm.items() if b in filler_set)
    return {
        "c_main": c_main, "c_extra": c_extra, "c_total": c_main + c_extra,
        "added_main": add_main, "added_extra": add_extra,
        "shared_main": shared_main, "shared_extra": shared_extra,
        "existing_shared_slots": sum(shared_main.values()) +
        sum(shared_extra.values()),
        "host_main_size": ms, "host_extra_size": es,
        "must_remove_cards": remove_needed,
        "removable_neutral_fillers_in_host": removable_fillers,
        "extra_deck_overflow": max(0, es + c_extra - DB.EXTRA_MAX),
        "hand_requirement_slots": 0,
    }


def incremental_multi(host, implementations):
    """Evaluate multiple concrete implementations R(T) against a host."""
    rows = []
    for i, impl in enumerate(implementations or ()):
        r = incremental(host, impl.get("required_main") or {},
                        impl.get("required_extra") or {})
        r["impl_index"] = i
        r["label"] = impl.get("label") or ""
        rows.append(r)
    rows.sort(key=lambda r: (r["c_total"], r["c_main"], r["c_extra"]))
    best = rows[0] if rows else None
    return {"best": best, "all": rows}


def mutate_host(host, add_main=None, remove_main=None, add_extra=None,
                remove_extra=None):
    """Create a legal 40-card host variant by swapping named cards."""
    main = [_base(x) for x in host.get("main") or ()]
    extra = [_base(x) for x in host.get("extra") or ()]
    removed, added = [], []
    for cid, n in (remove_main or {}).items():
        cid = _base(cid)
        for _ in range(int(n)):
            if cid in main:
                main.remove(cid)
                removed.append(cid)
    for cid, n in (add_main or {}).items():
        cid = _base(cid)
        for _ in range(int(n)):
            main.append(cid)
            added.append(cid)
    filler_set = set(_base(f) for f in DB.neutral_fillers())
    excess = len(main) - DB.MAIN_SIZE
    if excess > 0:
        keep = []
        for i in range(len(main) - 1, -1, -1):
            if excess > 0 and main[i] in filler_set:
                removed.append(main.pop(i))
                excess -= 1
        while excess > 0:
            removed.append(main.pop())
            excess -= 1
    elif excess < 0:
        for f in sorted(filler_set):
            take = min(DB.MAX_COPIES - main.count(f), -excess)
            if take > 0:
                main.extend([f] * take)
                added.extend([f] * take)
                excess += take
            if excess >= 0:
                break
    for cid, n in (remove_extra or {}).items():
        cid = _base(cid)
        for _ in range(int(n)):
            if cid in extra:
                extra.remove(cid)
                removed.append(cid)
    for cid, n in (add_extra or {}).items():
        cid = _base(cid)
        for _ in range(int(n)):
            if len(extra) < DB.EXTRA_MAX:
                extra.append(cid)
                added.append(cid)
            else:
                removed.append(extra.pop())
                extra.append(cid)
                added.append(cid)
    deck = {"main": sorted(main), "extra": sorted(extra), "side": []}
    val = DB.validate_counts(deck["main"], deck["extra"])
    return {"deck": deck, "removed": removed, "added": added,
            "validation": val, "ok": bool(val["ok"])}


def add_remove_plan(host, required_main, required_extra=None,
                    prefer_remove=None):
    """Cards to remove from a full host when inserting a tactic's slots."""
    xm, xe = host_counts(host)
    r = incremental(host, required_main, required_extra)
    need = r["must_remove_cards"]
    filler_set = set(_base(f) for f in DB.neutral_fillers())
    cands = []
    if prefer_remove:
        for c in prefer_remove:
            b = _base(c)
            if xm.get(b, 0) > 0 and b not in filler_set:
                cands.append((b, min(xm[b], need - len(cands))))
    for b in sorted(xm):
        if b in filler_set:
            cands.append((b, min(xm[b], need - len(cands))))
            if len(cands) and sum(n for _, n in cands) >= need:
                break
    if sum(n for _, n in cands) < need:
        for b in sorted(xm):
            if b not in filler_set and \
                    not any(b == x for x, _ in cands):
                cands.append((b, min(xm[b], need - sum(n for _, n in cands))))
                if sum(n for _, n in cands) >= need:
                    break
    keep = [(b, n) for b, n in cands if n > 0]
    total = 0
    final = []
    for b, n in keep:
        take = min(n, need - total)
        if take > 0:
            final.append({"cid": int(b), "count": int(take)})
            total += take
        if total >= need:
            break
    return {"remove_needed": need, "suggested_remove": final}
