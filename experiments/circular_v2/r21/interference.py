"""Real, repeatable post-interference replanning (R21)."""
import copy
import json
import multiprocessing as mp
import time

from ..r16 import decks
from ..r16.policy import policy_decline
from ..r16.search_core import _do
from ..r16.turns import prefix_to_turn
from ..r17.backend import shared_corpus_instance
from ..r18.search_runner import run_search
from ..r19 import validate_r18_core as V
from ..r20 import audit_common as AC
from ..r20 import interference_runner as IR
from ..r20 import interference_plan_runner as IP
from ..r20 import plan_runner
from . import library as L
from . import paths
from . import policy as POL

TACTIC_ID = "T_c337582ddf8d12bd"
SCENARIOS = [
    ("ash_blossom", 14558127),
    ("infinite_impermanence", 10045474),
    ("effect_veiler", 97268402),
    ("ghost_belle_grave", 73642296),
    ("called_by_grave_banish", 24224830),
    ("solemn_judgment", 41420027),
]


def _inject(spec, card):
    s2 = copy.deepcopy(spec)
    od = list(s2.get("opp_deck") or [])
    if int(card) in od:
        i = od.index(int(card))
        od[0], od[i] = od[i], od[0]
    elif od:
        od[0] = int(card)
    s2["opp_deck"] = od
    return s2


def _strip(res):
    out = {k: v for k, v in res.items()
           if k not in ("deepest_prefix", "route")}
    if "deepest_prefix" in res:
        out["deepest_prefix_len"] = len(res["deepest_prefix"])
    if "route" in res:
        out["route_len"] = len(res["route"])
    return out


def _full_search(spec, prefix, corpus, budget=1500, time_limit=10.0):
    t0 = time.perf_counter()
    sr = run_search(spec, prefix=prefix, player=1, algo="H1",
                    budget=int(budget), time_limit=float(time_limit),
                    information_mode="public_info", verify=True,
                    corpus=corpus)
    rep = sr.get("independent_replay") or {}
    win = bool(sr.get("found") and rep.get("ok") and
               (rep.get("win") or {}).get("status") == "WIN_SELF")
    return {"method": "post_interference_full_search", "win": win,
            "verified_ok": win, "status": sr.get("status"),
            "prefix_len": len(prefix),
            "route_len": len(sr.get("route") or []),
            "expansions": (sr.get("stats") or {}).get("decision_expansions"),
            "elapsed_sec": round(time.perf_counter() - t0, 3)}


def _opp_interference_policy(card):
    def pick(runner, prompt, legal):
        inter = IR.find_interference(legal, card)
        if inter is not None:
            return inter
        dec = policy_decline(runner, prompt, legal)
        return dec or legal[0]
    return pick


def _scenario_task(task):
    AC.init_worker()
    corpus = shared_corpus_instance()
    lib = L.load_library()
    st = AC.state()
    tactic = next(t for t in st["tactics"] if t["tactic_id"] == TACTIC_ID)
    cases = {c["case_id"]: c for c in V.load_cases()}
    case = cases[tactic["case_id"]]
    spec, _meta, root = V.prepare(case, corpus)
    plan = st["plans"][TACTIC_ID]
    card = int(task["card"])
    inj = _inject(spec, card)
    root_inj = prefix_to_turn(inj, player=1, corpus=corpus).get(
        "prefix") or []
    fixed = IR.run_fixed_ops_interference(inj, root_inj, plan, card,
                                          viewer=1, corpus=corpus)
    param = IP.run_plan_interference(inj, root_inj, plan, card, viewer=1,
                                     corpus=corpus, repair_budget=0)
    triggered = bool(param.get("n_activations", 0) > 0 or
                     fixed.get("n_activations", 0) > 0)
    rec = {
        "scenario": task["label"], "card": card,
        "card_name": decks.card_name(card),
        "case_id": tactic["case_id"], "triggered": triggered,
        "fixed_route": _strip(fixed), "parametric": _strip(param),
    }
    if not triggered:
        rec["note"] = ("interference never legally activated in this window; "
                       "excluded from triggered denominator")
        return rec
    post_prefix = param.get("deepest_prefix") or root_inj
    post_path = paths.ensure(paths.OUT / "interference_prefixes") / \
        f"{task['label']}.json"
    paths.write_json(post_path, {"scenario": task["label"], "card": card,
                                 "prefix": post_prefix})
    rec["post_prefix_len"] = len(post_prefix)
    rec["post_prefix_sha"] = paths.sha_obj(post_prefix)
    rec["post_prefix_file"] = paths.rel(post_path)
    rec["activated_in_parametric"] = param.get("n_activations", 0) > 0
    # B: semantic rematch of the original plan from post-interference state.
    bpr = plan_runner.run_plan(inj, plan, viewer=1, root_prefix=post_prefix,
                               tier="T1", max_nodes=200, time_limit=4.0,
                               corpus=corpus)
    rec["B_semantic_rematch"] = _strip(bpr)
    rec["B_semantic_rematch"]["win"] = bool(bpr.get("ok"))
    # C: local plan repair (plan + small H1 from its deepest prefix).
    cpr = plan_runner.run_plan(inj, plan, viewer=1, root_prefix=post_prefix,
                               tier="T1", max_nodes=200, time_limit=4.0,
                               repair_budget=200, repair_time=3.0,
                               corpus=corpus)
    crep = cpr.get("repair") or {}
    rec["C_local_repair"] = _strip(cpr)
    rec["C_local_repair"]["win"] = bool(cpr.get("ok") or crep.get("win"))
    rec["C_local_repair"]["win_via_repair"] = bool(
        crep.get("win") and cpr.get("status") == "WIN_VIA_REPAIR")
    # D: dynamic tactic switch from post-interference state (public policy).
    dpol = POL.run_public_policy(inj, prefix=post_prefix, viewer=1,
                                 library=lib, selection="coverage",
                                 tactic_stats=L.empirical_stats_from_audit(),
                                 corpus=corpus, max_steps=400,
                                 verify=True)
    rec["D_dynamic_switch"] = {
        "win": bool(dpol["win"]), "status": dpol["status"],
        "verified_ok": bool(dpol.get("verified_ok")),
        "route_len": dpol["route_len"], "switches": dpol["switches"],
        "plan_actions": dpol["plan_actions"],
        "fallback_actions": dpol["fallback_actions"],
        "active_tactic": dpol["active_tactic"],
        "elapsed_sec": dpol["elapsed_sec"]}
    # E: complete search directly from the post-interference state.
    rec["E_full_search_post_state"] = _full_search(
        inj, post_prefix, corpus, budget=1500, time_limit=10.0)
    # F: online public policy from root against the interfering opponent.
    fpol = POL.run_public_policy(
        inj, prefix=root_inj, viewer=1, library=lib, selection="coverage",
        tactic_stats=L.empirical_stats_from_audit(), corpus=corpus,
        max_steps=400, opp_policy=_opp_interference_policy(card),
        verify=True)
    rec["F_online_unknown_interference"] = {
        "win": bool(fpol["win"]), "status": fpol["status"],
        "verified_ok": bool(fpol.get("verified_ok")),
        "route_len": fpol["route_len"], "switches": fpol["switches"],
        "plan_actions": fpol["plan_actions"],
        "fallback_actions": fpol["fallback_actions"],
        "active_tactic": fpol["active_tactic"],
        "elapsed_sec": fpol["elapsed_sec"]}
    return rec


def run_interference(workers=6, scenarios=None):
    t0 = time.perf_counter()
    scen = scenarios or SCENARIOS
    tasks = [{"label": l, "card": c} for l, c in scen]
    if workers <= 1:
        res = [_scenario_task(t) for t in tasks]
    else:
        ctx = mp.get_context("spawn")
        with ctx.Pool(processes=workers, initializer=AC.init_worker) as pool:
            res = list(pool.imap_unordered(_scenario_task, tasks, chunksize=1))
    res.sort(key=lambda r: r["scenario"])
    trig = [r for r in res if r["triggered"]]
    untrig = [r for r in res if not r["triggered"]]

    def wins(key):
        return sum(1 for r in trig if (r.get(key) or {}).get("win"))
    summary = {
        "n_scenarios": len(res), "n_triggered": len(trig),
        "triggered_scenarios": [r["scenario"] for r in trig],
        "not_triggered_scenarios": [r["scenario"] for r in untrig],
        "triggered_denominator": len(trig),
        "A_fixed_route_wins": sum(1 for r in trig
                                  if r["fixed_route"].get("win")),
        "A0_parametric_continuation_wins": sum(
            1 for r in trig if r["parametric"].get("win")),
        "B_semantic_rematch_wins": wins("B_semantic_rematch"),
        "C_local_repair_wins": wins("C_local_repair"),
        "C_win_via_repair": sum(
            1 for r in trig if r["C_local_repair"].get("win_via_repair")),
        "D_dynamic_switch_wins": wins("D_dynamic_switch"),
        "E_full_search_post_state_wins": wins("E_full_search_post_state"),
        "F_online_unknown_interference_wins": wins(
            "F_online_unknown_interference"),
        "note": ("A-D and E all start from the same post-interference "
                 "prefix saved per scenario; E is searched from that state "
                 "with an opponent that declines, not re-created from root."),
    }
    AC.init_worker()
    tactic = next(t for t in AC.state()["tactics"]
                  if t["tactic_id"] == TACTIC_ID)
    out = {"tactic_id": TACTIC_ID, "source_deck": tactic["self_deck"],
           "summary": summary, "scenarios": res,
           "elapsed_sec": round(time.perf_counter() - t0, 2)}
    paths.write_json(paths.OUT / "interference_r21.json", out)
    return out


def main(argv=None):
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--workers", type=int, default=6)
    a = p.parse_args(argv)
    out = run_interference(workers=a.workers)
    print(json.dumps(out["summary"], ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
