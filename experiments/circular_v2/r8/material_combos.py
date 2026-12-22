"""Static extra-deck material combinations from semantic facts (no card cases)."""
import itertools

from .core import TYPE_LINK, TYPE_MONSTER, TYPE_TUNER, decode_level
from .filters import card_matches_filter
from .mix_rules import mix_combo_ok


def _db(facts, code):
    return (facts.get(int(code)) or {}).get("db")


def _matches(db, entry, target_db):
    if not entry:
        return True
    filt = entry.get("filter") if isinstance(entry, dict) else entry
    if not filt:
        return True
    return card_matches_filter(db, filt, actor_db=target_db)


def _pool(facts, codes):
    out = []
    for c in sorted({int(x) for x in codes}):
        db = _db(facts, c)
        if db and (int(db.get("type", 0)) & TYPE_MONSTER):
            out.append(c)
    return out


def _level_mods(facts, codes):
    out = []
    for c in sorted({int(x) for x in codes}):
        for lc in (facts.get(c) or {}).get("level_changes", ()):
            if lc.get("delta"):
                out.append({"code": c, "delta": int(lc["delta"]),
                            "target_seq": lc.get("target_seq"),
                            "effect_id": lc.get("effect_id")})
    return out


def synchro_combos(facts, pool_codes, target_code, max_combos=400):
    fact = facts.get(int(target_code)) or {}
    proc = fact.get("procedure") or {}
    tdb = fact.get("db")
    if not tdb or proc.get("method") != "synchro" or not proc.get("known"):
        return []
    tlv = decode_level(tdb)
    pool = _pool(facts, pool_codes)
    tuners = [c for c in pool if _db(facts, c)["type"] & TYPE_TUNER and
              _matches(_db(facts, c), proc.get("tuner_filter"), tdb)]
    if proc.get("mix"):
        non_tuners = pool
    else:
        non_tuners = [c for c in pool if not (_db(facts, c)["type"] & TYPE_TUNER)
                      and decode_level(_db(facts, c)) > 0 and
                      _matches(_db(facts, c), proc.get("non_tuner_filter"), tdb)]
    mods = _level_mods(facts, pool_codes)
    min_m = max(2, int(proc.get("min_materials") or 2))
    out, seen = [], set()

    def add(mat_tuple, tuner=None, non=None, mod=None):
        key = (tuple(sorted(mat_tuple)), mod["code"] if mod else None,
               mod["delta"] if mod else None)
        if key in seen:
            return
        seen.add(key)
        out.append({
            "materials": list(mat_tuple), "tuner": tuner,
            "non_tuner": non, "level_change": mod,
            "sum_levels": sum(decode_level(_db(facts, c)) for c in mat_tuple)
            + (mod["delta"] if mod else 0),
        })

    if proc.get("mix"):
        max_mat = proc.get("max_materials")
        top = min_m + 2 if max_mat is None else min(min_m + 2, int(max_mat))
        for k in range(min_m, top + 1):
            for combo in itertools.combinations(pool, k):
                if not mix_combo_ok(proc, [(None, c) for c in combo],
                                    facts, tdb):
                    continue
                base = sum(decode_level(_db(facts, c)) for c in combo)
                if base == tlv:
                    add(combo)
                else:
                    for m in mods:
                        if base + m["delta"] == tlv and m.get("target_seq") == 2:
                            add(combo, mod=m)
                            break
                if len(out) >= max_combos:
                    return out
        return out

    for t in tuners:
        for n in non_tuners:
            if t == n:
                continue
            base = decode_level(_db(facts, t)) + decode_level(_db(facts, n))
            if base == tlv:
                add((t, n), tuner=t, non=n)
            else:
                for m in mods:
                    if base + m["delta"] == tlv:
                        add((t, n), tuner=t, non=n, mod=m)
                        break
        if len(out) >= max_combos:
            return out
    return out


def xyz_combos(facts, pool_codes, target_code, max_combos=400):
    fact = facts.get(int(target_code)) or {}
    proc = fact.get("procedure") or {}
    tdb = fact.get("db")
    if not tdb or proc.get("method") != "xyz" or not proc.get("known"):
        return []
    rank = proc.get("rank") or decode_level(tdb)
    min_m = max(1, int(proc.get("min_materials") or 2))
    filt = proc.get("material_filter")
    cands = [c for c in _pool(facts, pool_codes)
             if decode_level(_db(facts, c)) == rank and
             _matches(_db(facts, c), filt, tdb)]
    out = []
    for combo in itertools.combinations(cands, min_m):
        out.append({"materials": list(combo), "rank": rank})
        if len(out) >= max_combos:
            break
    return out


def _link_assignments(mats, rating, facts):
    options = []
    for c in mats:
        db = _db(facts, c)
        if int(db.get("type", 0)) & TYPE_LINK:
            r = max(1, decode_level(db))
            options.append(list(range(1, min(r, rating) + 1)))
        else:
            options.append([1])

    def rec(i, left):
        if i == len(options):
            return left == 0
        return any(rec(i + 1, left - c) for c in options[i]
                   if c <= left)
    return rec(0, rating)


def link_combos(facts, pool_codes, target_code, max_combos=400):
    fact = facts.get(int(target_code)) or {}
    proc = fact.get("procedure") or {}
    tdb = fact.get("db")
    if not tdb or proc.get("method") != "link" or not proc.get("known"):
        return []
    rating = decode_level(tdb)
    min_m = max(1, int(proc.get("min_materials") or 1))
    max_m = int(proc.get("max_materials") or rating)
    max_m = max(min_m, min(max_m, rating + 2))
    filt = proc.get("material_filter")
    cands = [c for c in _pool(facts, pool_codes)
             if _matches(_db(facts, c), filt, tdb)]
    out = []
    for size in range(min_m, min(len(cands), max_m) + 1):
        for combo in itertools.combinations(cands, size):
            if _link_assignments(combo, rating, facts):
                out.append({"materials": list(combo), "link_rating": rating})
                if len(out) >= max_combos:
                    return out
    return out


def extra_material_combos(facts, pool_codes, target_code, max_combos=400):
    fact = facts.get(int(target_code)) or {}
    proc = fact.get("procedure") or {}
    method = proc.get("method")
    if method == "synchro":
        return synchro_combos(facts, pool_codes, target_code, max_combos)
    if method == "xyz":
        return xyz_combos(facts, pool_codes, target_code, max_combos)
    if method == "link":
        return link_combos(facts, pool_codes, target_code, max_combos)
    return []
