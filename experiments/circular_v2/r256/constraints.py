"""Legal deck constraints: sizes, copy limits, aliases and local banlist."""
from collections import Counter

from . import paths as P
from .paths import base_cid

EXTRA_MASK = 0x40 | 0x2000 | 0x800000 | 0x4000000


def load_banlist(path=None, section="2026.1"):
    p = P.Path(path or P.LFLIST)
    meta = {"path": P.rel(p), "section": section, "available": False,
            "sha256": None, "limits": {}}
    if not p.exists():
        return meta
    raw = p.read_bytes()
    meta["sha256"] = P.canonical_sha(len(raw))[:16]
    try:
        text = raw.decode("utf-8-sig")
    except Exception:
        text = raw.decode("gbk", errors="replace")
    limits, cur, active = {}, None, False
    found = False
    for line in text.splitlines():
        if line.startswith("!"):
            if line.strip() == "!" + section:
                active, found = True, True
                continue
            if active:
                break
            continue
        if not active:
            continue
        if line.startswith("#"):
            cur = line.strip().lower()
            continue
        parts = line.split()
        if len(parts) < 2 or not parts[0].isdigit():
            continue
        cid = int(parts[0])
        try:
            n = int(parts[1])
        except ValueError:
            continue
        if cur and "forbidden" in cur:
            n = 0
        elif cur and "semi" in cur:
            n = 2
        elif cur and "limit" in cur:
            n = 1
        limits[cid] = min(n, limits.get(cid, 3))
    meta["available"] = found
    meta["limits"] = limits
    return meta


def default_rules(copy_limit=3, main_size=40, extra_max=15, banlist=None,
                  required_main=None, forbidden=None, label=None):
    return {"main_size": int(main_size), "extra_max": int(extra_max),
            "copy_limit": int(copy_limit), "banlist": dict(banlist or {}),
            "banlist_meta": None, "required_main": dict(required_main or {}),
            "forbidden": [int(x) for x in (forbidden or ())],
            "label": label or ("uniform_%d" % int(copy_limit))}


def with_banlist(rules, section="2026.1"):
    r = dict(rules)
    meta = load_banlist(section=section)
    r["banlist"] = meta["limits"]
    r["banlist_meta"] = meta
    r["label"] = "banlist_%s" % section
    return r


def base_cap(rules, base):
    cap = int(rules.get("copy_limit", 3))
    lim = rules.get("banlist") or {}
    b = int(base)
    if b in lim:
        cap = min(cap, int(lim[b]))
    for cid, n in lim.items():
        if base_cid(cid) == b:
            cap = min(cap, int(n))
    return cap


def card_cap(rules, cid):
    if int(cid) in set(int(x) for x in rules.get("forbidden") or ()):
        return 0
    return base_cap(rules, base_cid(cid))


def validate_deck(main, extra, rules):
    main_c = Counter(int(x) for x in main or ())
    extra_c = Counter(int(x) for x in extra or ())
    errors = []
    by_base = Counter()
    for cid, n in main_c.items():
        by_base[base_cid(cid)] += n
    for cid, n in extra_c.items():
        by_base[base_cid(cid)] += n
    for base, n in by_base.items():
        cap = base_cap(rules, base)
        if n > cap:
            errors.append({"kind": "copy_limit_exceeded", "base_cid": base,
                           "count": n, "limit": cap})
    for cid in list(main_c) + list(extra_c):
        if int(cid) in set(int(x) for x in rules.get("forbidden") or ()):
            errors.append({"kind": "forbidden_card", "cid": int(cid)})
    from experiments.circular_v2.r251 import cards as C
    for cid in main_c:
        if C.is_extra(cid):
            errors.append({"kind": "extra_in_main", "cid": cid})
    for cid in extra_c:
        if not C.is_extra(cid):
            errors.append({"kind": "main_in_extra", "cid": cid})
    if sum(main_c.values()) != int(rules.get("main_size", 40)):
        errors.append({"kind": "main_size", "size": sum(main_c.values()),
                       "expected": int(rules.get("main_size", 40))})
    if sum(extra_c.values()) > int(rules.get("extra_max", 15)):
        errors.append({"kind": "extra_too_large",
                       "size": sum(extra_c.values()),
                       "max": int(rules.get("extra_max", 15))})
    for cid, need in (rules.get("required_main") or {}).items():
        if main_c.get(int(cid), 0) < int(need):
            errors.append({"kind": "required_missing", "cid": int(cid),
                           "need": int(need), "have": main_c.get(int(cid), 0)})
    return {"ok": not errors, "errors": errors,
            "main_count": sum(main_c.values()),
            "extra_count": sum(extra_c.values()),
            "by_base": {str(k): v for k, v in sorted(by_base.items())}}


def deck_counts(deck):
    return (Counter(int(x) for x in (deck.get("main") or ())),
            Counter(int(x) for x in (deck.get("extra") or ())))


def canonical_key(main_c, extra_c):
    return (
        tuple(sorted((int(k), int(v)) for k, v in main_c.items() if v > 0)),
        tuple(sorted((int(k), int(v)) for k, v in extra_c.items() if v > 0)),
    )


def count_cap_ok(counts, rules):
    by = Counter()
    for cid, n in counts.items():
        if int(n) > 0:
            by[base_cid(int(cid))] += int(n)
    for base, n in by.items():
        if n > base_cap(rules, base):
            return False, base
    return True, None
