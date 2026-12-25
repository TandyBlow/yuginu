"""Four-regime evaluation over finite games (definitions in MATH_MODEL.md).

node = {"kind": "terminal", "outcome": "win"|"lose"|"draw"}
     | {"kind": "decision", "player": 0|1, "obs": {0: k, 1: k},
        "actions": {action: [(weight, next_sid), ...]}}
     | {"kind": "chance", "actions": {"chance": [(weight, next_sid), ...]}}
Without "obs" each state is its own information set.
"""
import itertools
from collections import defaultdict
from functools import lru_cache


def decision_states(game, player):
    return [s for s, v in game["states"].items()
            if v.get("kind") == "decision" and v.get("player") == player]


def obs_key(game, s, player, prophet=False):
    if prophet:
        return s
    obs = game["states"][s].get("obs")
    if isinstance(obs, dict) and player in obs:
        return obs[player]
    return s


def pure_strategies(game, player, prophet=False, limit=8192):
    groups = defaultdict(list)
    for s in decision_states(game, player):
        groups[obs_key(game, s, player, prophet)].append(s)
    keys = sorted(groups, key=str)
    opts = []
    for k in keys:
        sets = [set(game["states"][s]["actions"]) for s in groups[k]]
        common = set.intersection(*sets) if sets else set()
        if not common:
            raise ValueError("infoset %r has no common legal action" % (k,))
        opts.append(sorted(common))
    total = 1
    for o in opts:
        total *= max(1, len(o))
    if total > limit:
        raise ValueError("strategy space too large: %d" % total)
    for combo in itertools.product(*opts):
        yield {k: a for k, a in zip(keys, combo)}


def _dist(weights):
    z = sum(w for w, _ in weights)
    return [(w / z, nxt) for w, nxt in weights]


def _terminal_value(outcome, win_only=True):
    return 1.0 if outcome == "win" else 0.0


def best_response(game, s, pol1, prophet=False):
    """Max win probability for player 0 against opponent pure policy pol1.

    A path that repeats a state is treated as a zero-value loop (no win).
    """
    states = game["states"]

    def rec(u, path):
        v = states[u]
        kind = v["kind"]
        if kind == "terminal":
            return _terminal_value(v.get("outcome"))
        if u in path:
            return 0.0
        path = path | {u}
        if kind == "chance":
            return sum(w * rec(n, path) for w, n in _dist(v["actions"]["chance"]))
        if v["player"] == 0:
            return max(sum(w * rec(n, path) for w, n in _dist(ch))
                       for ch in v["actions"].values())
        key = obs_key(game, u, 1, prophet)
        act = pol1.get(key)
        if act is None:
            act = sorted(v["actions"])[0]
        return sum(w * rec(n, path) for w, n in _dist(v["actions"][act]))
    return rec(s, frozenset())


def profile(game, s, prophet=False):
    """Values V_sigma(s) for every opponent pure policy sigma (in fixed order)."""
    return [best_response(game, s, pol, prophet=prophet)
            for pol in pure_strategies(game, 1, prophet=prophet)]


def profile_with_policy(game, s, prophet=False):
    out = []
    for pol in pure_strategies(game, 1, prophet=prophet):
        out.append((pol, best_response(game, s, pol, prophet=prophet)))
    return out


def interval(game, s):
    vals = profile(game, s)
    return {"min": min(vals) if vals else None, "max": max(vals) if vals else None,
            "n_opponent_strategies": len(vals)}


def minimax(game, s):
    return interval(game, s)["min"]


def sure_win(game, s):
    return minimax(game, s) == 1.0


def dominates(prof_s, prof_t):
    """Weak/strict dominance of s over t using aligned strategy profiles."""
    if len(prof_s) != len(prof_t):
        raise ValueError("profiles must come from the same strategy set")
    weak = all(a >= b for a, b in zip(prof_s, prof_t))
    strict = weak and any(a > b for a, b in zip(prof_s, prof_t))
    witness = next((i for i, (a, b) in enumerate(zip(prof_s, prof_t))
                    if a < b), None)
    return {"dominates": weak, "strict": strict, "witness": witness}


def compare(game, s, t):
    ps, pt = profile(game, s), profile(game, t)
    out = {"s_dominates_t": dominates(ps, pt),
           "t_dominates_s": dominates(pt, ps),
           "profile_s": ps, "profile_t": pt}
    out["incomparable"] = not (out["s_dominates_t"]["dominates"] or
                               out["t_dominates_s"]["dominates"])
    return out


def family_compare(games, s, t):
    """R3: dominance across every game (opponent model) and every policy."""
    ps, pt = [], []
    for g in games:
        ps.extend(profile(g, s))
        pt.extend(profile(g, t))
    return {"s_dominates_t": dominates(ps, pt),
            "t_dominates_s": dominates(pt, ps),
            "profile_s": ps, "profile_t": pt,
            "sure_win_s": all(v == 1.0 for v in ps),
            "sure_win_t": all(v == 1.0 for v in pt)}


def solo(game, s, prophet=False):
    """R0: no opponent decision nodes. Returns outcome set + probabilities."""
    states = game["states"]

    def reachable_outcomes(u, seen):
        if u in seen:
            return set()
        seen.add(u)
        v = states[u]
        if v["kind"] == "terminal":
            return {v.get("outcome")}
        out = set()
        if v["kind"] == "chance":
            for _, n in v["actions"]["chance"]:
                out |= reachable_outcomes(n, seen)
        else:
            for ch in v["actions"].values():
                for _, n in ch:
                    out |= reachable_outcomes(n, seen)
        return out

    def expected(u, path):
        v = states[u]
        if v["kind"] == "terminal":
            return _terminal_value(v.get("outcome"))
        if u in path:
            return 0.0
        path = path | {u}
        if v["kind"] == "chance":
            return sum(w * expected(n, path)
                       for w, n in _dist(v["actions"]["chance"]))
        return max(sum(w * expected(n, path) for w, n in _dist(ch))
                   for ch in v["actions"].values())

    def guaranteed(u, path):
        v = states[u]
        if v["kind"] == "terminal":
            return _terminal_value(v.get("outcome"))
        if u in path:
            return 0.0
        path = path | {u}
        if v["kind"] == "chance":
            return min(guaranteed(n, path)
                       for _, n in _dist(v["actions"]["chance"]))
        return max(guaranteed(n, path) for ch in v["actions"].values()
                   for _, n in _dist(ch))

    if decision_states(game, 1):
        raise ValueError("solo() requires a game without opponent decisions")
    return {"outcomes": sorted(reachable_outcomes(s, set())),
            "win_prob": expected(s, frozenset()),
            "guaranteed_win_prob": guaranteed(s, frozenset()),
            "sure_win": guaranteed(s, frozenset()) == 1.0}
