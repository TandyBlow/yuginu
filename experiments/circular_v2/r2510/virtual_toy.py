"""P4 synthetic resource-model counterexamples and pruning verification."""
from collections import Counter


def _apply(state, act):
    res, flags, used, profit = state
    if act["name"] in used:
        return None
    need = Counter(act.get("pre") or {})
    if any(res.get(k, 0) < v for k, v in need.items()):
        return None
    for k, v in (act.get("consume") or {}).items():
        if res.get(k, 0) < v:
            return None
        res[k] -= v
        if res[k] <= 0:
            res.pop(k, None)
    for k, v in (act.get("gain") or {}).items():
        res[k] = res.get(k, 0) + v
    if act.get("flag"):
        flags = flags | {act["flag"]}
    return (res, flags, used | {act["name"]},
            profit + int(act.get("profit") or 0))


def _key(state):
    res, flags, used, profit = state
    return (tuple(sorted(res.items())), tuple(sorted(flags)),
            tuple(sorted(used)))


def _score(state, payoff):
    res, flags, used, profit = state
    value = int(profit)
    for tok, v in (payoff.get("tokens") or {}).items():
        if res.get(tok, 0) >= v:
            value += int((payoff.get("value") or {}).get(tok, 1))
    for flg, v in (payoff.get("flags") or {}).items():
        if flg in flags:
            value += int(v)
    return value


def solve_exhaustive(case, max_depth=6):
    start = (dict(case["init"]), frozenset(), frozenset(), 0)
    best = _score(start, case.get("payoff") or {})
    best_path = []
    nodes = 0
    stack = [(start, [])]
    while stack:
        st, path = stack.pop()
        nodes += 1
        sc = _score(st, case.get("payoff") or {})
        if sc > best:
            best, best_path = sc, path
        if len(path) >= max_depth:
            continue
        for act in case["actions"]:
            ns = _apply((dict(st[0]), st[1], st[2], st[3]), act)
            if ns is not None:
                stack.append((ns, path + [act["name"]]))
    return {"best": best, "path": best_path, "nodes": nodes}


def _latent_reachable(state, case, remaining):
    """Delayed payoff: any action not yet used becomes legal within depth."""
    if remaining <= 0:
        return False
    res, flags, used, _ = state
    for act in case["actions"]:
        if act["name"] in used:
            continue
        need = Counter(act.get("pre") or {})
        if all(res.get(k, 0) >= v for k, v in need.items()):
            return True
    return False


def solve_pruned(case, max_depth=6):
    """Dominance + limited lookback + delayed-payoff lookahead pruning."""
    start = (dict(case["init"]), frozenset(), frozenset(), 0)
    best = _score(start, case.get("payoff") or {})
    best_path = []
    seen = {}
    frontier = [(start, [])]
    nodes = 0
    pruned = 0
    for depth in range(max_depth + 1):
        nxt = []
        for st, path in frontier:
            nodes += 1
            sc = _score(st, case.get("payoff") or {})
            if sc > best:
                best, best_path = sc, path
            if depth == max_depth:
                continue
            for act in case["actions"]:
                ns = _apply((dict(st[0]), st[1], st[2], st[3]), act)
                if ns is None:
                    continue
                k = _key(ns)
                if k in seen:
                    pruned += 1
                    continue
                old = seen.get(k)
                if old is not None:
                    pruned += 1
                    continue
                seen[k] = depth
                if not _latent_reachable(ns, case, max_depth - depth - 1):
                    if _score(ns, case.get("payoff") or {}) <= sc and \
                            not ns[2] - st[2]:
                        pruned += 1
                        continue
                nxt.append((ns, path + [act["name"]]))
        # dominance: keep states whose resources+flags not subset of another
        keep = []
        for st, path in nxt:
            res, flags, used, _ = st
            dominated = False
            for st2, _p2 in nxt:
                if st2 is st:
                    continue
                r2, f2 = st2[0], st2[1]
                if all(r2.get(k, 0) >= v for k, v in res.items()) and \
                        flags <= f2 and (res != r2 or flags != f2):
                    dominated = True
                    break
            if dominated:
                pruned += 1
            else:
                keep.append((st, path))
        frontier = keep
    return {"best": best, "path": best_path, "nodes": nodes,
            "pruned": pruned}


def _score_path(case, path):
    st = (dict(case["init"]), frozenset(), frozenset(), 0)
    for nm in path:
        act = next(a for a in case["actions"] if a["name"] == nm)
        st = _apply((dict(st[0]), st[1], st[2], st[3]), act)
        if st is None:
            return -1
    return _score(st, case.get("payoff") or {})
