"""Requirement matching and state variants for applying one hyperedge."""
from collections import Counter

from . import card_meta as CM
from .plan_state import (_add_count, _remove_count, _patterns_match, copy_state, state_key)


def _selection_variants(available, k, limit=4):
    """Yield up to limit code-multiset selections of size k."""
    items = sorted(available.items())
    out = []

    def rec(idx, left, cur):
        if len(out) >= limit:
            return
        if left == 0:
            out.append(dict(cur))
            return
        if idx >= len(items):
            return
        code, cnt = items[idx]
        max_take = min(cnt, left)
        for take in range(max_take, -1, -1):
            if take:
                cur[code] = take
            rec(idx + 1, left - take, cur)
            cur.pop(code, None)
            if len(out) >= limit:
                return

    rec(0, k, {})
    return out


def _sel_ok(req, sel):
    codes = []
    for code, n in sel.items():
        codes.extend([code] * n)
    if req.get("distinct_codes") and len(set(codes)) != len(codes):
        return False
    if req.get("same_level"):
        levels = set()
        for code in codes:
            fl = CM.type_flags(code)
            if fl.get("xyz") or fl.get("link"):
                return False
            levels.add((CM.meta(code).get("level") or 0) & 0xff)
        if len(levels) != 1:
            return False
    if req.get("link_rating"):
        target = int(req["link_rating"])
        reach = {0}
        for code in codes:
            fl = CM.type_flags(code)
            opts = {1}
            if fl.get("link"):
                lr = int(CM.meta(code).get("level") or 0) & 0xff
                if lr > 0:
                    opts.add(lr)
            reach = {r + o for r in reach for o in opts if r + o <= target}
        if target not in reach:
            return False
    return True


def _match_generic(req, st):
    zone = req.get("zone") or "mzone"
    pats = req.get("patterns") or []
    cards = st["cards"].get(zone) or {}
    matching = {code: cnt for code, cnt in cards.items()
                if _patterns_match(code, pats)}
    total = sum(matching.values())
    if total < int(req.get("count", 1)):
        return []
    return [matching]


def _ss_conflict(edge, st):
    active = [r for r in st.get("restrictions") or []
              if r.get("kind") == "special_summon_restriction"]
    if not active:
        return False
    summoned = []
    for o in edge.get("outputs_detail") or []:
        if o.get("kind") != "card" or o.get("zone") not in ("mzone", "szone"):
            continue
        if o.get("is_extra") or o.get("source_zone") == "extra" or \
                "extra_deck_monster" in set(o.get("patterns") or []):
            summoned.append(o)
    if not summoned:
        return False
    for r in active:
        allowed = r.get("allowed_race")
        if not allowed:
            continue
        for o in summoned:
            race = o.get("race") or CM.meta(o.get("code")).get("race_name")
            if race and race != allowed:
                return True
    return False
