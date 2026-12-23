"""Incremental exact evaluation with provably safe canonical state reuse."""
import time

from ..r14.vgame_state import freeze
from . import common
from .pair_sim import run_paired_trial
from .ref_actions import legal_decisions
from .ref_policy import greedy_choice
from .ref_solver import (_add_scaled, _pick, _unresolved_vec, terminal_vec)
from .ref_state import RefState, opening_states, public_view
from .state_equiv import canonical_state


def _solve_inc(state, sp, op, memo, stats, origin):
    tv = terminal_vec(state)
    if tv is not None:
        return tv
    stats["requests"] += 1
    key = canonical_state(state)
    hit = memo.get(key)
    if hit is not None:
        vec, org = hit
        stats["hits"] += 1
        if org == origin:
            stats["hits_same_origin"] += 1
        else:
            stats["hits_cross_origin"] += 1
        return vec
    stats["computed"] += 1
    actions = legal_decisions(state)
    if not actions:
        out = _unresolved_vec(state)
        memo[key] = (out, origin)
        return out
    dm = 1 - state.active if state.phase == "respond" else state.active
    rule = sp if dm == 0 else op
    action_vecs = []
    for action, outcomes in actions:
        acc = (0.0, 0.0, 0.0, 0.0, 0.0)
        if not outcomes:
            acc = _unresolved_vec(state)
        for nxt, p in outcomes:
            if p > 0:
                acc = _add_scaled(acc, _solve_inc(nxt, sp, op, memo, stats,
                                                  origin), p)
        action_vecs.append((action, acc))
    if rule == "greedy":
        idx = greedy_choice(actions, public_view(state, dm))
        result = action_vecs[idx][1]
    else:
        result = _pick(action_vecs, rule, dm)
    memo[key] = (result, origin)
    return result


def eval_deck_inc(deck0, opp, *, hand_size, horizon, lp, self_policy,
                  opp_policy, memo, stats, origin):
    totals = (0.0,) * 5
    for st, prob in opening_states(deck0, opp, hand_size=hand_size,
                                   horizon=horizon, lp=lp):
        totals = _add_scaled(totals, _solve_inc(st, self_policy, opp_policy,
                                                memo, stats, origin), prob)
    return totals


def _new_stats():
    return {"computed": 0, "hits": 0, "hits_same_origin": 0,
            "hits_cross_origin": 0, "requests": 0}


def run_pair(deck0, deck1, opp, *, hand_size=2, horizon=2, lp=2000,
             self_policy="greedy", opp_policy="greedy"):
    cfg = dict(hand_size=hand_size, horizon=horizon, lp=lp,
               self_policy=self_policy, opp_policy=opp_policy)
    t0 = time.perf_counter()
    m0, s0 = {}, _new_stats()
    v0 = eval_deck_inc(deck0, opp, memo=m0, stats=s0, origin=0, **cfg)
    m1, s1 = {}, _new_stats()
    v1 = eval_deck_inc(deck1, opp, memo=m1, stats=s1, origin=1, **cfg)
    indep_sec = time.perf_counter() - t0
    t1 = time.perf_counter()
    ms, ss = {}, _new_stats()
    vs0 = eval_deck_inc(deck0, opp, memo=ms, stats=ss, origin=0, **cfg)
    vs1 = eval_deck_inc(deck1, opp, memo=ms, stats=ss, origin=1, **cfg)
    shared_sec = time.perf_counter() - t1
    keys0, keys1 = set(m0), set(m1)
    overlap = keys0 & keys1
    union = keys0 | keys1
    exact_match = (max(abs(v0[i] - vs0[i]) for i in range(5)) < 1e-12 and
                   max(abs(v1[i] - vs1[i]) for i in range(5)) < 1e-12)
    comp_ind = s0["computed"] + s1["computed"]
    comp_sh = ss["computed"]
    return {
        "config": cfg, "deck0": deck0, "deck1": deck1, "opponent": opp,
        "outcome_deck0": [round(x, 8) for x in vs0],
        "outcome_deck1": [round(x, 8) for x in vs1],
        "exact_match_vs_independent": exact_match,
        "states_computed_independent_total": comp_ind,
        "states_computed_shared": comp_sh,
        "states_saved": comp_ind - comp_sh,
        "reusable_overlap_states": len(overlap),
        "states_unique_to_one_deck": len(union) - len(overlap),
        "shared_requests": ss["requests"],
        "shared_hits_total": ss["hits"],
        "shared_hits_cross_origin": ss["hits_cross_origin"],
        "shared_hits_within_deck": ss["hits_same_origin"],
        "cache_hit_rate": round(ss["hits"] / (ss["hits"] + comp_sh), 6)
        if (ss["hits"] + comp_sh) else None,
        "cross_reuse_hit_rate": round(ss["hits_cross_origin"] /
                                      (ss["hits"] + comp_sh), 6)
        if (ss["hits"] + comp_sh) else None,
        "memo_size_independent_sum": len(m0) + len(m1),
        "memo_size_shared": len(ms),
        "independent_sec": round(indep_sec, 5),
        "shared_sec": round(shared_sec, 5),
        "time_saved_sec": round(indep_sec - shared_sec, 5),
        "time_saved_fraction": round(1 - shared_sec / indep_sec, 4)
        if indep_sec > 0 else None,
        "independent_stats": [s0, s1], "shared_stats": ss,
    }


def wrong_reuse_counterexample():
    """Same visible zones, different remaining deck -> different exact value."""
    opp = {"res": 1, "blank": 2}
    s0 = RefState(horizon=2, lp=(2000, 2000),
                  hand=(freeze({"starter": 1}), freeze({"res": 1})),
                  deck=(freeze({"big": 1, "blank": 2}),
                        freeze({"res": 1, "blank": 2})))
    s1 = RefState(horizon=2, lp=(2000, 2000),
                  hand=(freeze({"starter": 1}), freeze({"res": 1})),
                  deck=(freeze({"blank": 3}),
                        freeze({"res": 1, "blank": 2})))
    from .ref_solver import value_of_state
    w0 = value_of_state(s0, "greedy", "greedy")[0]
    w1 = value_of_state(s1, "greedy", "greedy")[0]
    visible_key = lambda s: (s.active, s.ply, s.horizon, s.phase,
                             s.pending, s.lp, s.hand, s.field, s.gy,
                             s.banished, s.normal_used, s.special_used,
                             s.attacked, s.gy_used, s.hopt_used,
                             s.restrictions, s.delayed, s.resolved,
                             s.winner)
    return {
        "description": "Same hand/field/GY/LP/active, different deck remainder",
        "naive_visible_key_equal": visible_key(s0) == visible_key(s1),
        "canonical_key_equal": canonical_state(s0) == canonical_state(s1),
        "exact_W0": round(w0, 8), "exact_W1": round(w1, 8),
        "exact_values_differ": abs(w0 - w1) > 1e-9,
        "why_reuse_safe_or_not":
            "Deck contents affect starter legality/search/SS/draws; naive key wrongly merges."}


def run(out_dir=None, verbose=True):
    out_dir = common.ensure_dir(out_dir or common.OUT_DIR)
    opp = {"res": 1, "big": 1, "neg": 1, "blank": 1}
    pairs = {
        "starter_to_draw2": (
            {"burn2": 1, "res": 2, "starter": 1, "big": 1},
            {"burn2": 1, "res": 2, "big": 1, "draw2": 1}),
        "starter_to_starter2": (
            {"starter": 1, "big": 1, "res": 2, "burn2": 1},
            {"starter2": 1, "big": 1, "res": 2, "burn2": 1}),
        "blank_to_brick_inert": (
            {"starter": 1, "big": 1, "res": 1, "blank": 3},
            {"starter": 1, "big": 1, "res": 1, "brick": 3}),
    }
    results = {}
    for name, (d0, d1) in pairs.items():
        r = run_pair(d0, d1, opp)
        results[name] = r
        if verbose:
            print(name, "saved", r["states_saved"], "overlap",
                  r["reusable_overlap_states"], "cross_hits",
                  r["shared_hits_cross_origin"], "time_saved",
                  r["time_saved_fraction"])
    wrong = wrong_reuse_counterexample()
    # paired simulation on blank->brick: expect merge at step 0
    from .pair_coupling import physical_cards
    d0, d1 = pairs["blank_to_brick_inert"]
    pair_probe = run_paired_trial(physical_cards(d0), physical_cards(d1),
                                  physical_cards(opp), 11, hand_size=2,
                                  horizon=2, lp=2000,
                                  self_policy="greedy", opp_policy="greedy")
    out = {
        "schema": "r15_incremental_reuse_v1",
        "pairs": results,
        "wrong_reuse_counterexample": wrong,
        "inert_pair_probe": pair_probe,
        "elapsed_sec": None,
    }
    common.write_json(out_dir / "incremental_reuse.json", out)
    if verbose:
        print("wrong reuse:", wrong)
        print("inert paired probe merged:", pair_probe["merged"],
              "equal outcomes", pair_probe["outcome0"] == pair_probe["outcome1"])
    return out
