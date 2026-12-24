"""P0 fairness audit: hidden-surface checks and lockstep tests."""
import argparse
import copy
import json
import multiprocessing as mp
import time

from ..r16 import decks
from ..r16.turns import prefix_to_turn
from ..r17.backend import shared_corpus_instance
from ..r18 import info as I
from ..r18.search_runner import run_search
from . import fairness as F
from . import paths


def _snap():
    return {
        "turn_player": 1, "turn_count": 2, "phase": 1,
        "lp": [8000, 8000], "deck_counts": [34, 34],
        "zones": {
            "0": {"hand": [{"code": 111, "sequence": 0, "position": 10}],
                  "mzone": [{"code": 222, "sequence": 2, "position": 9}],
                  "szone": [{"code": 333, "sequence": 2, "position": 10}],
                  "grave": [], "removed": [],
                  "extra": [{"code": 444, "sequence": 0, "position": 8}]},
            "1": {"hand": [{"code": 555, "sequence": 0, "position": 10}],
                  "mzone": [], "szone": [], "grave": [], "removed": [],
                  "extra": [{"code": 666, "sequence": 0, "position": 8}]},
        },
        "deck_order": [[], []],
        "normal_summon_activity": [0, 0], "activity": {},
        "restrictions": {}, "chain": [], "atkdef": {"0": [], "1": []},
        "dyn_effects": {}, "player_effects": {}, "flags": {},
        "blocked_effects": {},
    }


def hidden_surface_audit():
    s = _snap()
    pub = I.public_observation(s, 1)
    strict = F.public_observation_strict(s, 1)
    checks = {
        "opponent_hand_code_visible": any(
            c.get("code") for c in pub["zones"]["0"]["hand"]),
        "opponent_extra_code_visible": any(
            c.get("code") for c in pub["zones"]["0"]["extra"]),
        "opponent_faceup_mzone_code_visible": any(
            c.get("code") for c in pub["zones"]["0"]["mzone"]),
        "opponent_facedown_szone_code_visible_r18": any(
            c.get("code") for c in pub["zones"]["0"]["szone"]),
        "opponent_facedown_szone_code_visible_strict": any(
            c.get("code") for c in strict["zones"]["0"]["szone"]),
        "own_hand_code_visible": any(
            c.get("code") for c in pub["zones"]["1"]["hand"]),
        "own_extra_code_visible": any(
            c.get("code") for c in pub["zones"]["1"]["extra"]),
    }
    # prompt payload / legal sequence exposure check
    prompt = {"name": "SELECT_CARD", "cards": [
        {"code": 27182739, "info": {"player": 1, "location": 1, "sequence": 0}},
        {"code": 17946349, "info": {"player": 1, "location": 1, "sequence": 1}},
    ]}
    legal = [{"label": "select:c27182739@p1:1:0",
              "cards": [{"code": 27182739}]},
             {"label": "select:c17946349@p1:1:1",
              "cards": [{"code": 17946349}]}]
    sp, views, orig = F.sanitize_prompt_legal(prompt, legal, 1)
    checks["own_deck_sequence_in_legal_r18"] = [c["label"] for c in legal]
    checks["own_deck_sequence_after_mask"] = [c["label"] for c in views]
    checks["own_deck_code_kept_after_mask"] = [
        c["label"] for c in views]
    hidden_prompt = {"name": "SELECT_CARD", "cards": [
        {"code": 777, "info": {"player": 0, "location": 2, "sequence": 0}}]}
    hidden_legal = [{"label": "select:c777@p0:2:0", "cards": [{"code": 777}]}]
    _, hv, _ = F.sanitize_prompt_legal(hidden_prompt, hidden_legal, 1)
    checks["opponent_hidden_code_after_mask"] = hv[0]["label"]
    checks["verdict"] = (
        "R18 public_observation masks opponent hand/extra and deck_order, "
        "but keeps opponent face-down field card codes and exposes own-deck "
        "prompt enumeration sequences to ordering; public ordering is not "
        "given a masked legal/prompt view. Strict view masks face-down field "
        "codes and enumeration positions.")
    return checks


def _prep(case, corpus):
    self_deck, opp_deck = paths.R18_GROUPS[case["group"]]
    spec, meta = decks.build_initial_state(
        self_deck, opp_deck, seed=case["seed"], self_player=1)
    adv = prefix_to_turn(spec, player=1, corpus=corpus)
    return spec, meta, adv["prefix"]


def _first_own(route, viewer=1):
    for e in route or []:
        if e.get("player") == viewer:
            parts = e.get("label", "").split(":")
            if parts and parts[0] == "select" and len(parts) == 4:
                parts[-1] = "*"
            return (e.get("pt"), ":".join(parts))
    return None


def lockstep_case(case, budget=120, time_limit=15.0):
    corpus = shared_corpus_instance()
    spec, meta, prefix = _prep(case, corpus)
    # pick deep unseen swaps (after opening 5 + turn draw 6)
    swaps = []
    for i, j in ((6, 25), (10, 35), (15, 39)):
        if i < len(spec["deck"]) and spec["deck"][i] != spec["deck"][j]:
            swaps.append((i, j))
    out = {"case_id": case["case_id"], "split": case["split"],
           "swaps": []}
    for i, j in swaps:
        s2 = F.swap_unseen_spec(spec, i, j)
        try:
            r1 = F.ArenaRunner(spec, mode="v2", corpus=corpus, extended=True,
                               prefix=prefix, stop_gc=True)
            p1 = F.public_digest_strict(
                F.public_observation_strict(r1.snapshot2(), 1))
            r1.close()
            r2 = F.ArenaRunner(s2, mode="v2", corpus=corpus, extended=True,
                               prefix=prefix, stop_gc=True)
            p2 = F.public_digest_strict(
                F.public_observation_strict(r2.snapshot2(), 1))
            r2.close()
        except Exception as exc:
            out["swaps"].append({"swap": [i, j], "error":
                                 f"{type(exc).__name__}: {exc}"})
            continue
        rec1 = run_search(spec, prefix=prefix, player=1, algo="H1",
                          budget=budget, time_limit=time_limit,
                          information_mode="public_info", verify=True,
                          corpus=corpus)
        rec2 = run_search(s2, prefix=prefix, player=1, algo="H1",
                          budget=budget, time_limit=time_limit,
                          information_mode="public_info", verify=True,
                          corpus=corpus)
        pol1 = F.run_public_online_policy(spec, prefix, 1, corpus=corpus)
        pol2 = F.run_public_online_policy(s2, prefix, 1, corpus=corpus)
        out["swaps"].append({
            "swap": [i, j], "public_equal": p1 == p2,
            "search_status": [rec1["status"], rec2["status"]],
            "search_first": [_first_own(rec1.get("route")),
                             _first_own(rec2.get("route"))],
            "search_choice_changed": (
                _first_own(rec1.get("route")) != _first_own(rec2.get("route"))
                and rec1["status"] == "FOUND_LETHAL"
                and rec2["status"] == "FOUND_LETHAL"),
            "policy_status": [pol1["status"], pol2["status"]],
            "policy_choice_changed": (
                (pol1["trace"][0]["label"] if pol1["trace"] else None) !=
                (pol2["trace"][0]["label"] if pol2["trace"] else None)),
            "policy_actions": [pol1["actions"], pol2["actions"]],
        })
    return out


def lockstep_opp_hand(case):
    corpus = shared_corpus_instance()
    self_deck, opp_deck = paths.R18_GROUPS[case["group"]]
    spec, meta = decks.build_initial_state(
        self_deck, opp_deck, seed=case["seed"], self_player=1)
    s2 = F.swap_opp_hand_spec(spec, 0, 4)
    adv1 = prefix_to_turn(spec, player=1, corpus=corpus)
    adv2 = prefix_to_turn(s2, player=1, corpus=corpus)
    try:
        r1 = F.ArenaRunner(spec, mode="v2", corpus=corpus, extended=True,
                           prefix=adv1["prefix"], stop_gc=True)
        p1 = F.public_digest_strict(
            F.public_observation_strict(r1.snapshot2(), 1))
        r1.close()
        r2 = F.ArenaRunner(s2, mode="v2", corpus=corpus, extended=True,
                           prefix=adv2["prefix"], stop_gc=True)
        p2 = F.public_digest_strict(
            F.public_observation_strict(r2.snapshot2(), 1))
        r2.close()
        pub_equal = p1 == p2
    except Exception as exc:
        return {"case_id": case["case_id"], "error": f"{type(exc).__name__}: {exc}"}
    pol1 = F.run_public_online_policy(spec, adv1["prefix"], 1, corpus=corpus)
    pol2 = F.run_public_online_policy(s2, adv2["prefix"], 1, corpus=corpus)
    return {
        "case_id": case["case_id"], "public_equal": pub_equal,
        "prefix_len": [len(adv1["prefix"]), len(adv2["prefix"])],
        "policy_status": [pol1["status"], pol2["status"]],
        "policy_first": [
            (pol1["trace"][0]["label"] if pol1["trace"] else None),
            (pol2["trace"][0]["label"] if pol2["trace"] else None)],
        "policy_choice_changed": (
            (pol1["trace"][0]["label"] if pol1["trace"] else None) !=
            (pol2["trace"][0]["label"] if pol2["trace"] else None)),
    }


def _worker_lockstep(args):
    case, budget, tl = args
    return lockstep_case(case, budget=budget, time_limit=tl)


def run_lockstep(workers=8, budget=120, time_limit=15.0,
                 max_cases=None, cases=None):
    cases = cases or paths.read_json(paths.R18_OUT / "testset_queries.json")["cases"]
    if max_cases:
        cases = cases[:max_cases]
    t0 = time.perf_counter()
    surface = hidden_surface_audit()
    args = [(c, budget, time_limit) for c in cases]
    if workers <= 1:
        ls = [lockstep_case(c, budget, time_limit) for c in cases]
    else:
        ctx = mp.get_context("spawn")
        with ctx.Pool(processes=workers) as pool:
            ls = list(pool.imap_unordered(_worker_lockstep, args, chunksize=1))
    opp = []
    for c in cases[:min(len(cases), 8)]:
        try:
            opp.append(lockstep_opp_hand(c))
        except Exception as exc:
            opp.append({"case_id": c["case_id"],
                        "error": f"{type(exc).__name__}: {exc}"})
    n_pairs = sum(len(x.get("swaps", [])) for x in ls)
    n_search_change = sum(1 for x in ls for s in x.get("swaps", [])
                          if s.get("search_choice_changed"))
    n_policy_change = sum(1 for x in ls for s in x.get("swaps", [])
                          if s.get("policy_choice_changed"))
    out = {"surface": surface, "lockstep_future_order": ls,
           "lockstep_opponent_hand": opp,
           "summary": {
               "cases": len(cases), "swap_pairs": n_pairs,
               "search_choice_changed": n_search_change,
               "policy_choice_changed": n_policy_change,
               "public_digest_equal_pairs": sum(
                   1 for x in ls for s in x.get("swaps", [])
                   if s.get("public_equal")),
               "opp_hand_policy_choice_changed": sum(
                   1 for x in opp if x.get("policy_choice_changed")),
           },
           "elapsed_sec": round(time.perf_counter() - t0, 2)}
    paths.write_json(paths.OUT / "fairness_lockstep.json", out)
    return out


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--workers", type=int, default=8)
    p.add_argument("--budget", type=int, default=120)
    p.add_argument("--time-limit", type=float, default=15.0)
    p.add_argument("--max-cases", type=int)
    a = p.parse_args(argv)
    out = run_lockstep(workers=a.workers, budget=a.budget,
                       time_limit=a.time_limit, max_cases=a.max_cases)
    print(json.dumps(out["summary"], ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
