"""Slot-coupled paired MiniDuel simulation with replanning policies."""
from .pair_coupling import (EventRng, make_opening_state, slot_permutation)
from .pair_transition import apply_outcome
from .ref_actions import legal_decisions
from .ref_policy import greedy_choice
from .ref_solver import choose_action
from .ref_state import public_view
from .state_equiv import canonical_ordered, states_equivalent


class VariantSim:
    def __init__(self, state, decks, rng, self_policy, opp_policy, dp_memo):
        self.state = state
        self.decks = decks
        self.rng = rng
        self.self_policy = self_policy
        self.opp_policy = opp_policy
        self.dp_memo = dp_memo
        self.done = False
        self.outcome = None
        self.steps = 0

    def step(self):
        st = self.state
        actions = legal_decisions(st)
        if not actions:
            raise RuntimeError("no legal actions in nonterminal state")
        dm = 1 - st.active if st.phase == "respond" else st.active
        rule = self.self_policy if dm == 0 else self.opp_policy
        if rule == "greedy":
            idx = greedy_choice(actions, public_view(st, dm))
        elif rule == "random":
            u = self.rng.uniform("action", dm)
            idx = min(len(actions) - 1, int(u * len(actions)))
        else:
            idx = choose_action(st, self.self_policy, self.opp_policy,
                                self.dp_memo)
        label, outcomes = actions[idx]
        nxt = apply_outcome(st, label, outcomes, self.decks, self.rng)
        self.state = nxt
        self.steps += 1
        if nxt.winner is not None:
            self.done = True
            self.outcome = nxt.winner
        return label


def _make_sims(cards0, cards1, opp_cards, perm0, perm1, seed, cfg, dp_memo):
    n = len(cards0)
    if len(cards1) != n:
        raise ValueError("deck sizes must match")
    base = {k: cfg[k] for k in ("hand_size", "hand1_size", "horizon", "lp")
            if k in cfg}
    s0, d0 = make_opening_state(cards0, opp_cards, perm0, perm1, **base)
    s1, d1 = make_opening_state(cards1, opp_cards, perm0, perm1, **base)
    r0, r1 = EventRng(seed), EventRng(seed)
    sim0 = VariantSim(s0, d0, r0, cfg["self_policy"], cfg["opp_policy"],
                      dp_memo)
    sim1 = VariantSim(s1, d1, r1, cfg["self_policy"], cfg["opp_policy"],
                      dp_memo)
    return sim0, sim1


def _shared(deck0, deck1):
    if not states_equivalent(deck0.state, deck1.state):
        return False
    for p in (0, 1):
        if canonical_ordered(deck0.decks[p].cards()) != \
                canonical_ordered(deck1.decks[p].cards()):
            return False
    return True


def run_paired_trial(cards0, cards1, opp_cards, seed, *, hand_size=3,
                     hand1_size=None, horizon=4, lp=4000,
                     self_policy="greedy", opp_policy="greedy",
                     dp_memo=None, max_steps=300):
    n = len(cards0)
    perm0 = slot_permutation(seed, n, 0)
    perm1 = slot_permutation(seed, len(opp_cards), 1)
    return run_paired_with_perms(cards0, cards1, opp_cards, perm0, perm1,
                                 seed, hand_size=hand_size,
                                 hand1_size=hand1_size, horizon=horizon,
                                 lp=lp, self_policy=self_policy,
                                 opp_policy=opp_policy, dp_memo=dp_memo,
                                 max_steps=max_steps)


def run_paired_with_perms(cards0, cards1, opp_cards, perm0, perm1, seed, *,
                          hand_size=3, hand1_size=None, horizon=4, lp=4000,
                          self_policy="greedy", opp_policy="greedy",
                          dp_memo=None, max_steps=300):
    cfg = {"hand_size": hand_size, "hand1_size": hand1_size,
           "horizon": horizon, "lp": lp,
           "self_policy": self_policy, "opp_policy": opp_policy}
    dp_memo = dp_memo if dp_memo is not None else {}
    sim0, sim1 = _make_sims(cards0, cards1, opp_cards, perm0, perm1,
                            seed, cfg, dp_memo)
    merged = False
    merged_step = None
    step = 0
    while not (sim0.done and sim1.done):
        if step > max_steps:
            raise RuntimeError("paired simulation exceeded max_steps")
        if not merged and not sim0.done and not sim1.done and \
                _shared(sim0, sim1):
            merged = True
            merged_step = step
            suffix = "merge:%s" % step
            sim0.rng.reset(suffix)
            sim1.rng.reset(suffix)
        if not sim0.done:
            sim0.step()
        if not sim1.done:
            sim1.step()
        if merged:
            for p in (0, 1):
                if canonical_ordered(sim0.decks[p].cards()) != \
                        canonical_ordered(sim1.decks[p].cards()):
                    raise RuntimeError("merged trajectories diverged in decks")
            if not states_equivalent(sim0.state, sim1.state):
                raise RuntimeError("merged trajectories diverged in state")
        step += 1
    return {"seed": seed, "outcome0": sim0.outcome, "outcome1": sim1.outcome,
            "w0": int(sim0.outcome == 0), "w1": int(sim1.outcome == 0),
            "merged": merged, "merged_step": merged_step,
            "steps0": sim0.steps, "steps1": sim1.steps,
            "rng_calls": sim0.rng.calls + sim1.rng.calls}


def simulate_with_perms(cards, opp_cards, perm0, perm1, seed, *,
                        hand_size=3, hand1_size=None, horizon=4, lp=4000,
                        self_policy="greedy", opp_policy="greedy",
                        dp_memo=None):
    cfg = {"hand_size": hand_size, "hand1_size": hand1_size,
           "horizon": horizon, "lp": lp,
           "self_policy": self_policy, "opp_policy": opp_policy}
    base = {k: cfg[k] for k in ("hand_size", "hand1_size", "horizon", "lp")}
    state, decks = make_opening_state(cards, opp_cards, perm0, perm1, **base)
    rng = EventRng(seed)
    sim = VariantSim(state, decks, rng, self_policy, opp_policy,
                     dp_memo if dp_memo is not None else {})
    hand = {"hand0": dict(state.hand[0]), "hand1": dict(state.hand[1])}
    while not sim.done:
        if sim.steps > 300:
            raise RuntimeError("single simulation exceeded max_steps")
        sim.step()
    hand.update({"outcome": sim.outcome, "steps": sim.steps,
                 "state": sim.state, "rng_calls": rng.calls})
    return hand


def simulate_single(cards, opp_cards, seed, **kw):
    p0 = slot_permutation(seed, len(cards), 0)
    p1 = slot_permutation(seed, len(opp_cards), 1)
    return simulate_with_perms(cards, opp_cards, p0, p1, seed, **kw)
