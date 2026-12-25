"""Bounded joint solvers over canonical states: BFS baseline and DFS improved."""
from collections import deque

from experiments.circular_v2.r23 import actions as AC
from experiments.circular_v2.r231 import canon, capability as CAP, patches

from . import transition as TR

PRIORITY = {"trigger": 0, "extra_summon": 1, "activate": 2,
            "activate_place": 3, "normal_summon": 4, "tribute_summon": 5,
            "set_trap": 6, "skip_pending": 7}


def _order(acts):
    return sorted(acts, key=lambda a: (PRIORITY.get(a.get("type"), 9),
                                       int(a.get("cid") or 0),
                                       str(a.get("eid") or "")))


def _cap(state):
    return CAP.capability(state)


def _set_triggers_exist(state):
    """True if any card reacts to event SET (disables POR for trap sets)."""
    patches.install()
    for z in ("hand", "mzone", "emz", "szone", "fzone", "grave", "removed"):
        for inst in getattr(state, z):
            if inst.get("cid", 0) <= 0 or inst.get("token"):
                continue
            try:
                cs = patches._semantics(inst["cid"])
            except Exception:
                continue
            for e in cs.get("effects") or ():
                if e.get("trigger_like") and "SET" in (
                        e.get("trigger_events") or ()):
                    return True
    return False


def _por_skip(last_key, cur_key):
    """Conservative partial-order reduction: commuting trap sets."""
    return (last_key is not None and last_key[0] == "set_trap"
            and cur_key[0] == "set_trap"
            and last_key[1] != cur_key[1] and cur_key < last_key)


class Solver:
    """Shares canonical-state expansion cache and statistics across calls."""

    def __init__(self, choice_cap=2, use_cache=True, por=True):
        from . import patch_r24
        patch_r24.install()
        self.choice_cap = int(choice_cap)
        self.use_cache = use_cache
        self.por = bool(por)
        self.expand_cache = {}
        self.calls = 0
        self.cache_hits = 0
        self.nodes_total = 0

    def _expand(self, state):
        key = (canon.canon_sig(state), state.phase,
               state.flags.get("turn_player"), self.choice_cap)
        if self.use_cache and key in self.expand_cache:
            self.cache_hits += 1
            return self.expand_cache[key]
        acts = _order(AC.enumerate_actions(state))
        dedup, seen = [], set()
        for a in acts:
            k = TR.dedup_key(state, a)
            if k in seen:
                continue
            seen.add(k)
            dedup.append(a)
        if self.use_cache:
            self.expand_cache[key] = dedup
        return dedup

    def _rec(self, state, depth, actions, trace, cap, stoch):
        return {"depth": depth, "actions": actions, "trace": trace,
                "state": state, "capability": cap, "stochastic": stoch,
                "path_stochastic": stoch}

    def _result(self, records, nodes, seen, trunc, stop_hit=False):
        eff = [r for r in records
               if r["capability"]["effective"] and not r["path_stochastic"]]
        return {
            "records": records, "nodes": nodes, "states": seen,
            "truncated": trunc,
            "budget_exhausted": bool(trunc.get("budget")),
            "depth_exhausted": bool(trunc.get("depth")),
            "effective": bool(eff), "effective_records": len(eff),
            "max_effective": max((r["capability"]["cap_count"] for r in eff),
                                 default=0),
            "stop_hit": stop_hit,
        }

    def bfs(self, start, depth=3, budget=150, stop=None):
        self.calls += 1
        records = [self._rec(start, 0, [], [], _cap(start), False)]
        seen = {canon.canon_sig(start): 0}
        q = deque([(start, 0, [], [], False)])
        nodes, trunc = 1, {"budget": False, "depth": False}
        while q:
            st, d, atr, str_, pstoch = q.popleft()
            acts = self._expand(st)
            if not acts:
                continue
            if d >= depth:
                trunc["depth"] = True
                continue
            for act in acts:
                for out in TR.step(st, act, cap=self.choice_cap):
                    nodes += 1
                    s2 = out["state"]
                    sig = canon.canon_sig(s2)
                    if sig in seen:
                        continue
                    seen[sig] = d + 1
                    stoch = TR.stochastic(act) or pstoch
                    rec = self._rec(s2, d + 1, atr + [out["action"]],
                                    str_ + [out], _cap(s2), stoch)
                    records.append(rec)
                    if stop and stop(rec):
                        return self._result(records, nodes, len(seen), trunc,
                                            stop_hit=True)
                    if nodes >= budget:
                        trunc["budget"] = True
                        return self._result(records, nodes, len(seen), trunc)
                    q.append((s2, d + 1, rec["actions"], rec["trace"],
                              stoch))
        return self._result(records, nodes, len(seen), trunc)

    def dfs(self, start, depth=3, budget=150, stop=None):
        """Improved: depth-first priority order + POR + transposition."""
        self.calls += 1
        records = [self._rec(start, 0, [], [], _cap(start), False)]
        seen = {canon.canon_sig(start): 0}
        stack = [(start, 0, [], [], None, False)]
        nodes, trunc = 1, {"budget": False, "depth": False}
        while stack:
            st, d, atr, str_, last, pstoch = stack.pop()
            acts = self._expand(st)
            if not acts:
                continue
            if d >= depth:
                trunc["depth"] = True
                continue
            no_por = not self.por or _set_triggers_exist(st)
            children = []
            for act in acts:
                cur = TR.dedup_key(st, act)
                if not no_por and _por_skip(last, cur):
                    continue
                for out in TR.step(st, act, cap=self.choice_cap):
                    nodes += 1
                    s2 = out["state"]
                    sig = canon.canon_sig(s2)
                    if sig in seen and seen[sig] <= d + 1:
                        continue
                    seen[sig] = d + 1
                    stoch = TR.stochastic(act) or pstoch
                    rec = self._rec(s2, d + 1, atr + [out["action"]],
                                    str_ + [out], _cap(s2), stoch)
                    records.append(rec)
                    if stop and stop(rec):
                        return self._result(records, nodes, len(seen), trunc,
                                            stop_hit=True)
                    if nodes >= budget:
                        trunc["budget"] = True
                        return self._result(records, nodes, len(seen), trunc)
                    children.append((s2, d + 1, rec["actions"],
                                     rec["trace"], cur, stoch))
                if nodes >= budget:
                    break
            stack.extend(reversed(children))
        return self._result(records, nodes, len(seen), trunc)


def explore(start, depth=3, budget=150, choice_cap=2, algorithm="dfs",
            solver=None, stop=None):
    sv = solver or Solver(choice_cap=choice_cap)
    fn = sv.dfs if algorithm == "dfs" else sv.bfs
    return fn(start, depth=depth, budget=budget, stop=stop)


def best_record(res):
    recs = [r for r in res.get("records") or ()
            if r["capability"]["effective"] and not r["path_stochastic"]]
    if not recs:
        return None
    recs.sort(key=lambda r: (-r["capability"]["cap_count"], r["depth"]))
    return recs[0]
