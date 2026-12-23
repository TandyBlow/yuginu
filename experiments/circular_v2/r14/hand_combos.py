"""Small combinatorial helpers for hand multisets."""
from math import comb


def clean_deck(deck):
    return {str(k): int(v) for k, v in dict(deck).items() if int(v) > 0}


def denominator(deck, h):
    n = sum(clean_deck(deck).values())
    if h < 0 or h > n:
        return 0
    return comb(n, h)


def enumerate_hand_multisets(deck, h):
    """Yield (hand_dict, remaining_dict, weight=prod C(deck_i,h_i))."""
    d = clean_deck(deck)
    names = sorted(d)
    out = []

    def rec(i, left, chosen, ways):
        if i == len(names):
            if left == 0:
                out.append((dict(chosen), ways))
            return
        name = names[i]
        n = d[name]
        for k in range(min(n, left) + 1):
            if k:
                chosen[name] = k
            rec(i + 1, left - k, chosen, ways * comb(n, k))
            if k:
                del chosen[name]

    rec(0, h, {}, 1)
    for hand, ways in out:
        rem = {name: d[name] - hand.get(name, 0)
               for name in names if d[name] - hand.get(name, 0) > 0}
        yield hand, rem, ways


def physical_deck(deck):
    out = []
    for name, n in sorted(clean_deck(deck).items()):
        out.extend([name] * int(n))
    return out


def replace_card(deck, card, replacement="blank"):
    d = dict(clean_deck(deck))
    n = d.pop(card, 0)
    if not n:
        return d
    if replacement is None:
        return d
    d[replacement] = d.get(replacement, 0) + n
    return d
