"""R9 spec builders: strict inert fillers, real openings, audits and hashes."""
import hashlib
import json
import random
from collections import Counter

from ..card_data import FILLERS
from ..r5 import specs as r5_specs
from ..r6.core import load_r6_deck

FILLER_SET = set(int(x) for x in FILLERS)
MAX_HAND = 5


def _deck(deck):
    if isinstance(deck, str):
        return load_r6_deck(deck)
    return deck


def _shuffled(items, seed):
    out = list(items)
    random.Random(int(seed)).shuffle(out)
    return out


def _base_spec(hand, deck, extra, seed=7, forbidden=(), forbidden_action_only=False,
               name="r9"):
    return r5_specs.make_spec(
        list(hand), list(deck), list(extra), seed=int(seed),
        forbidden=set(int(x) for x in forbidden),
        forbidden_action_only=bool(forbidden_action_only), name=name)


def strict_hand_spec(deck, hand_cards, seed=7, name="r9_strict"):
    """Hand = explicit real cards + inert fillers; fillers blocked from all uses."""
    d = _deck(deck)
    hand = [int(x) for x in hand_cards]
    if len(hand) > MAX_HAND:
        raise ValueError(f"hand has more than 5 cards: {hand}")
    main = [int(x) for x in d["main"]]
    remaining = list(main)
    for c in hand:
        if c in remaining:
            remaining.remove(c)
        elif c not in FILLER_SET:
            raise ValueError(f"card {c} not present in deck")
    pad = [c for c in FILLERS if c not in hand]
    hand = hand + [int(x) for x in pad[:MAX_HAND - len(hand)]]
    remaining = _shuffled(remaining, seed)
    extra = _shuffled([int(x) for x in d["extra"]], seed + 101)
    return _base_spec(hand, remaining, extra, seed=seed,
                      forbidden=FILLER_SET, forbidden_action_only=False,
                      name=name)


def natural_spec(deck, seed, name="r9_natural"):
    """True 5-card opening from a shuffled 40-card deck (no artificial fillers)."""
    d = _deck(deck)
    main = _shuffled([int(x) for x in d["main"]], seed)
    hand, rest = main[:MAX_HAND], main[MAX_HAND:]
    extra = _shuffled([int(x) for x in d["extra"]], seed + 101)
    return _base_spec(hand, rest, extra, seed=seed, name=name)


def opening_from_counts(main_counts, extra_cards, seed, name="r9_open"):
    main = [int(c) for c, n in sorted(main_counts.items()) for _ in range(int(n))]
    extra = [int(c) for c in extra_cards]
    if len(main) < 5:
        raise ValueError(f"main deck must have at least 5 cards, got {len(main)}")
    return natural_spec({"main": main, "extra": extra}, seed, name=name)


def hand_from_counts(main_counts, extra_cards, hand_counts, seed=7,
                     name="r9_hand"):
    """Spec with an explicit 5-card hand drawn from main_counts."""
    main = Counter({int(k): int(v) for k, v in dict(main_counts).items()})
    hand = []
    for c, n in sorted(hand_counts.items()):
        if int(n) > main.get(int(c), 0):
            raise ValueError(f"hand requests {n}x {c}, deck has {main.get(int(c), 0)}")
        hand.extend([int(c)] * int(n))
    if len(hand) != MAX_HAND:
        raise ValueError(f"hand must have 5 cards, got {len(hand)}")
    rest = []
    for c, n in sorted(main.items()):
        left = int(n) - int(hand_counts.get(c, 0))
        rest.extend([c] * left)
    extra = [int(c) for c in extra_cards]
    return _base_spec(hand, _shuffled(rest, seed), _shuffled(extra, seed + 101),
                      seed=seed, name=name)


def deck_hash(deck):
    d = _deck(deck)
    obj = {"main": sorted(Counter(int(x) for x in d["main"]).items()),
           "extra": sorted(Counter(int(x) for x in d["extra"]).items())}
    text = json.dumps(obj, sort_keys=True, ensure_ascii=True)
    return hashlib.sha256(text.encode()).hexdigest()


def config_hash(cfg):
    text = json.dumps(cfg, sort_keys=True, ensure_ascii=True, default=str)
    return hashlib.sha256(text.encode()).hexdigest()


def audit_spec(spec, declared_hand, deck=None, cfg=None):
    actual = [int(x) for x in spec.get("hand", ())]
    declared = [int(x) for x in declared_hand]
    if sorted(actual) != sorted(declared):
        raise ValueError(f"declared hand {sorted(declared)} != spec hand {sorted(actual)}")
    out = {
        "declared_hand": sorted(declared),
        "actual_hand": sorted(actual),
        "remaining_main_deck": sorted(int(x) for x in spec.get("deck", ())),
        "extra_deck": sorted(int(x) for x in spec.get("extra", ())),
        "hand_size": len(actual),
        "main_remaining_count": len(spec.get("deck", ())),
        "extra_count": len(spec.get("extra", ())),
        "seed": spec.get("seed"),
        "forbidden": sorted(int(x) for x in spec.get("forbidden", ())),
        "forbidden_action_only": bool(spec.get("forbidden_action_only")),
    }
    out["deck_hash"] = deck_hash(deck if deck is not None
                                 else spec_deck_dict(spec))
    if cfg is not None:
        out["config_hash"] = config_hash(cfg)
    return out


def spec_deck_dict(spec):
    return {"main": list(spec.get("deck", ())) + list(spec.get("hand", ())),
            "extra": list(spec.get("extra", ()))}


def is_strict_filler_spec(spec):
    return FILLER_SET <= set(int(x) for x in spec.get("forbidden", ())) and \
        not bool(spec.get("forbidden_action_only", False))
