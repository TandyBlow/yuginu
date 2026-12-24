"""Prompt choices for SELECT_SUM and ANNOUNCE_CARD."""
from itertools import combinations

from .native_choices import UnsupportedPrompt, _b, _from_loc, _i


def select_sum_choices(p):
    if "acc" not in p or "cards" not in p:
        raise UnsupportedPrompt(p, "select_sum payload missing fields")
    must = p.get("must", [])
    cards = p.get("cards", [])
    must_sum = sum(e.get("param", 0) for e in must)
    target = p["acc"]
    exact = p.get("mode", 0) == 0
    lo, hi = p.get("min", 0), min(p.get("max", len(cards)), len(cards))
    cands = []
    for k in range(lo, hi + 1):
        for idxs in combinations(range(len(cards)), k):
            s = must_sum + sum(cards[i].get("param", 0) for i in idxs)
            if exact and s != target:
                continue
            if not exact and s < target:
                continue
            cands.append((s, idxs))
    if not exact and cands:
        best = min(s for s, _ in cands)
        cands = [(s, idxs) for s, idxs in cands if s == best]
    out = []
    for _, idxs in cands:
        label = "select_sum:" + ",".join(
            f"c{cards[i]['code']}@{cards[i]['info']['location']}:{cards[i]['info']['sequence']}"
            for i in idxs)
        payload = bytes([len(must) + len(idxs)] + [0] * len(must) + list(idxs))
        out.append(_b(payload, label, [_from_loc(cards[i]) for i in idxs]))
    return out


def announce_choices(p):
    codes = [v for v in p.get("options", ()) if 0 < v < 0x40000000]
    if not codes:
        raise UnsupportedPrompt(p, "announce card/filter synthesis not implemented")
    return [_i(code, f"announce:c{code}") for code in codes]
