"""Independent exhaustive toy rule engine (oracle for R24 virtual cases)."""
from collections import deque

from .toy_state import C, DEFS, TState, normal_slots, start
from .toy_state import _collect, _cond_ok, _op_ok, _spend_normal_after
from .toy_ops import _apply_ops, _draw_branch
from .toy_apply import _apply, actions


def _key(st):
    return (tuple(sorted(c for _, c in st.hand)),
            tuple(sorted(c for _, c in st.field)),
            tuple(sorted(c for _, c in st.grave)),
            tuple(sorted(c for _, c in st.szone)),
            st.deck, st.extra,
            st.normal_used, st.extra_normal, st.grants, st.static_used,
            tuple(sorted(st.hopt)), tuple(sorted(st.locks)),
            st.terminal > 0, st.extra_used > 0,
            tuple(sorted((c, eid) for _, c, eid in st.pending)))


def reach(start_state, depth=4, budget=4000):
    seen = {_key(start_state): 0}
    q = deque([(start_state, 0)])
    states, nodes, trunc = [start_state], 1, False
    while q:
        st, d = q.popleft()
        if d >= depth:
            continue
        for act in actions(st):
            for s2, _ in _apply(st, act):
                nodes += 1
                k = _key(s2)
                if k in seen:
                    continue
                seen[k] = d + 1
                states.append(s2)
                if nodes >= budget:
                    trunc = True
                    return {"states": states, "nodes": nodes,
                            "truncated": trunc}
                q.append((s2, d + 1))
    return {"states": states, "nodes": nodes, "truncated": trunc}


def terminal_potential(st):
    if st.terminal > 0:
        return True
    if any(DEFS[c].get("terminal") for _, c in st.field):
        return True
    if any(c == C["TERM_TRAP"] for _, c in st.szone):
        return True
    for _, c in st.hand:
        if c == C["TERM_TRAP"] or c in (C["HANDTRAP"], C["HANDTRAP_HOPT"]):
            return True
    return False


def signature(st):
    locks = tuple(sorted("cannot_special_summon" if x == "no_extra" else x
                         for x in st.locks))
    return (tuple(sorted(c for _, c in st.field)),
            tuple(sorted(c for _, c in st.hand)),
            tuple(sorted(c for _, c in st.grave)),
            tuple(sorted(c for _, c in st.szone)),
            st.normal_used, normal_slots(st) > 0,
            locks, terminal_potential(st), st.extra_used > 0)
