"""Slot-level common-random-number coupling for paired deck comparisons."""
import hashlib
import itertools
from collections import Counter

from ..r14.vgame_state import freeze


def physical_cards(deck):
    out = []
    for name in sorted(deck):
        out.extend([name] * int(deck[name]))
    return out


def diff_slots(deck, remove_card, add_card):
    """Return slot card lists for D and D'=D-{remove}+{add}."""
    if deck.get(remove_card, 0) <= 0:
        raise ValueError("remove_card not in deck: %s" % remove_card)
    cards0 = physical_cards(deck)
    swap = cards0.index(remove_card)
    cards1 = list(cards0)
    cards1[swap] = add_card
    return {"cards0": cards0, "cards1": cards1, "swap_slot": swap,
            "n": len(cards0), "remove_card": remove_card, "add_card": add_card}


def slot_permutation(seed, n, player=0):
    """Uniform-looking deterministic permutation of slot ids 0..n-1."""
    keys = []
    for s in range(n):
        h = hashlib.blake2b(("%s|%s|%s" % (seed, player, s)).encode(),
                            digest_size=8).digest()
        keys.append((h, s))
    keys.sort()
    return [s for _h, s in keys]


def all_permutations(n):
    return itertools.permutations(range(n))


class EventRng:
    """Hash-keyed uniform stream; stable across runs and aligned by event tag."""

    def __init__(self, seed):
        self.seed = str(seed)
        self.counters = {}
        self.calls = 0

    def uniform(self, tag, player=0):
        key = (tag, int(player))
        c = self.counters.get(key, 0)
        self.counters[key] = c + 1
        self.calls += 1
        h = hashlib.blake2b(
            ("%s|%s|%s|%s" % (self.seed, tag, player, c)).encode(),
            digest_size=8).digest()
        return int.from_bytes(h, "big") / float(1 << 64)

    def reset(self, suffix="merge"):
        self.counters = {}
        self.seed = self.seed + "|" + suffix


class SlotDeck:
    """Ordered physical slots for one player's deck."""

    def __init__(self, slot_cards, order_slots):
        self.slot_cards = list(slot_cards)
        self.order = list(order_slots)

    def card(self, slot):
        return self.slot_cards[slot]

    def peek_cards(self, k):
        return [self.slot_cards[s] for s in self.order[:k]]

    def pop_top(self, k):
        cards = self.peek_cards(k)
        self.order = self.order[k:]
        return cards

    def positions_of(self, name):
        return [i for i, s in enumerate(self.order)
                if self.slot_cards[s] == name]

    def remove_card(self, name, u=None):
        pos = self.positions_of(name)
        if not pos:
            return False
        if len(pos) == 1:
            idx = pos[0]
        else:
            if u is None:
                u = 0.0
            idx = pos[min(len(pos) - 1, int(u * len(pos)))]
        self.order.pop(idx)
        return True

    def cards(self):
        return [self.slot_cards[s] for s in self.order]

    def multiset(self):
        return Counter(self.cards())

    def counts_tuple(self):
        return freeze(self.multiset())


def make_opening_state(slot_cards, opp_cards, perm0, perm1, *,
                       hand_size=3, hand1_size=None, horizon=4, lp=4000,
                       active=0):
    """Create initial RefState and SlotDecks under a slot permutation."""
    from .ref_state import RefState
    h1s = hand_size if hand1_size is None else hand1_size
    deck0 = SlotDeck(slot_cards, perm0)
    deck1 = SlotDeck(opp_cards, perm1)
    h0 = Counter(deck0.pop_top(hand_size))
    h1 = Counter(deck1.pop_top(h1s))
    state = RefState(
        active=active, ply=0, horizon=horizon, lp=(lp, lp),
        hand=(freeze(h0), freeze(h1)),
        deck=(freeze(deck0.multiset()), freeze(deck1.multiset())))
    return state, (deck0, deck1)
