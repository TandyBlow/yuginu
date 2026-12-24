"""DFS helper steps for exploration (auto-advance and keys)."""
import hashlib

from ..r16.policy import policy_decline
from ..r16.search_core import _do
from . import state_view as SV


def _node_key(snap, p, legal, viewer):
    sig = SV.state_sig(SV.compact_state(snap, viewer))
    labs = "|".join(sorted(str(c.get("label", "")) for c in legal))
    blob = f"{sig}:{p.get('name')}:{len(legal)}:{labs}"
    return hashlib.sha256(blob.encode()).hexdigest()[:20]


def _fallback_decline(legal):
    for c in legal:
        lab = str(c.get("label", ""))
        if lab in ("no_chain", "to_bp", "to_ep", "to_m2", "finish",
                   "cancel") or lab.startswith(("no", "cancel")):
            return c
    return legal[0]


def _auto_advance(r, path, viewer, start_turn, start_player, max_actions):
    steps = 0
    while True:
        if r.win_info():
            return "win", path, steps
        if len(path) >= max_actions:
            return "max_actions", path, steps
        if r.state["turn_count"] != start_turn or \
                r.state["turn_player"] != start_player:
            return "turn", path, steps
        if r.ev.get("kind") != "prompt":
            return "end", path, steps
        p = r.prompt()
        legal, mm = r.legal(p)
        if mm.get("blocked") or not legal:
            return "nolegal", path, steps
        if p.get("player") == viewer and len(legal) > 1:
            return "decision", (p, legal, path), steps
        if p.get("player") != viewer:
            try:
                ch = policy_decline(r, p, legal)
            except Exception:
                ch = None
            if ch is None:
                ch = _fallback_decline(legal)
        else:
            ch = legal[0]
        applied = False
        order = [ch] + [c for c in legal if c is not ch]
        for c in order:
            e, rt = _do(r, c, p)
            steps += 1
            if not rt:
                path = path + [e]
                applied = True
                break
        if not applied:
            return "retry", path, steps
        if steps > max_actions:
            return "max_actions", path, steps


def _path_key(actions):
    return tuple(str(a.get("label")) for a in actions)
