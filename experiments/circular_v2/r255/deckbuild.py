"""Legal deck construction, neutral fillers, hand dealing and validation."""
import sqlite3
from collections import Counter
from functools import lru_cache

from experiments.circular_v2.r251 import cards as C
from . import paths as P

MAX_COPIES = 3
MAIN_SIZE = 40
EXTRA_MAX = 15
_FILLERS = None


@lru_cache(maxsize=1)
def neutral_fillers():
    """No-effect normal monsters used only to complete legal decks."""
    global _FILLERS
    if _FILLERS is not None:
        return _FILLERS
    con = sqlite3.connect(f"file:{P.CARD_DB}?mode=ro", uri=True)
    try:
        rows = con.execute(
            "select d.id from datas d join texts t on t.id=d.id "
            "where (d.type & 0x21)=0x1 and (d.type & 0x4000000)=0 "
            "and (d.type & 0x1000000)=0 and (d.setcode & 0xffff)=0 "
            "and d.level between 1 and 4 and length(t.desc) <= 20 "
            "order by d.id limit 120").fetchall()
    finally:
        con.close()
    out, bases = [], set()
    for (cid,) in rows:
        cid = int(cid)
        if C.is_extra(cid) or C.is_spell(cid) or C.is_trap(cid):
            continue
        b = P.base_cid(cid)
        if b in bases:
            continue
        bases.add(b)
        out.append(cid)
        if len(out) >= 24:
            break
    _FILLERS = out
    return _FILLERS


def validate_counts(main, extra=None, max_copies=MAX_COPIES,
                    main_size=None, extra_max=EXTRA_MAX, allow_fill=False):
    main_c = Counter(int(x) for x in main or ())
    extra_c = Counter(int(x) for x in extra or ())
    errors = []
    by_base = Counter()
    for cid, n in main_c.items():
        by_base[P.base_cid(cid)] += n
    for base, n in by_base.items():
        if n > max_copies:
            errors.append({"kind": "copy_limit_exceeded",
                           "base_cid": base, "count": n,
                           "limit": max_copies})
    for cid in list(main_c) + list(extra_c):
        if C.is_extra(cid):
            if main_c.get(cid):
                errors.append({"kind": "extra_in_main", "cid": cid})
        elif extra_c.get(cid):
            errors.append({"kind": "main_in_extra", "cid": cid})
    if sum(extra_c.values()) > extra_max:
        errors.append({"kind": "extra_too_large",
                       "size": sum(extra_c.values()), "max": extra_max})
    if main_size is not None and sum(main_c.values()) != main_size:
        errors.append({"kind": "main_size", "size": sum(main_c.values()),
                       "expected": main_size})
    return {"ok": not errors, "errors": errors,
            "main_size": sum(main_c.values()),
            "extra_size": sum(extra_c.values()),
            "copy_counts": {str(k): v for k, v in sorted(by_base.items())}}


def build_deck(main_counts, extra_counts=None, size=MAIN_SIZE,
               max_copies=MAX_COPIES, fillers=True):
    """Build a legal main deck (<=3 copies) and extra deck from counts."""
    main_c = Counter()
    for cid, n in (main_counts or {}).items():
        if int(n) > 0:
            main_c[int(cid)] += int(n)
    extra_c = Counter({int(k): int(v) for k, v in
                       (extra_counts or {}).items() if int(v) > 0})
    fillers_used = []
    if fillers:
        for f in neutral_fillers():
            need = size - sum(main_c.values())
            if need <= 0:
                break
            if main_c.get(f):
                continue
            take = min(max_copies, need)
            main_c[f] += take
            fillers_used.append({"cid": f, "count": take,
                                 "role": "neutral_filler"})
    main = sorted(main_c.elements())
    extra = sorted(extra_c.elements())
    deck = {"main": main, "extra": extra, "side": []}
    check = validate_counts(main, extra, max_copies=max_copies,
                            main_size=size if fillers else None)
    if not check["ok"]:
        raise ValueError("illegal deck: %r" % check["errors"])
    return deck, fillers_used


def build_from_host(host_deck, add_main=None, add_extra=None,
                    remove_main=None, neutral_repair=True):
    """Insert components into a host deck, removing cards for 40-card size."""
    host = {k: list(int(x) for x in host_deck.get(k) or ())
            for k in ("main", "extra", "side")}
    removed = []
    if remove_main:
        for cid, n in Counter(remove_main).items():
            for _ in range(n):
                if cid in host["main"]:
                    host["main"].remove(cid)
                    removed.append(cid)
    extra = list(host["extra"])
    for cid, n in (add_extra or {}).items():
        for _ in range(int(n)):
            if len(extra) < EXTRA_MAX:
                extra.append(int(cid))
            else:
                extra[-1] = int(cid)
    main = list(host["main"])
    for cid, n in (add_main or {}).items():
        main.extend([int(cid)] * int(n))
    # remove overflow from the tail, preferring neutral fillers first
    excess = len(main) - MAIN_SIZE
    filler_set = set(neutral_fillers())
    if excess > 0:
        keep = []
        removed_fillers = 0
        for i in range(len(main) - 1, -1, -1):
            if removed_fillers < excess and main[i] in filler_set:
                removed.append(main[i])
                removed_fillers += 1
            else:
                keep.append(main[i])
        keep.reverse()
        main = keep
        excess = len(main) - MAIN_SIZE
        while excess > 0:
            removed.append(main.pop())
            excess -= 1
    elif excess < 0 and neutral_repair:
        deck = {"main": main, "extra": extra, "side": host["side"]}
        main, used = build_deck(Counter(main), Counter(extra))
        return {"deck": {"main": main, "extra": extra, "side": host["side"]},
                "removed": removed, "fillers": used}
    return {"deck": {"main": main, "extra": extra, "side": host["side"]},
            "removed": removed, "fillers": []}


def deal_hand(deck, required_hand, filler_pool=None):
    """Take required cards from main deck; pad to 5 with neutral fillers."""
    main = Counter(int(x) for x in deck.get("main") or ())
    hand = Counter(int(x) for x in (required_hand or ()))
    missing = []
    for cid, n in hand.items():
        if main[cid] < n:
            missing.append({"cid": cid, "need": n, "have": main[cid]})
    if missing:
        raise ValueError("hand exceeds deck: %r" % missing)
    rest = main - hand
    fill_need = 5 - sum(hand.values())
    fillers = []
    if fill_need > 0:
        pool = list(filler_pool or neutral_fillers())
        for cid in pool:
            if fill_need <= 0:
                break
            take = min(rest.get(cid, 0), fill_need)
            if take > 0:
                hand[cid] += take
                rest[cid] -= take
                fill_need -= take
                fillers.extend([cid] * take)
    if fill_need > 0:
        for cid in neutral_fillers():
            if fill_need <= 0:
                break
            hand[cid] += 1
            rest[cid] += 1
            fill_need -= 1
            fillers.append(cid)
    return list(hand.elements()), fillers
