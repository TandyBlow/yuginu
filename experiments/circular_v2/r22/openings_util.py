"""Helpers for structural opening enumeration."""
from collections import Counter

from . import card_meta as CM
from . import plan_state as PS


def _req_hand_kind(r):
    return r.get("zone") == "hand" and r.get("kind") in (
        "card", "generic_card")


def _req_matches(r, code):
    if r.get("kind") == "card":
        return r.get("code") == code
    if r.get("kind") == "generic_card":
        return PS._patterns_match(code, r.get("patterns") or [])
    return False


def _assign_hand(reqs, hand):
    """Can hand cards cover hand requirements (counts, generic/card)?"""
    reqs = [r for r in reqs if _req_hand_kind(r)]
    counts = Counter()
    for r in reqs:
        counts[(r.get("var"), r.get("count", 1),
                r.get("kind"), r.get("code"),
                tuple(r.get("patterns") or []))] += int(r.get("count") or 1)
    items = []
    for key, n in sorted(counts.items(), key=lambda kv: str(kv[0])):
        items.append((key[2], key[3], tuple(key[4]), int(n)))

    def rec(i, left):
        if i == len(items):
            return True
        kind, code, pats, n = items[i]
        r = {"kind": kind, "code": code, "patterns": list(pats)}

        def take(k, rem):
            if k == n:
                return rec(i + 1, rem)
            for j, c in enumerate(rem):
                if _req_matches(r, c):
                    if take(k + 1, rem[:j] + rem[j + 1:]):
                        return True
            return False
        return take(0, left)
    return rec(0, list(hand))


def _base_ok(tactic, main_counts, extra_counts, hand_len):
    for r in list(tactic.get("P") or []) + list(tactic.get("C") or []):
        if _req_hand_kind(r):
            continue
        k, z = r.get("kind"), r.get("zone")
        cnt = int(r.get("count") or r.get("amount") or 1)
        if k == "normal_summon":
            if cnt > 1:
                return False
        elif k == "lp":
            if cnt > 8000:
                return False
        elif k == "effect_use":
            continue
        elif z == "deck":
            if k == "deck_card" and main_counts.get(r.get("code"), 0) < cnt:
                return False
            if k == "deck_count" and sum(main_counts.values()) - hand_len < cnt:
                return False
        elif z == "extra":
            if k == "card" and extra_counts.get(r.get("code"), 0) < cnt:
                return False
            if k == "generic_card":
                got = sum(n for c, n in extra_counts.items()
                          if PS._patterns_match(c, r.get("patterns") or []))
                if got < cnt:
                    return False
        elif r.get("absent"):
            continue
        elif z in ("mzone", "szone", "grave", "removed", "overlay",
                   "fzone"):
            return False
        else:
            return False
    return True


def _flags(tactic):
    rs = tactic.get("R") or []
    return {
        "normal_summon": any(r.get("kind") == "normal_summon"
                             for r in (tactic.get("P") or []) +
                             (tactic.get("C") or [])),
        "self_lock": any(r.get("kind") in (
            "cannot_ss", "special_summon_restriction",
            "attack_limit", "cannot_attack") for r in rs),
        "extra_deck": any(r.get("zone") == "extra"
                          for r in (tactic.get("P") or []) +
                          (tactic.get("C") or [])),
        "generic_material": any(r.get("kind") == "generic_card" and
                                r.get("material_rule")
                                for r in (tactic.get("P") or []) +
                                (tactic.get("C") or [])),
        "restrictions": [r.get("kind") for r in rs],
    }
