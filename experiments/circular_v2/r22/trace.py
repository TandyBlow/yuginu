"""Replay trajectories with compact per-step snapshots and events."""
import time
from types import SimpleNamespace

from ..r16 import decks
from ..r16.search_core import _do
from ..r16.policy import policy_decline
from ..r16.turns import prefix_to_turn
from ..r17.arena import ArenaRunner
from ..r17.backend import shared_corpus_instance
from . import op_model as OM
from . import state_view as SV


def build_ctx(spec):
    from ..r18 import v2_features as VF
    return SimpleNamespace(own_deck=VF.features_for_lists(
        spec.get("deck") or [], spec.get("extra") or []))


def make_root(deck_path, opp_path, seed, viewer=1, opp_lp=8000,
              corpus=None):
    spec, meta = decks.build_initial_state(
        str(deck_path), str(opp_path), seed=seed, self_player=viewer,
        opp_lp=opp_lp)
    corpus = corpus or shared_corpus_instance()
    root = prefix_to_turn(spec, player=viewer, corpus=corpus).get(
        "prefix") or []
    return spec, root, corpus


def _messages(r):
    ev = getattr(r, "ev", None)
    if not isinstance(ev, dict):
        return []
    msgs = ev.get("messages")
    if isinstance(msgs, list):
        return msgs
    if ev.get("kind") == "prompt":
        return list(ev.get("messages") or [])
    return list(ev.get("messages") or []) if msgs else []


def _ev_name(m):
    return m.get("name") if isinstance(m, dict) else str(m)


def _compact_events(msgs, limit=40):
    out = []
    for m in msgs[:limit]:
        if not isinstance(m, dict):
            continue
        item = {"name": m.get("name"), "type": m.get("type")}
        pl = m.get("payload")
        if isinstance(pl, (bytes, bytearray)):
            item["hex"] = bytes(pl[:24]).hex()
        elif isinstance(pl, str):
            item["text"] = pl[:80]
        out.append(item)
    return out


def _alt_summary(legal, limit=80):
    out = []
    for ch in legal[:limit]:
        out.append({
            "label": str(ch.get("label", ""))[:120],
            "cards": [{"code": c.get("code"), "player": c.get("player"),
                       "location": c.get("location")}
                      for c in (ch.get("cards") or [])[:8]],
        })
    return out


def _choose_by_label(legal, label):
    for ch in legal:
        if ch.get("label") == label:
            return ch
    return None


def replay_actions(spec, root, actions, viewer=1, max_steps=1200,
                   corpus=None, trace_snapshots=True):
    """Replay action entries after root; return compact trace."""
    corpus = corpus or shared_corpus_instance()
    r = ArenaRunner(spec, mode="v2", corpus=corpus, extended=True,
                    prefix=root, stop_gc=True)
    t0 = time.perf_counter()
    steps, final_win, status = [], None, "end"
    executed = []
    try:
        snap = r.snapshot2()
        init_cs = SV.compact_state(snap, viewer)
        for i, act in enumerate(actions[:max_steps]):
            if r.win_info():
                final_win = r.win_info()
                status = "win"
                break
            if r.ev.get("kind") != "prompt":
                status = "not_prompt"
                break
            p = r.prompt()
            legal, mm = r.legal(p)
            if mm.get("blocked") or not legal:
                status = "nolegal"
                break
            label = act.get("label") if isinstance(act, dict) else str(act)
            ch = _choose_by_label(legal, label)
            if ch is None:
                status = "divergence"
                break
            pre_cs = SV.compact_state(snap, viewer) if trace_snapshots \
                else None
            op = OM.op_from_choice(ch, p)
            alt = _alt_summary(legal) if p.get("player") == viewer else []
            entry, retry = _do(r, ch, p)
            executed.append(entry)
            msgs = _messages(r)
            after_ev = r.ev
            post_snap = r.snapshot2()
            post_cs = SV.compact_state(post_snap, viewer) \
                if trace_snapshots else None
            step = {
                "i": i, "pt": p.get("name"), "player": p.get("player"),
                "label": ch.get("label"), "op": op,
                "cards": op.get("cards"), "n_legal": len(legal),
                "alt": alt, "retry": bool(retry),
                "events": _compact_events(msgs),
                "event_names": [_ev_name(m) for m in msgs],
                "pre": pre_cs, "post": post_cs,
                "pre_sig": SV.state_sig(pre_cs) if pre_cs else None,
                "post_sig": SV.state_sig(post_cs) if post_cs else None,
                "chain_after": len(post_snap.get("chain") or []),
                "win": bool(r.win_info()),
                "post_prompt": (after_ev.get("prompt") or {}).get("name")
                if isinstance(after_ev, dict) and
                isinstance(after_ev.get("prompt"), dict) else None,
            }
            steps.append(step)
            snap = post_snap
            if retry:
                status = "retry"
                break
            if r.win_info():
                final_win = r.win_info()
                status = "win"
                break
        else:
            status = "actions_exhausted"
        if final_win is None and r.win_info():
            final_win = r.win_info()
        final_cs = SV.compact_state(snap, viewer)
        return {
            "status": status, "win": bool(final_win),
            "win_info": final_win if isinstance(final_win, (dict, str, int))
            else (bool(final_win) if final_win else None),
            "steps": steps, "actions_executed": executed,
            "n_actions": len(executed),
            "init_state": init_cs, "final_state": final_cs,
            "init_sig": SV.state_sig(init_cs),
            "final_sig": SV.state_sig(final_cs),
            "elapsed": round(time.perf_counter() - t0, 4),
            "engine_steps": len(executed),
        }
    finally:
        r.close()


def replay_trajectory(deck_path, opp_path, seed, actions, viewer=1,
                      opp_lp=8000, corpus=None):
    spec, root, corpus = make_root(deck_path, opp_path, seed, viewer,
                                   opp_lp, corpus)
    tr = replay_actions(spec, root, actions, viewer, corpus=corpus)
    tr.update({"seed": seed, "root_len": len(root)})
    return tr
