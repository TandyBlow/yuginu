"""Checkpointed DFS exploration E0-E7 with failure-trajectory harvest."""
import hashlib
import time

from ..r16.policy import policy_decline
from ..r16.search_core import _do
from ..r17.arena import ArenaRunner
from ..r18 import info as I
from . import novelty as NV
from . import state_view as SV
from .explore_order import order_options, make_rng
from .trace import build_ctx, make_root

MODES = ("E0", "E1", "E2", "E3", "E4", "E5", "E6", "E7")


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


def run_explore(deck_path, opp_path, seed, mode="E2", node_budget=200,
                time_limit=5.0, branch=3, viewer=1, stop_on_win=True,
                max_keep=3, min_depth=4, max_actions=260, targets=None,
                bank=None, corpus=None, opp_lp=8000):
    t0 = time.perf_counter()
    spec, root, corpus = make_root(deck_path, opp_path, seed, viewer,
                                   opp_lp, corpus)
    r = ArenaRunner(spec, mode="v2", corpus=corpus, extended=True,
                    prefix=root, stop_gc=True)
    ctx = build_ctx(spec)
    bank = NV.import_bank(bank) if bank else NV.empty_bank()
    if targets:
        bank["targets"].update(str(t) for t in targets)
    rng = make_rng(mode, seed)
    start_turn, start_player = r.state["turn_count"], r.state["turn_player"]
    stats = {"nodes": 0, "engine_steps": 0}
    win_routes, fail_routes, deepest = [], [], [[]]
    stop = [None]
    m = mode.upper()

    def remaining():
        return (stop[0] is None and stats["nodes"] < node_budget and
                time.perf_counter() - t0 < time_limit)

    def dfs(path, seen_sigs):
        if not remaining():
            return
        status, data, es = _auto_advance(r, path, viewer, start_turn,
                                         start_player, max_actions)
        stats["engine_steps"] += es
        if status == "win":
            win_routes.append(list(data))
            if stop_on_win:
                stop[0] = "win"
            return
        if status != "decision":
            if status in ("turn", "end", "nolegal", "retry",
                          "max_actions") and len(data) >= min_depth:
                fail_routes.append((list(data), status))
            return
        p, legal, path = data
        if len(path) > len(deepest[0]):
            deepest[0] = list(path)
        snap = r.snapshot2()
        obs = I.public_observation(snap, viewer)
        nk = _node_key(snap, p, legal, viewer)
        pass_window = p.get("name") in ("SELECT_CHAIN", "SELECT_EFFECTYN",
                                         "SELECT_YESNO")
        if nk in seen_sigs and not pass_window:
            return
        if m in ("E3", "E7"):
            bank["states"].add(nk)
        stats["nodes"] += 1
        opts = order_options(m, p, legal, r, viewer, ctx, obs, rng, bank,
                             seen_sigs)
        cp = r.save()
        for ch in opts[:branch]:
            if not remaining():
                break
            e, rt = _do(r, ch, p)
            stats["engine_steps"] += 1
            if rt:
                r.restore(cp)
                continue
            if m in ("E4", "E7"):
                NV.add_choice_novelty(bank, ch, p, ctx)
            if m in ("E5", "E6", "E7"):
                ts = NV.transition_sig(ch, p, ctx)
                if ts:
                    bank["transitions"].add(ts)
            new_path = path + [e]
            if len(new_path) > len(deepest[0]):
                deepest[0] = list(new_path)
            dfs(new_path, seen_sigs | {nk})
            r.restore(cp)
            if stop[0]:
                break
        r.restore(cp)
        r.pop(cp)

    try:
        dfs([], set())
    finally:
        r.close()
    if not fail_routes and len(deepest[0]) >= min_depth:
        fail_routes.append((list(deepest[0]), "budget"))
    elif len(deepest[0]) >= min_depth:
        have = {_path_key(a) for a, _ in fail_routes}
        if _path_key(deepest[0]) not in have:
            fail_routes.append((list(deepest[0]), "budget"))
    fail_routes.sort(key=lambda x: -len(x[0]))
    covered = False
    if stop[0] == "win":
        covered = True
    if not covered and not remaining() and stats["nodes"] >= node_budget:
        stop[0] = "node_budget"
    elif not covered and stop[0] is None and \
            time.perf_counter() - t0 >= time_limit:
        stop[0] = "time_limit"
    trajectories, seen_paths = [], set()
    for acts in win_routes[:max_keep]:
        k = _path_key(acts)
        if k in seen_paths:
            continue
        seen_paths.add(k)
        trajectories.append({"actions": acts, "win": True,
                             "terminal": "win"})
    for acts, term in fail_routes[:max_keep + 2]:
        k = _path_key(acts)
        if k in seen_paths or len(trajectories) >= max_keep * 2:
            continue
        seen_paths.add(k)
        trajectories.append({"actions": acts, "win": False,
                             "terminal": term})
    return {
        "seed": seed, "mode": mode, "budget_nodes": node_budget,
        "time_limit": time_limit, "nodes_used": stats["nodes"],
        "engine_steps": stats["engine_steps"],
        "elapsed": round(time.perf_counter() - t0, 4),
        "win": bool(win_routes),
        "stopped_reason": stop[0] or "budget",
        "trajectories": trajectories,
        "bank": NV.export_bank(bank),
        "root_len": len(root),
    }
