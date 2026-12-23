"""Model 1: necessary initial hand size K(D,G)."""
import time

from .hand_combos import (clean_deck, enumerate_hand_multisets, replace_card)
from .vgame_engine import Oracle
from .vgame_state import initial_state


def min_hand_size(rules, deck, goal, base_state=None, *, max_h=None,
                  oracle_kwargs=None, max_witness_hands=8):
    t0 = time.perf_counter()
    deck = clean_deck(deck)
    n = sum(deck.values())
    max_h = n if max_h is None else min(int(max_h), n)
    base = base_state or initial_state(hand={}, deck={})
    oracle = Oracle(rules, base, goal, **(oracle_kwargs or {}))
    searched_hands = 0
    unknown_seen = False
    unknown_hands = 0
    search_nodes = 0
    for h in range(0, max_h + 1):
        witnesses = []
        reach = unreach = unk = 0
        for hand, rem, weight in enumerate_hand_multisets(deck, h):
            searched_hands += 1
            res = oracle.can_achieve(hand, rem)
            search_nodes += res.get("nodes", 0)
            if res["status"] == "reachable":
                reach += 1
                if len(witnesses) < max_witness_hands:
                    witnesses.append({
                        "hand": hand, "remaining_deck": rem,
                        "weight": weight, "witness": res["witness"],
                        "nodes": res.get("nodes"),
                    })
            elif res["status"] == "unknown":
                unk += 1
                unknown_seen = True
            else:
                unreach += 1
        if reach > 0:
            return {
                "status": "reachable", "k": h, "deck_size": n,
                "searched_hands": searched_hands,
                "minimal_hands_found": reach,
                "witness_hands": witnesses,
                "unknown_at_h": unk,
                "had_unknown_lower": unknown_seen,
                "search_nodes": search_nodes,
                "oracle_calls": oracle.calls,
                "elapsed_sec": round(time.perf_counter() - t0, 5),
            }
        unknown_hands += unk
    status = "unknown" if unknown_seen else "proven_unreachable"
    return {
        "status": status, "k": None, "deck_size": n,
        "searched_hands": searched_hands, "unknown_hands": unknown_hands,
        "search_nodes": search_nodes, "oracle_calls": oracle.calls,
        "elapsed_sec": round(time.perf_counter() - t0, 5),
    }


def card_contribution(rules, deck, goal, card, *, mode="blank",
                      base_state=None, **kwargs):
    """K(D,G) with the card usable vs unavailable, deck size preserved for blank."""
    deck = clean_deck(deck)
    allowed = min_hand_size(rules, deck, goal, base_state=base_state, **kwargs)
    if mode == "blank":
        deck2 = replace_card(deck, card, "blank")
    elif mode == "remove":
        deck2 = replace_card(deck, card, None)
    else:
        raise ValueError("mode must be blank or remove")
    forbidden = min_hand_size(rules, deck2, goal, base_state=base_state, **kwargs)
    delta = None
    zero = None
    if allowed.get("k") is not None and forbidden.get("k") is not None:
        delta = forbidden["k"] - allowed["k"]
        zero = (delta == 0)
    return {
        "card": card, "mode": mode,
        "allowed": allowed, "card_forbidden": forbidden,
        "delta_k_forbidden_minus_allowed": delta,
        "zero_contribution": zero,
        "note": ("zero_contribution means another route achieves the same "
                 "minimal hand size without this card"),
    }


def contributions_all(rules, deck, goal, cards=None, **kwargs):
    deck = clean_deck(deck)
    cards = list(cards) if cards is not None else sorted(deck)
    return {c: card_contribution(rules, deck, goal, c, **kwargs) for c in cards}
