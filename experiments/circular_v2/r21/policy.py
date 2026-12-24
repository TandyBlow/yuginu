"""Leak-free public-information online decision interface for R21.

The policy only consumes strict public observations, masked legal choices,
own deck counts, tactic clauses/op sequences and the executed action history.
It never reads hidden deck order, opponent hand, face-down cards, random
state or cached hidden-world hashes. No simulation is performed; simulation
budget is reserved and ignored so decisions are deterministic in public state.
"""
import json
import time
from collections import Counter

from ..r16.policy import policy_decline, pass_choice
from ..r16.search_core import _do
from ..r17.arena import ArenaRunner
from ..r18 import ordering as O
from ..r19 import fairness as F
from ..r20 import plan_match as PM
from ..r20 import plan_runner_util as PRU
from . import library as L
from . import paths

POLICY_VERSION = "r21-public-v3"
SELECTION_MODES = ("first", "coverage", "empirical", "shared_prefix")


def _op_key(op):
    refs = tuple(sorted((int(r.get("code", 0) or 0),
                         r.get("location"))
                        for r in (op.get("refs") or [])))
    return (op.get("prompt"), op.get("type"), refs,
            json.dumps(op.get("place"), sort_keys=True),
            op.get("position"), op.get("desc"))


def shared_prefix_len(ops_a, ops_b):
    n = 0
    for a, b in zip(ops_a or [], ops_b or []):
        if _op_key(a) != _op_key(b):
            break
        n += 1
    return n


def selection_order(matched, strategy="coverage", stats=None, mass=None):
    """Order matched tactics by a public, training-only selection rule."""
    stats = stats or {}
    mass = mass or {}
    if strategy == "first":
        return list(matched)
    if strategy == "coverage":
        return sorted(matched, key=lambda t: (-mass.get(t["tactic_id"], 0),
                                             t["tactic_id"]))
    if strategy == "empirical":
        def rate(t):
            s = stats.get(t["tactic_id"]) or {}
            return ((s.get("wins", 0) + 1.0) /
                    (s.get("trials", 0) + 2.0), mass.get(t["tactic_id"], 0))
        return sorted(matched, key=lambda t: (-rate(t)[0], -rate(t)[1],
                                             t["tactic_id"]))
    if strategy == "shared_prefix":
        scores = {}
        for i, t in enumerate(matched):
            others = [u for j, u in enumerate(matched) if j != i]
            if not others:
                scores[t["tactic_id"]] = 0.0
            else:
                scores[t["tactic_id"]] = sum(
                    shared_prefix_len(t.get("ops"), u.get("ops"))
                    for u in others) / float(len(others))
        return sorted(matched, key=lambda t: (-scores[t["tactic_id"]],
                                             -mass.get(t["tactic_id"], 0),
                                             t["tactic_id"]))
    raise ValueError(f"unknown selection strategy: {strategy}")


class TacticTracker:
    __slots__ = ("tactic_id", "ops", "pending", "dead", "done",
                 "plan_actions", "mismatch_prompt")

    def __init__(self, tactic):
        self.tactic_id = tactic["tactic_id"]
        self.ops = list(tactic.get("ops") or [])
        self.pending = [o["op_id"] for o in self.ops
                        if (o.get("preconditions", {}).get("turn_player")
                            in (None, 1)
                            and (o.get("preconditions", {}).get("turn_count")
                                 or 1) >= 1)]
        self.dead = False
        self.done = not bool(self.ops)
        self.plan_actions = 0
        self.mismatch_prompt = None


class PublicPolicy:
    """Stateful policy over a single game (state holds only public history)."""

    def __init__(self, library, selection="coverage", tactic_stats=None,
                 tactic_mass=None, policy_seed=0, viewer=1):
        self.library = list(library or [])
        self.selection = selection
        self.stats = tactic_stats or {}
        self.mass = tactic_mass or {}
        self.policy_seed = int(policy_seed)
        self.viewer = int(viewer)
        self.memory = {"switches": 0, "plan_actions": 0,
                       "fallback_actions": 0, "matched_ids": [],
                       "trackers": [], "active": None, "init": False,
                       "fallback_counts": {}, "fallback_recent": []}

    def _init(self, obs, hand_codes, deck_counts, extra_counts):
        matched = L.match_tactics(hand_codes, deck_counts, extra_counts,
                                  self.library)
        ordered = selection_order(matched, self.selection, self.stats,
                                  self.mass)
        trackers = [TacticTracker(t) for t in ordered]
        self.memory.update({
            "init": True, "matched_ids": [t["tactic_id"] for t in ordered],
            "trackers": trackers, "active": None,
            "start_turn": obs.get("turn_count"),
            "hand_init": list(hand_codes)})
        return trackers

    def _advance(self, tracker, prompt_name, views, obs, sp):
        """Match the tracker's next op; return candidate dict or None."""
        cand = PM.choose_candidates(tracker.ops, tracker.pending,
                                    prompt_name, views, "T1")
        kind = cand.get("kind")
        if kind == "op":
            return {"view_index": cand["choices"][0][0], "kind": "op",
                    "op_id": cand["op_id"], "tactic_id": tracker.tactic_id,
                    "reason": "plan_op"}
        if kind == "auto":
            return {"view_index": cand["choice"], "kind": "auto",
                    "op_id": None, "tactic_id": tracker.tactic_id,
                    "reason": cand.get("reason", "plan_auto")}
        return None

    def choose(self, obs, sp, views, orig, history):
        """Return {'index': original legal index, 'kind', 'tactic_id', ...}."""
        if not views:
            return None
        viewer = self.viewer
        hand_codes = [int(c.get("code")) for c in
                      ((obs.get("zones") or {}).get(str(viewer), {})
                       .get("hand") or []) if c.get("code")]
        if (not self.memory.get("init") or
                (self.memory.get("decisions", 0) == 0 and
                 len(hand_codes) > len(self.memory.get("hand_init") or []))):
            deck = self._deck_info
            self._init(obs, hand_codes, deck[0], deck[1])
        prompt_name = sp.get("name") or ""
        trackers = self.memory["trackers"]
        alive_before = [t for t in trackers if not t.dead and not t.done]
        chosen = None
        active = self.memory.get("active")
        active_t = next((t for t in trackers if t.tactic_id == active), None)
        order = ([active_t] if active_t and not active_t.dead
                 and not active_t.done else []) + \
            [t for t in alive_before if t is not active_t]
        for ti, tracker in enumerate(order):
            if tracker.dead or tracker.done:
                continue
            if len(views) == 1:
                cand = PM.choose_candidates(tracker.ops, tracker.pending,
                                            prompt_name, views, "T1")
                chosen = {"view_index": 0,
                          "kind": "op" if cand.get("kind") == "op"
                          else "auto",
                          "op_id": (cand.get("op_id")
                                    if cand.get("kind") == "op" else None),
                          "tactic_id": tracker.tactic_id,
                          "reason": "single_legal", "tracker": tracker}
                break
            cand = self._advance(tracker, prompt_name, views, obs, sp)
            if cand is not None:
                cand["tracker"] = tracker
                chosen = cand
                break
            # plan does not match this prompt: mark dead and switch online
            if not tracker.pending:
                tracker.done = True
            else:
                tracker.dead = True
                tracker.mismatch_prompt = prompt_name
                if any(not t.dead and not t.done for t in trackers):
                    self.memory["switches"] += 1
        if chosen is None:
            try:
                ordered = O.order_choices(sp, views, obs, viewer, None)
            except Exception:
                ordered = list(views)
            counts = self.memory.setdefault("fallback_counts", {})
            recent = self.memory.setdefault("fallback_recent", [])

            def _fb_key(v):
                return (prompt_name, str(v.get("label")))

            blocked = set()
            nrec = len(recent)
            for period in (1, 2, 3, 4):
                if nrec >= 2 * period and \
                        recent[-period:] == recent[-2 * period:-period]:
                    blocked.update(recent[-period:])
                    break
            pick = None
            for v in ordered:
                k = _fb_key(v)
                if k in blocked or counts.get(k, 0) >= 4:
                    continue
                pick = v
                break
            if pick is None:
                for lab in ("to_ep", "to_bp", "no_chain", "finish"):
                    cand = next((v for v in views
                                 if str(v.get("label", "")).split(":")[0]
                                 == lab), None)
                    if cand is not None:
                        pick = cand
                        break
            if pick is None:
                pick = ordered[0] if ordered else views[0]
            key = _fb_key(pick)
            counts[key] = counts.get(key, 0) + 1
            recent.append(key)
            if len(recent) > 32:
                del recent[:-32]
            vi = next((i for i, v in enumerate(views) if v is pick), 0)
            chosen = {"view_index": vi, "kind": "fallback", "op_id": None,
                      "tactic_id": None, "reason": "public_ordering"}
            self.memory["fallback_actions"] += 1
        tracker = chosen.get("tracker")
        if tracker is not None:
            if chosen["kind"] == "op" and chosen.get("op_id") is not None:
                tracker.pending = PM.remove_op(tracker.pending,
                                               chosen["op_id"])
            tracker.plan_actions += 1
            self.memory["active"] = tracker.tactic_id
            self.memory["plan_actions"] += 1
        vi = int(chosen["view_index"])
        orig_idx = orig[vi] if orig is not None else vi
        self.memory["decisions"] = self.memory.get("decisions", 0) + 1
        out = {"index": orig_idx, "view_index": vi,
               "kind": chosen["kind"], "tactic_id": chosen["tactic_id"],
               "reason": chosen["reason"],
               "switches": self.memory["switches"],
               "matched_tactics": list(self.memory["matched_ids"])}
        return out

    def set_deck(self, deck_counts, extra_counts):
        self._deck_info = (deck_counts, extra_counts)


def choose_action(observation, legal_actions, own_deck, tactic_library,
                  action_history, search_budget=0, policy_seed=0, *,
                  memory=None, original_map=None, selection="coverage",
                  tactic_stats=None, tactic_mass=None, viewer=1):
    """Public-info decision interface.

    observation: strict public observation dict plus optional 'prompt'
                 (the masked prompt returned by sanitize_prompt_legal).
    legal_actions: masked legal choice views (same order as original legal).
    own_deck: {'main': {code: count}, 'extra': {code: count}}.
    tactic_library: normalised tactics carrying clauses and parametric ops.
    action_history: executed public action entries so far.
    search_budget: reserved; deterministic policy performs no simulations.
    policy_seed: only used for deterministic tie-breaking (reserved).
    memory: mutable per-run state dict; required for multi-step plan tracking.
    Returns {'index', 'kind', 'tactic_id', ...}; 'index' indexes original legal.
    """
    if not legal_actions:
        return None
    memory = memory if memory is not None else {}
    policy = memory.get("policy")
    if policy is None:
        policy = PublicPolicy(tactic_library, selection=selection,
                              tactic_stats=tactic_stats,
                              tactic_mass=tactic_mass,
                              policy_seed=policy_seed, viewer=viewer)
        policy.set_deck(own_deck.get("main") or {}, own_deck.get("extra") or {})
        memory["policy"] = policy
    sp = observation.get("prompt") or {"name": "", "cards": []}
    orig = original_map if original_map is not None else list(
        range(len(legal_actions)))
    res = policy.choose(observation, sp, legal_actions, orig, action_history)
    if res is not None and memory is not None:
        memory["last"] = res
    return res


def _route_entries(executed):
    return list(executed)


def run_public_policy(spec, prefix=(), viewer=1, library=None,
                      selection="coverage", tactic_stats=None,
                      tactic_mass=None, policy_seed=0, corpus=None,
                      max_steps=700, opp_policy=None, record_trace=True,
                      verify=True, policy=None):
    """Execute one turn with the leak-free public policy on the real engine."""
    corpus = corpus or F.shared_corpus_instance()
    from ..r16 import decks
    lib = list(library or [])
    if policy is None:
        dc, ec = _deck_counts_for_spec(spec)
        policy = PublicPolicy(lib, selection=selection,
                              tactic_stats=tactic_stats,
                              tactic_mass=tactic_mass,
                              policy_seed=policy_seed, viewer=viewer)
        policy.set_deck(dc, ec)
    r = ArenaRunner(spec, mode="v2", corpus=corpus, extended=True,
                    prefix=prefix, stop_gc=True)
    executed, trace, history = [], [], []
    status = "PROMPT_LIMIT"
    t0 = time.perf_counter()
    try:
        start_t, start_p = (r.state.get("turn_count"),
                            r.state.get("turn_player"))
        for step in range(max_steps):
            win = r.win_info()
            if win:
                status = ("WIN_SELF" if win.get("winner") == viewer
                          else "WIN_OPP")
                break
            if r.ev.get("kind") == "end":
                status = "ENGINE_END"
                break
            if (r.state.get("turn_count") != start_t or
                    r.state.get("turn_player") != start_p):
                status = "TURN_CHANGED"
                break
            p = r.prompt()
            legal, meta = r.legal(p)
            if meta.get("blocked") or not legal:
                status = "UNSUPPORTED" if meta.get("blocked") else "NO_LEGAL"
                break
            if p.get("player") != viewer:
                ch = (opp_policy(r, p, legal) if opp_policy else None)
                if ch is None:
                    ch = policy_decline(r, p, legal) or legal[0]
                entry, retry = _do(r, ch, p)
                if retry:
                    status = "RETRY"
                    break
                executed.append(entry)
                history.append({"pt": p.get("name"),
                                "label": ch.get("label"),
                                "player": p.get("player")})
                continue
            obs = F.public_observation_strict(r.snapshot2(), viewer)
            sp, views, orig = F.sanitize_prompt_legal(p, legal, viewer)
            obs2 = dict(obs)
            obs2["prompt"] = sp
            res = policy.choose(obs, sp, views, orig, history)
            if res is None:
                status = "NO_CHOICE"
                break
            vi = int(res["view_index"])
            ch = legal[orig[vi]]
            entry, retry = _do(r, ch, p)
            if retry:
                status = "RETRY"
                break
            executed.append(entry)
            history.append({"pt": p.get("name"), "label": ch.get("label"),
                            "masked": views[vi].get("label"),
                            "player": viewer, "kind": res.get("kind"),
                            "tactic_id": res.get("tactic_id")})
            if record_trace:
                trace.append({"step": step, "pt": p.get("name"),
                              "label": ch.get("label"),
                              "masked": views[vi].get("label"),
                              "player": viewer, "kind": res.get("kind"),
                              "tactic_id": res.get("tactic_id"),
                              "reason": res.get("reason"),
                              "switches": res.get("switches")})
            if r.win_info():
                win = r.win_info()
                status = ("WIN_SELF" if win.get("winner") == viewer
                          else "WIN_OPP")
                break
    except Exception as exc:
        status = "ERROR"
        trace.append({"error": f"{type(exc).__name__}: {exc}"})
    finally:
        win = r.win_info()
        route = list(prefix) + executed
        final_state = dict(r.state)
        r.close()
    out = {
        "status": status, "win": bool(status == "WIN_SELF"),
        "win_info": win, "actions": len(executed), "route": route,
        "route_len": len(route), "trace": trace,
        "matched_tactics": list(policy.memory.get("matched_ids") or []),
        "switches": policy.memory.get("switches", 0),
        "plan_actions": policy.memory.get("plan_actions", 0),
        "fallback_actions": policy.memory.get("fallback_actions", 0),
        "active_tactic": policy.memory.get("active"),
        "final_state": final_state,
        "elapsed_sec": round(time.perf_counter() - t0, 3),
    }
    if verify and out["win"]:
        try:
            from ..r16.verify_route import verify_route
            chk = verify_route(spec, route, viewer, corpus=corpus)
            w = chk.get("win") or {}
            out["verified_ok"] = bool(chk.get("ok") and
                                      w.get("status") == "WIN_SELF")
            out["final_lp"] = (chk.get("final") or {}).get("lp")
        except Exception as exc:
            out["verified_ok"] = False
            out["verify_error"] = f"{type(exc).__name__}: {exc}"
    else:
        out["verified_ok"] = False
    return out


def _deck_counts_for_spec(spec):
    c = Counter(int(x) for x in (spec.get("deck") or []))
    e = Counter(int(x) for x in (spec.get("extra") or []))
    return c, e
