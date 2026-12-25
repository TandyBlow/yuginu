"""R25.7 state equivalence: bisimulation over future behaviour, not zone equality.

Two states are merged only when they are strongly bisimilar over the full
transition system (action labels -> successor equivalence classes) and carry
the same terminal outcome. Same zone contents with different chain,
activation limits, public information or restrictions are NOT merged unless
their future behaviour is identical.
"""


def _edge_label(edge):
    if isinstance(edge, dict):
        return (edge.get("action"), edge.get("event"))
    return tuple(edge)


def partition_refinement(states, transitions, terminal):
    """Strong bisimulation partition of a finite LTS.

    states: iterable of hashable state ids.
    transitions: dict state -> list of (action, event, next_state).
    terminal: dict state -> outcome label (e.g. 'win'/'lose'/None), used as
        part of the state label.
    Returns dict state -> block id; two states are bisimilar iff equal.
    """
    states = list(states)
    block = {s: ("init", terminal.get(s)) for s in states}
    while True:
        classes = {}
        new_block = {}
        for s in states:
            outs = tuple(sorted((_edge_label((k[0], k[1])), block[k[2]])
                                for k in transitions.get(s, ())
                                if k[2] in block))
            sig = (block[s][1] if isinstance(block[s], tuple) else block[s],
                   outs)
            new_block[s] = classes.setdefault(sig, len(classes))
        if _same_partition(new_block, block):
            return new_block
        block = new_block


def _same_partition(a, b):
    if set(a) != set(b):
        return False
    for s in a:
        for t in a:
            if (a[s] == a[t]) != (b[s] == b[t]):
                return False
    return True


def bisimilar(states, transitions, terminal, s, t):
    part = partition_refinement(states, transitions, terminal)
    return part[s] == part[t]


def behaviour_signature(state, transitions, terminal, depth=3):
    """Bounded behavioural signature (for tests/inspection)."""
    if depth <= 0:
        return (terminal.get(state),)
    outs = sorted((k[0], k[1], behaviour_signature(k[2], transitions,
                                                   terminal, depth - 1))
                  for k in transitions.get(state, ()))
    return (terminal.get(state), tuple(outs))


def merge_equivalent(states, transitions, terminal):
    part = partition_refinement(states, transitions, terminal)
    reps = {}
    for s, b in part.items():
        reps.setdefault(b, []).append(s)
    return part, reps


def outcome_equivalent(states, transitions, terminal, s, t):
    """Reachable terminal-outcome sets equal (weaker than bisimulation)."""
    def reach(start):
        seen, stack = set(), [start]
        outs = set()
        while stack:
            u = stack.pop()
            if u in seen:
                continue
            seen.add(u)
            if terminal.get(u) is not None:
                outs.add(terminal[u])
            for k in transitions.get(u, ()):
                stack.append(k[2])
        return outs
    return reach(s) == reach(t)
