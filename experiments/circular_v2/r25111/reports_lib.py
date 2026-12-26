"""Shared helpers for R25.11.1 report generation."""
import argparse
import json

from experiments.circular_v2.r25111 import paths as P


def W(name, lines):
    P.write_text(name, "\n".join(lines) + "\n")


def J(name, default=None):
    return P.read_json(name, default)


def _ok_rows(goals):
    return "; ".join(
        "%s: goal=%s states=%s routes=%s engine=%s" % (
            g["label"], g["goal_met"], g["n_goal_states"], g["n_routes"],
            (g["verifies"][0].get("ok") if g.get("verifies") else None))
        for g in goals)


def _accept_stats(ea):
    s = ea.get("summary") or {}
    ok = sum(v.get("engine_ok", 0) for v in s.values())
    n = sum(v.get("engine_routes_checked", 0) for v in s.values())
    return ok, n, ea.get("seconds")


