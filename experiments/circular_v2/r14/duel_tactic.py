"""Tactical reachability / waiting models on MiniDuel states (player 0)."""
import time
from dataclasses import replace
from math import comb

from .duel_actions import legal_decisions
from .duel_state import (DState, set_player_deck, set_player_hand)
from .hand_combos import enumerate_hand_multisets
from .model_waiting import waiting_exact
from .vgame_state import count, freeze, thaw, total


def duel_tactic_base(*, field=None, gy=None, lp=(4000, 4000),
                     opp_field=None, opp_deck=None):
    return DState(active=0, ply=0, horizon=1, phase="act", pending=None,
                  lp=tuple(lp), hand=((), ()), deck=((), ()),
                  field=(freeze(field or {}), freeze(opp_field or {})),
                  gy=(freeze(gy or {}), ()), banished=((), ()))


def duel_goal_met(state, goal):
    if not goal:
        return False
    f = thaw(state.field[0])
    if "field_has" in goal:
        for k, n in goal["field_has"].items():
            if f.get(k, 0) < int(n):
                return False
    if "field_has_any" in goal:
        if not any(f.get(k, 0) > 0 for k in goal["field_has_any"]):
            return False
    if "field_count_ge" in goal and total(state.field[0]) < int(goal["field_count_ge"]):
        return False
    if "lp_opp_le" in goal and state.lp[1] > int(goal["lp_opp_le"]):
        return False
    if "opp_field_empty" in goal:
        if (total(state.field[1]) == 0) != bool(goal["opp_field_empty"]):
            return False
    if "hand_has_any" in goal:
        h = thaw(state.hand[0])
        if not any(h.get(k, 0) > 0 for k in goal["hand_has_any"]):
            return False
    return True


class DuoOracle:
    def __init__(self, base_state, goal, max_nodes=20000, time_limit=10.0):
        self.base = base_state
        self.goal = goal
        self.max_nodes = int(max_nodes)
        self.time_limit = float(time_limit)
        self.cache = {}
        self.calls = 0

    def _start(self, hand, deck):
        st = replace(self.base, active=0, phase="act", pending=None,
                     winner=None, normal_used=False, special_used=False,
                     attacked=False, gy_used=False)
        st = set_player_hand(st, 0, hand)
        st = set_player_deck(st, 0, deck)
        return st

    def can_achieve(self, hand, deck, use_cache=True):
        key = (freeze(hand), freeze(deck))
        if use_cache and key in self.cache:
            return self.cache[key]
        self.calls += 1
        start = self._start(hand, deck)
        t0 = time.perf_counter()
        if duel_goal_met(start, self.goal):
            res = {"status": "reachable", "witness": [], "nodes": 0,
                   "exhausted": False, "elapsed_sec": 0.0}
            if use_cache:
                self.cache[key] = res
            return res
        seen = {start}
        stack = [(start, [])]
        nodes = 0
        exhausted = False
        while stack:
            if nodes >= self.max_nodes or \
                    time.perf_counter() - t0 >= self.time_limit:
                exhausted = True
                break
            st, path = stack.pop()
            nodes += 1
            for label, outcomes in legal_decisions(st):
                if label == "end_turn":
                    continue
                for nxt, prob in outcomes:
                    if prob <= 0:
                        continue
                    if duel_goal_met(nxt, self.goal):
                        res = {"status": "reachable",
                               "witness": path + [label], "nodes": nodes,
                               "exhausted": False,
                               "elapsed_sec": round(time.perf_counter() - t0, 5)}
                        if use_cache:
                            self.cache[key] = res
                        return res
                    if nxt in seen:
                        continue
                    seen.add(nxt)
                    stack.append((nxt, path + [label]))
        res = {"status": "unknown" if exhausted else "unreachable",
               "witness": None, "nodes": nodes, "exhausted": exhausted,
               "elapsed_sec": round(time.perf_counter() - t0, 5)}
        if use_cache:
            self.cache[key] = res
        return res


def reach_fraction(oracle, deck, h):
    t0 = time.perf_counter()
    den = comb(sum(deck.values()), h)
    reach = unreach = unknown = 0
    w_reach = w_unreach = w_unknown = 0
    witness = None
    for hand, rem, w in enumerate_hand_multisets(deck, h):
        res = oracle.can_achieve(hand, rem)
        if res["status"] == "reachable":
            reach += 1; w_reach += w
            if witness is None:
                witness = {"hand": hand, "actions": res["witness"]}
        elif res["status"] == "unknown":
            unknown += 1; w_unknown += w
        else:
            unreach += 1; w_unreach += w
    return {
        "method": "duel_exact_exists_enumeration", "h": h,
        "denominator": den, "reachable_numerator": w_reach,
        "unreachable_numerator": w_unreach, "unknown_numerator": w_unknown,
        "probability": round(w_reach / den, 10) if den else 0.0,
        "resolved": w_unknown == 0, "witness": witness,
        "hands_multisets": reach + unreach + unknown,
        "oracle_calls": oracle.calls,
        "elapsed_sec": round(time.perf_counter() - t0, 5),
    }


def min_hand(oracle, deck, max_h=5):
    deck = {k: int(v) for k, v in deck.items() if int(v) > 0}
    n = sum(deck.values())
    for h in range(0, min(max_h, n) + 1):
        hits = []
        unknown = False
        for hand, rem, w in enumerate_hand_multisets(deck, h):
            res = oracle.can_achieve(hand, rem)
            if res["status"] == "reachable":
                if len(hits) < 5:
                    hits.append({"hand": hand, "witness": res["witness"]})
            elif res["status"] == "unknown":
                unknown = True
        if hits:
            return {"status": "reachable", "k": h, "witness_hands": hits}
    return {"status": "unknown" if unknown else "proven_unreachable",
            "k": None}


def waiting(oracle, initial_hand, remaining_deck, H_values=(0, 1, 2, 3, 5, 8, 10)):
    deck = {k: int(v) for k, v in remaining_deck.items() if int(v) > 0}
    def ff(hand, rem):
        return oracle.can_achieve(hand, rem)["status"]
    return waiting_exact(ff, initial_hand, deck, H_values=H_values)
