"""H4 UCT Monte Carlo tree search over replay prefixes."""
import math

from .engine import expand_prefix


class TNode:
    __slots__ = ("prefix", "depth", "path", "first", "label", "parent",
                 "children", "expanded", "visits", "value", "score")

    def __init__(self, prefix, depth, path, first, label=None, parent=None,
                 score=None):
        self.prefix = prefix
        self.depth = depth
        self.path = path
        self.first = first
        self.label = label
        self.parent = parent
        self.children = []
        self.expanded = False
        self.visits = 0
        self.value = 0.0
        self.score = score or {"utility": 0.0}


def _ucb(child, c):
    if child.visits == 0:
        return 1e9
    mean = child.value / child.visits
    parent_n = max(1, (child.parent.visits if child.parent else 1))
    return mean + c * math.sqrt(math.log(parent_n + 1) / child.visits)


def _reward(node):
    u = float(node.score.get("utility", 0.0))
    return min(1.0, max(0.0, u) / 8000.0)


def run_mcts(ctx, root_prefix):
    root = TNode(root_prefix, 0, frozenset(), None)
    while ctx.budget > 0 and not ctx.budget_exhausted:
        if ctx.timed_out():
            ctx.time_exhausted = True
            return "BUDGET", None
        node, chain = root, [root]
        while node.expanded and node.children:
            best = max(node.children, key=lambda c: _ucb(c, ctx.mcts_c))
            node = best
            chain.append(node)
        if not node.expanded:
            res = expand_prefix(ctx, node.prefix, node.depth, node.path,
                                node.first)
            kind = res["kind"]
            if kind == "WIN":
                return "FOUND", res["route"]
            if kind == "BUDGET":
                return "BUDGET", None
            if kind == "UNSUPPORTED":
                return "UNSUPPORTED", None
            if kind == "ERROR":
                return "ERROR", None
            node.expanded = True
            if kind == "DECISION":
                node.children = [
                    TNode(ch["prefix"], ch["depth"], ch["path"], ch["first"],
                          ch["label"], node, ch["score"])
                    for ch in res["children"]
                ]
                if node.children:
                    nxt = max(node.children, key=_reward)
                    node = nxt
                    chain.append(node)
        reward = _reward(node)
        for n in chain:
            n.visits += 1
            n.value += reward
    if ctx.budget_exhausted or ctx.limit_hit or ctx.time_exhausted:
        return "BUDGET", None
    return "PROVEN", None
