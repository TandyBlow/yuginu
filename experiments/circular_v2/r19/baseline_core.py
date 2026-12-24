"""P0 natural random-opening baseline: per-sample A/B/C evaluation."""
import copy
import hashlib
import random
import time

from ..r16 import decks
from ..r16.turns import prefix_to_turn
from ..r17.backend import shared_corpus_instance
from ..r18.search_runner import run_search
from . import fairness as F
from . import paths

BASE_DECKS = {
    "A_user_zhanji": ("user_zhanji", "user_yaosheng"),
    "B_user_yaosheng": ("user_yaosheng", "user_zhanji"),
    "C_r10_expanded": ("r10_expanded", "user_zhanji"),
    "D_r11_candidate": ("r11_candidate", "user_yaosheng"),
}


def canonical_label(label):
    parts = label.split(":")
    if parts and parts[0] == "select" and len(parts) == 4 and parts[3].isdigit():
        parts[-1] = "*"
    return ":".join(parts)


def first_own_action(route, viewer=1):
    for e in route or []:
        if e.get("player") == viewer:
            return {"pt": e.get("pt"), "label": e.get("label"),
                    "canon": canonical_label(e.get("label", ""))}
    return None


def swap_unseen_trials(spec, trial_seeds=(11, 23, 37, 53)):
    """Deck variants swapping pairs in unseen tail (indices >= 6)."""
    n = len(spec["deck"])
    tail = list(range(6, n))
    out = []
    for ts in trial_seeds:
        rng = random.Random(ts)
        i, j = rng.sample(tail, 2)
        if spec["deck"][i] == spec["deck"][j]:
            for k in tail:
                if spec["deck"][k] != spec["deck"][i]:
                    j = k
                    break
        s2 = copy.deepcopy(spec)
        s2["deck"][i], s2["deck"][j] = s2["deck"][j], s2["deck"][i]
        out.append(((i, j), s2))
    return out


def deterministic_route(spec, route, viewer=1, corpus=None):
    corpus = corpus or shared_corpus_instance()
    base = F.semantic_replay(spec, route, viewer, corpus=corpus)
    if not base.get("ok"):
        return {"deterministic": False, "base_ok": False,
                "base": base, "trials": []}
    if base.get("random_events", 0) > 0:
        return {"deterministic": False, "base_ok": True,
                "random_events": base["random_events"], "trials": []}
    trials = []
    for pair, s2 in swap_unseen_trials(spec):
        rr = F.semantic_replay(s2, route, viewer, corpus=corpus)
        trials.append({
            "swap": list(pair), "ok": bool(rr.get("ok")),
            "random_events": rr.get("random_events"),
            "reason": rr.get("reason"),
            "diverged_at": rr.get("diverged_at")})
    ok = all(t["ok"] and not (t.get("random_events") or 0) for t in trials)
    return {"deterministic": ok, "base_ok": True, "trials": trials}


def belief_root_policy(spec, prefix, viewer=1, budget=80, time_limit=10.0,
                       samples=2, seed=1, corpus=None):
    """Public-info online policy: root action by sampled-future voting."""
    corpus = corpus or shared_corpus_instance()
    tail = list(spec["deck"][6:])
    votes, sample_recs = {}, []
    for k in range(samples):
        rest = list(tail)
        random.Random(seed * 1000 + k).shuffle(rest)
        s_s = copy.deepcopy(spec)
        s_s["deck"] = list(spec["deck"][:6]) + rest
        rec = run_search(s_s, prefix=prefix, player=viewer, algo="H1",
                         budget=budget, time_limit=time_limit,
                         information_mode="public_info", verify=False,
                         corpus=corpus)
        fa = first_own_action(rec.get("route"), viewer) if rec.get("found") else None
        sample_recs.append({"sample": k, "status": rec.get("status"),
                            "first": fa})
        if fa:
            key = (fa["pt"], fa["canon"])
            votes[key] = votes.get(key, 0) + 1
    if not votes:
        return {"status": "NO_VOTE", "win": None, "votes": {},
                "samples": sample_recs}
    best_key = max(votes.items(), key=lambda kv: (kv[1], -list(votes).index(kv[0])))[0]
    votes_json = {f"{k[0]}::{k[1]}": v for k, v in votes.items()}
    # Execute chosen first action on the real state, then greedy public policy.
    runner = F.ArenaRunner(spec, mode="v2", corpus=corpus, extended=True,
                           prefix=prefix, stop_gc=True)
    try:
        p = runner.prompt()
        legal, meta = runner.legal(p)
        if meta.get("blocked") or not legal:
            return {"status": "UNSUPPORTED", "win": None, "votes": votes_json,
                    "samples": sample_recs}
        pick = next((c for c in legal
                     if p["name"] == best_key[0] and
                     canonical_label(c["label"]) == best_key[1]), None)
        if pick is None:
            return {"status": "ACTION_MISSING", "win": None,
                    "votes": votes_json, "samples": sample_recs}
        entry, retry = F._do(runner, pick, p)
    finally:
        runner.close()
    if retry:
        return {"status": "RETRY", "win": None, "votes": votes_json,
                "samples": sample_recs}
    rest = F.run_public_online_policy(spec, prefix=prefix + [entry],
                                      viewer=viewer, corpus=corpus)
    return {"status": rest["status"], "win": rest["win"],
            "votes": votes_json, "chosen": list(best_key),
            "samples": sample_recs, "actions_after": rest["actions"]}


def run_sample(task):
    """One random opening: modes A (existence), B0/B1 (online), C (deterministic)."""
    deck_key, seed, budget, time_limit = (
        task["deck_key"], task["seed"], task["budget"], task["time_limit"])
    self_key, opp_key = BASE_DECKS[deck_key]
    self_deck, opp_deck = paths.DECKS[self_key], paths.DECKS[opp_key]
    corpus = shared_corpus_instance()
    spec, meta = decks.build_initial_state(
        self_deck, opp_deck, seed=seed, self_player=1)
    adv = prefix_to_turn(spec, player=1, corpus=corpus)
    prefix = adv["prefix"]
    t0 = time.perf_counter()
    rec = run_search(spec, prefix=prefix, player=1, algo="H1",
                     budget=budget, time_limit=time_limit,
                     information_mode="public_info", verify=True, corpus=corpus)
    search_sec = round(time.perf_counter() - t0, 3)
    route = rec.get("route") or []
    t1 = time.perf_counter()
    pol0 = F.run_public_online_policy(spec, prefix, 1, corpus=corpus)
    pol0_sec = round(time.perf_counter() - t1, 3)
    t2 = time.perf_counter()
    pol1 = belief_root_policy(spec, prefix, 1, budget=budget,
                              time_limit=time_limit, samples=2, seed=seed,
                              corpus=corpus)
    pol1_sec = round(time.perf_counter() - t2, 3)
    t3 = time.perf_counter()
    det = (deterministic_route(spec, route, 1, corpus=corpus)
           if rec.get("found") else {"deterministic": False, "base_ok": False,
                                     "trials": []})
    det_sec = round(time.perf_counter() - t3, 3)
    st = rec.get("stats") or {}
    cond = rec.get("conditions") or {}
    replay = rec.get("independent_replay") or {}
    return {
        "deck_key": deck_key, "seed": seed,
        "self_deck": self_deck, "opp_deck": opp_deck,
        "opponent_policy": "decline",
        "opening_hand": list(meta["expected_self_opening"]) +
                        [meta["expected_next_draw_self"]],
        "search": {
            "status": rec.get("status"), "found": bool(rec.get("found")),
            "replay_ok": bool(replay.get("ok")),
            "replay_win": replay.get("win"),
            "route_len": len(route),
            "first_own_action": first_own_action(route, 1),
            "expansions": st.get("decision_expansions"),
            "engine_steps": st.get("engine_steps"),
            "elapsed_sec": search_sec,
            "budget_exhausted": cond.get("budget_exhausted"),
            "time_exhausted": cond.get("time_exhausted"),
            "unsupported": cond.get("unsupported"),
            "error": cond.get("error"),
        },
        "policy_greedy": {"status": pol0["status"], "win": pol0["win"],
                          "actions": pol0["actions"],
                          "elapsed_sec": pol0_sec},
        "policy_belief_root": {"status": pol1["status"], "win": pol1["win"],
                               "chosen": pol1.get("chosen"),
                               "votes": pol1.get("votes"),
                               "elapsed_sec": pol1_sec},
        "deterministic": {
            "route_is_deterministic": bool(det.get("deterministic")),
            "base_ok": det.get("base_ok"),
            "trials": det.get("trials"),
            "elapsed_sec": det_sec},
        "elapsed_sec": round(time.perf_counter() - t0, 3),
    }


def classify(rec):
    s = rec["search"]
    if s["found"] and s["replay_ok"] and (s["replay_win"] or {}).get("status") == "WIN_SELF":
        return "win_confirmed"
    if s["status"] == "PROVEN_NO_LETHAL":
        return "proven_no_win"
    if s["status"] == "REPLAY_MISMATCH":
        return "replay_mismatch"
    if s["status"] == "PROTOCOL_UNSUPPORTED":
        return "protocol_unsupported"
    if s["status"] == "ENGINE_ERROR":
        return "engine_error"
    if s["status"] == "BUDGET_EXHAUSTED":
        return "budget_exhausted"
    return "other_unknown"
