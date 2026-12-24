"""Limited real-engine interference validation for R20."""
import copy
import json
import multiprocessing as mp
import time

from ..r16 import decks
from ..r16.turns import prefix_to_turn
from ..r17.backend import shared_corpus_instance
from ..r18.search_runner import run_search
from ..r19 import validate_r18_core as V
from . import audit_common as AC
from . import interference_plan_runner as IP
from . import interference_runner as IR
from . import paths

TACTIC_ID = "T_c337582ddf8d12bd"
SCENARIOS = [
    ("ash_blossom", 14558127),
    ("infinite_impermanence", 10045474),
    ("effect_veiler", 97268402),
    ("ghost_belle_grave", 73642296),
    ("solemn_judgment_negate_summon", 41420027),
    ("raigeki_destruction", 12580477),
    ("called_by_grave_banish", 24224830),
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
    out = {k: v for k, v in res.items() if k != "deepest_prefix"}
    if "deepest_prefix" in res:
        out["deepest_prefix_len"] = len(res["deepest_prefix"])
    return out


def _full_search(spec, root, corpus):
    t0 = time.perf_counter()
    sr = run_search(spec, prefix=root, player=1, algo="H1", budget=400,
                    time_limit=5.0, information_mode="public_info",
                    verify=True, corpus=corpus)
    rep = sr.get("independent_replay") or {}
    win = bool(sr.get("found") and rep.get("ok") and
               (rep.get("win") or {}).get("status") == "WIN_SELF")
    return {"method": "full_search", "win": win, "verified_ok": win,
            "status": sr.get("status"),
            "route_len": len(sr.get("route") or []),
            "expansions": (sr.get("stats") or {}).get("decision_expansions"),
            "elapsed_sec": round(time.perf_counter() - t0, 3)}


def _scenario_task(task):
    AC.init_worker()
    corpus = shared_corpus_instance()
    cases = {c["case_id"]: c for c in V.load_cases()}
    tactic = next(t for t in AC.state()["tactics"]
                  if t["tactic_id"] == TACTIC_ID)
    case = cases[tactic["case_id"]]
    spec, _meta, root = V.prepare(case, corpus)
    plan = AC.state()["plans"][TACTIC_ID]
    route = (tactic.get("plan") or {}).get("route") or []
    card, label = task["card"], task["label"]
    injected = _inject(spec, card)
    root_inj = prefix_to_turn(injected, player=1,
                              corpus=corpus).get("prefix") or []
    fixed = IR.run_fixed_ops_interference(injected, root_inj, plan, card,
                                          viewer=1, corpus=corpus)
    param = IP.run_plan_interference(injected, root_inj, plan, card,
                                     viewer=1, corpus=corpus,
                                     repair_budget=0)
    par_rep = IP.run_plan_interference(injected, root_inj, plan, card,
                                       viewer=1, corpus=corpus,
                                       repair_budget=400, repair_time=5.0)
    full = _full_search(injected, root_inj, corpus)
    return {
        "scenario": label, "card": card, "card_name": decks.card_name(card),
        "case_id": tactic["case_id"],
        "fixed_route": _strip(fixed),
        "parametric": _strip(param),
        "parametric_repair": _strip(par_rep),
        "full_search": full,
    }


def run_interference(workers=7, baseline=True):
    t0 = time.perf_counter()
    AC.init_worker()
    corpus = shared_corpus_instance()
    tactic = next(t for t in AC.state()["tactics"]
                  if t["tactic_id"] == TACTIC_ID)
    cases = {c["case_id"]: c for c in V.load_cases()}
    case = cases[tactic["case_id"]]
    spec, _meta, root = V.prepare(case, corpus)
    plan = AC.state()["plans"][TACTIC_ID]
    route = (tactic.get("plan") or {}).get("route") or []
    base = None
    if baseline:
        bf = IR.run_fixed_ops_interference(spec, root, plan, 0, viewer=1,
                                           corpus=corpus)
        bp = IP.run_plan_interference(spec, root, plan, 0, viewer=1,
                                      corpus=corpus, repair_budget=0)
        base = {"fixed_route": _strip(bf), "parametric": _strip(bp),
                "full_search": _full_search(spec, root, corpus)}
    tasks = [{"label": l, "card": c} for l, c in SCENARIOS]
    if workers <= 1:
        res = [_scenario_task(t) for t in tasks]
    else:
        ctx = mp.get_context("spawn")
        with ctx.Pool(processes=workers, initializer=AC.init_worker) as pool:
            res = list(pool.imap_unordered(_scenario_task, tasks, chunksize=1))
    res.sort(key=lambda r: r["scenario"])
    n = len(res)
    triggered = [r for r in res if r["parametric"]["n_activations"] > 0 or
                 r["fixed_route"]["n_activations"] > 0]
    summary = {
        "n_scenarios": n,
        "n_triggered": len(triggered),
        "triggered_scenarios": [r["scenario"] for r in triggered],
        "not_triggered_scenarios": [r["scenario"] for r in res
                                    if r["scenario"] not in
                                    {x["scenario"] for x in triggered}],
        "fixed_route_wins": sum(1 for r in res
                                if r["fixed_route"]["win"]),
        "parametric_wins": sum(1 for r in res if r["parametric"]["win"]),
        "parametric_repair_wins": sum(
            1 for r in res if r["parametric_repair"].get("win") or
            r["parametric_repair"].get("win_via_repair")),
        "repair_only_wins": sum(
            1 for r in res if r["parametric_repair"].get("win_via_repair")),
        "full_search_wins_optimistic": sum(
            1 for r in res if r["full_search"]["win"]),
        "note": ("full search uses H1 400/5s whose opponent policy is decline "
                 "and does not activate injected interference; it is an "
                 "optimistic passive-opponent baseline. Parametric repair "
                 "searches from the post-interference deepest prefix."),
    }
    out = {"tactic_id": TACTIC_ID, "case_id": tactic["case_id"],
           "source_deck": tactic["self_deck"],
           "baseline_no_interference": base,
           "summary": summary, "scenarios": res,
           "elapsed_sec": round(time.perf_counter() - t0, 2)}
    paths.write_json(paths.OUT / "interference_r20.json", out)
    return out
