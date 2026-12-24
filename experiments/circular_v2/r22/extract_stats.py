"""Tactic database stats."""
from collections import defaultdict


def db_stats(tactics):
    n = len(tactics)
    src_tags = set()
    win_tags, fail_tags = set(), set()
    for t in tactics:
        for s in t.get("support") or []:
            src_tags.add(s.get("tag"))
            (win_tags if s.get("win") else fail_tags).add(s.get("tag"))
    n_ops = [len(t.get("ops") or []) for t in tactics]
    n_p = [len(t.get("P") or []) for t in tactics]
    n_c = [len(t.get("C") or []) for t in tactics]
    n_o = [len(t.get("O") or []) for t in tactics]
    n_r = [len(t.get("R") or []) for t in tactics]
    return {
        "n_tactics": n, "n_source_trajectories": len(src_tags),
        "n_win_source_trajectories": len(win_tags),
        "n_fail_source_trajectories": len(fail_tags),
        "n_multi_source": sum(1 for t in tactics
                              if t.get("n_sources", 1) > 1),
        "n_with_restrictions": sum(1 for t in tactics if t.get("R")),
        "n_with_generic_requirement": sum(
            1 for t in tactics if any(
                r.get("kind") == "generic_card" for r in
                (t.get("P") or []) + (t.get("C") or []))),
        "avg_ops": round(sum(n_ops) / n, 3) if n else 0,
        "avg_P": round(sum(n_p) / n, 3) if n else 0,
        "avg_C": round(sum(n_c) / n, 3) if n else 0,
        "avg_O": round(sum(n_o) / n, 3) if n else 0,
        "avg_R": round(sum(n_r) / n, 3) if n else 0,
        "max_ops": max(n_ops) if n_ops else 0,
        "stage_counts": dict(sorted(CounterStage(tactics).items())),
    }


def CounterStage(tactics):
    c = defaultdict(int)
    for t in tactics:
        for s in t.get("stage") or []:
            c[s] += 1
    return c
