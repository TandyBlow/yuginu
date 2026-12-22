"""Scenario specs for real R5 decks: openings, fillers, and paired hands."""
from collections import Counter
from pathlib import Path
import random

from ..card_data import FILLERS
from ..r4.ydk import load_ydk

R5_DIR = Path(__file__).resolve().parent.parent / "r5_decks"
MAIN_FILES = (
    "原神.ydk", "耀圣.ydk", "math_minus_1.ydk", "math_minus_2.ydk",
    "math_minus_3.ydk", "math_no_laplacian.ydk", "原神_45.ydk", "耀圣_45.ydk",
)
BEST_FILE = "best_deck.ydk"
EMPTY_DECK = {"main": [], "extra": [], "side": []}


def load_deck(name, root=None):
    if name == BEST_FILE:
        path = Path(root or ".") / BEST_FILE
        if not path.exists():
            path = Path(__file__).resolve().parents[3] / BEST_FILE
    else:
        path = R5_DIR / name
    return load_ydk(path)


def load_all(root=None, include_best=True):
    out = {}
    for name in MAIN_FILES:
        out[name] = load_deck(name, root)
    if include_best:
        out[BEST_FILE] = load_deck(BEST_FILE, root)
    return out


def _shuffled(cards, seed):
    out = list(cards)
    random.Random(seed).shuffle(out)
    return out


def _split_opp(opp_deck, opp_seed, opp_hand=None):
    main = list((opp_deck or EMPTY_DECK)["main"])
    if opp_hand is not None:
        rest = list(main)
        want = list(opp_hand)
        removed = 0
        for code in want:
            if code in rest:
                rest.remove(code)
                removed += 1
        rest = _shuffled(rest, opp_seed)
        return list(opp_hand), rest
    shuffled = _shuffled(main, opp_seed)
    return shuffled[:5], shuffled[5:]


def make_spec(hand, deck, extra, opp_deck=None, seed=7, opp_hand=None,
              opp_seed=None, first_player=0, turn_limit=2, forbidden=(),
              forbidden_action_only=False, name="r5"):
    opp_hand_use, opp_rest = _split_opp(opp_deck, opp_seed if opp_seed is not None
                                       else seed + 7919, opp_hand)
    return {
        "name": name, "seed": int(seed), "hand": list(hand), "deck": list(deck),
        "extra": list(extra), "opp_hand": opp_hand_use, "opp_mzone": [],
        "opp_szone": [], "opp_deck": opp_rest,
        "opp_policy": {"mode": "passive"}, "forbidden": set(forbidden),
        "forbidden_action_only": bool(forbidden_action_only),
        "turn_limit": turn_limit,
        "self_player": 1 if int(first_player) == 1 else 0,
        "first_player": int(first_player), "rules": {},
    }


def opening_spec(deck, seed, opp_deck=None, opp_seed=None, opp_hand=None,
                 first_player=0, turn_limit=2, name="r5", extra=None,
                 forbidden=(), forbidden_action_only=False):
    """Shuffle the full deck with seed; first 5 cards become the opening."""
    main = _shuffled(deck["main"], seed)
    hand, rest = main[:5], main[5:]
    ex = _shuffled(deck["extra"] if extra is None else extra, seed + 101)
    return make_spec(hand, rest, ex, opp_deck=opp_deck,
                     seed=seed, opp_hand=opp_hand,
                     opp_seed=opp_seed if opp_seed is not None else seed + 7919,
                     first_player=first_player, turn_limit=turn_limit,
                     forbidden=forbidden, forbidden_action_only=forbidden_action_only,
                     name=name)


def hand_spec(deck, hand, seed=7, opp_deck=None, opp_hand=None,
              opp_seed=None, first_player=0, turn_limit=2, name="r5",
              forbidden=(), forbidden_action_only=False):
    """Explicit hand (may contain fillers); remaining real deck cards stay in deck."""
    rest = list(deck["main"])
    removed = 0
    for code in hand:
        if code in rest:
            rest.remove(code)
            removed += 1
    rest = _shuffled(rest, seed)
    extra = _shuffled(deck["extra"], seed + 101)
    return make_spec(hand, rest, extra, opp_deck=opp_deck, seed=seed,
                     opp_hand=opp_hand, opp_seed=opp_seed,
                     first_player=first_player, turn_limit=turn_limit,
                     forbidden=forbidden, forbidden_action_only=forbidden_action_only,
                     name=name)


def single_card_spec(deck, card, opp_deck=None, seed=7, opp_present=False):
    hand = [card] + FILLERS[:4]
    opp_hand = None
    if opp_present:
        opp_hand = list(FILLERS[:4]) + [89631139]
    spec = hand_spec(deck, hand, seed=seed, opp_deck=opp_deck,
                     opp_hand=opp_hand, opp_seed=seed + 33,
                     name=f"single_{card}", forbidden=set(FILLERS),
                     forbidden_action_only=True)
    if opp_present:
        spec["opp_mzone"] = [{"code": 89631139, "position": 1, "sequence": 0}]
    return spec


def pair_spec(deck, card_a, card_b, seed=7, opp_deck=None):
    hand = [card_a, card_b] + FILLERS[:3]
    return hand_spec(deck, hand, seed=seed, opp_deck=opp_deck,
                     name=f"pair_{card_a}_{card_b}", forbidden=set(FILLERS),
                     forbidden_action_only=True)


def conditional_opp_hand(trap_code, seed=7, fill=4):
    return [trap_code] + list(FILLERS[:fill])


def paired_specs(deck, opp_deck, indices, base_seed=5000, first_player=0):
    """Same shuffle seeds and same opponent hand stream across paired decks."""
    out = []
    for i in indices:
        seed = base_seed + i
        out.append(opening_spec(deck, seed, opp_deck=opp_deck,
                                opp_seed=base_seed + 90000 + i,
                                first_player=first_player, name=f"paired_{i}"))
    return out


def distinct_main(deck):
    return sorted(Counter(deck["main"]).items())
