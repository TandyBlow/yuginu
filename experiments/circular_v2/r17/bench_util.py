"""Shared measurement helpers for R17 benchmarks."""
import gc
import json
import math
import statistics
import time
import tracemalloc

from ..r16 import decks
from ..r16.battle_runner import policy_basic
from ..r16.battle_scenarios import build_cases
from ..r16.battle_helpers import turn2
from ..r16.battle_cases import make_spec, deck, card
from ..r16.duel import make_runner
from ..r16.lethal import search_spec
from ..r16.policy import policy_greedy
from ..r16.turns import prefix_to_turn, prefix_to_next_turn
from ..scenarios import make_scenario
from ..card_data import FILLERS
from ..r7.route_replay import replay_route
from .arena import ArenaRunner, DEFAULT_RESERVE
from .backend import shared_corpus_instance

BE = 89631139
NEGATE_ATTACK = 14315573


def pct(vals, q):
    if not vals:
        return None
    s = sorted(vals)
    k = max(0, min(len(s) - 1, int(math.ceil(q * len(s))) - 1))
    return s[k]


def summary(vals):
    if not vals:
        return {}
    return {"n": len(vals), "median": statistics.median(vals),
            "p50": pct(vals, 0.50), "p95": pct(vals, 0.95),
            "p99": pct(vals, 0.99), "min": min(vals), "max": max(vals),
            "mean": statistics.fmean(vals)}


def ms(x):
    return None if x is None else round(x * 1000.0, 4)


def us(x):
    return None if x is None else round(x * 1e6, 3)


def timed_ms(fn, reps=1):
    vals = []
    out = None
    for _ in range(reps):
        t = time.perf_counter()
        out = fn()
        vals.append(time.perf_counter() - t)
    return out, [ms(v) for v in vals]


def build_scenarios(corpus):
    cases = build_cases()
    s3 = cases["three_blue_eyes_lethal"]["spec"]
    p3 = cases["three_blue_eyes_lethal"]["prefix"]
    s2 = make_spec(mzone=[card(BE, 1, 0), card(BE, 1, 1)])
    p2 = turn2(s2)
    empty = make_spec(hand=[], deck=[], extra=[], opp_hand=[], opp_deck=[],
                      opp_extra=[], draw_count=0, opp_draw_count=0,
                      start_count=0)
    nine = make_scenario("base")
    wuzhi = make_spec(self_player=0, hand=[36458063, 78700060, 7672244, 423585],
                      deck=deck(20), opp_hand=[FILLERS[i] for i in range(5)], opp_deck=deck(20),
                      draw_count=0, opp_draw_count=0, start_count=0)
    spec40, meta40 = decks.build_initial_state(
        "experiments/circular_v2/r5_decks/原神.ydk",
        "experiments/circular_v2/r5_decks/耀圣.ydk", seed=7, self_player=1)
    adv40 = prefix_to_turn(spec40, player=1, corpus=corpus)
    spec40b, meta40b = decks.build_initial_state(
        "experiments/circular_v2/r5_decks/耀圣.ydk",
        "experiments/circular_v2/r5_decks/原神.ydk", seed=11, self_player=1)
    adv40b = prefix_to_turn(spec40b, player=1, corpus=corpus)
    neg = make_spec(mzone=[card(BE, 1, 0), card(BE, 1, 1), card(BE, 1, 2)],
                    opp_szone=[card(NEGATE_ATTACK, 0x0A, 0)])
    pre_neg = turn2(neg)
    return {
        "empty": {"spec": empty, "prefix": []},
        "nine_card": {"spec": nine, "prefix": []},
        "three_be": {"spec": s3, "prefix": p3},
        "two_be": {"spec": s2, "prefix": p2},
        "wuzhi_r13": {"spec": wuzhi, "prefix": []},
        "three_be_negate": {"spec": neg, "prefix": pre_neg},
        "real_40_zhanji": {"spec": spec40, "prefix": adv40.get("prefix", []),
                           "meta": meta40, "adv_status": adv40.get("status")},
        "real_40_yaosheng": {"spec": spec40b,
                             "prefix": adv40b.get("prefix", []),
                             "meta": meta40b, "adv_status": adv40b.get("status")},
    }


def mp_roundtrip(task):
    backend, algo, budget, reps = task
    c = shared_corpus_instance()
    s2 = make_spec(mzone=[card(BE, 1, 0), card(BE, 1, 1)])
    p2 = turn2(s2)
    t0 = time.perf_counter()
    statuses = []
    for _ in range(reps):
        r = search_spec(s2, prefix=p2, player=1, search_budget=budget,
                        backend=backend, algo=algo, corpus=c,
                        information_mode="perfect_info", max_prompts=300)
        statuses.append(r["status"])
    return {"tasks": reps, "elapsed": time.perf_counter() - t0,
            "statuses": statuses}


def mp_worker(task):
    return mp_roundtrip(task)
