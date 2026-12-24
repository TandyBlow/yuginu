"""Unified evaluator W(D,T,pi,O,B) across modes P0-P6 with structured cache."""
import json
import multiprocessing as mp
import time
from collections import Counter
from pathlib import Path

from ..r16 import decks
from ..r16.turns import prefix_to_turn
from ..r16.verify_route import verify_route
from ..r17.backend import shared_corpus_instance
from ..r18.search_runner import run_search
from ..r19 import fairness as F
from ..r20 import plan_runner
from . import library as L
from . import paths
from . import policy as POL

EVAL_VERSION = "r21-eval-v1"
MODES = ("P0_h1", "P1_direct", "P2_plan", "P3_plan_repair",
         "P4_plan_then_h1", "P5_online", "P6_exists")
MODE_DEFAULTS = {
    "P0_h1": {"budget": 400, "time_limit": 5.0},
    "P1_direct": {},
    "P2_plan": {"max_tactics": 3, "max_nodes": 200, "time_limit": 4.0},
    "P3_plan_repair": {"repair_budget": 200, "repair_time": 3.0,
                       "max_nodes": 200, "time_limit": 4.0},
    "P4_plan_then_h1": {"max_tactics": 3, "max_nodes": 200,
                        "time_limit": 4.0, "budget": 400,
                        "h1_time_limit": 5.0},
    "P5_online": {"selection": "coverage", "max_steps": 700},
    "P6_exists": {"budget": 1500, "time_limit": 15.0},
}
MODE_DESCRIPTION = {
    "P0_h1": "R19/R20 baseline H1 search from root (fixed-order existence)",
    "P1_direct": "direct historical route replay (exact prompt-hash match)",
    "P2_plan": "parametric tactic plan execution (T1, no repair)",
    "P3_plan_repair": "parametric plan + H1 local repair from deepest prefix",
    "P4_plan_then_h1": "tactic plan selection then H1 search from root",
    "P5_online": "leak-free public-information online policy with selection",
    "P6_exists": "higher-budget offline fixed-order existence search (H1)",
}

_W_STATE = {}


def _worker_state(library_path, deck_counts, extra_counts):
    key = (str(library_path), paths.sha_file(library_path))
    if key not in _W_STATE:
        _W_STATE[key] = L.load_library(library_path)
    lib = _W_STATE[key]
    mkey = (key, tuple(sorted(deck_counts.items())),
            tuple(sorted(extra_counts.items())))
    if mkey not in _W_STATE:
        _W_STATE[mkey] = L.tactic_masses(lib, deck_counts, extra_counts)
    return lib, _W_STATE[mkey]


def _plan_for(lib, tid):
    t = next((x for x in lib if x["tactic_id"] == tid), None)
    if t is None:
        return None
    return {"plan_id": t["plan_id"], "tactic_id": tid, "ops": t["ops"],
            "variables": [], "milestones": []}


def _h1(spec, root, budget, time_limit, corpus):
    t0 = time.perf_counter()
    rec = run_search(spec, prefix=root, player=1, algo="H1",
                     budget=int(budget), time_limit=float(time_limit),
                     information_mode="public_info", verify=True,
                     corpus=corpus)
    rep = rec.get("independent_replay") or {}
    win = bool(rec.get("found") and rep.get("ok") and
               (rep.get("win") or {}).get("status") == "WIN_SELF")
    return {
        "attempted": True, "win": win, "status": rec.get("status"),
        "found": bool(rec.get("found")),
        "route_len": len(rec.get("route") or []),
        "expansions": (rec.get("stats") or {}).get("decision_expansions"),
        "nodes": (rec.get("stats") or {}).get("decision_nodes"),
        "steps": (rec.get("stats") or {}).get("engine_steps"),
        "elapsed_sec": round(time.perf_counter() - t0, 3),
        "failure_reason": (rec.get("fail_samples") or [None])[-1]
        if not win else None,
    }


def eval_sample(task):
    """Evaluate one (deck, opp, seed, mode) sample; cache by structured key."""
    t0 = time.perf_counter()
    cp = task.get("cache_path")
    if cp and Path(cp).exists():
        try:
            cached = paths.read_json(cp)
            if cached.get("cache_key") == task.get("cache_key"):
                return cached
        except Exception:
            pass
    corpus = shared_corpus_instance()
    mode = task["mode"]
    params = dict(MODE_DEFAULTS.get(mode) or {})
    params.update(task.get("params") or {})
    seed = int(task["seed"])
    spec, meta = decks.build_initial_state(
        task["deck"], task["opp"], seed=seed, self_player=1)
    opening = [int(c) for c in meta["expected_self_opening"]] + \
        [int(meta["expected_next_draw_self"])]
    root_adv = prefix_to_turn(spec, player=1, corpus=corpus)
    root = list(root_adv.get("prefix") or [])
    dc = Counter(int(c) for c in spec["deck"])
    ec = Counter(int(c) for c in spec["extra"])
    rec = {
        "cache_key": task.get("cache_key"), "mode": mode,
        "deck_key": task.get("deck_key"), "profile": task.get("profile"),
        "family": task.get("family"), "seed": seed,
        "deck": paths.rel(task["deck"]), "opp": paths.rel(task["opp"]),
        "opening_hand": opening, "root_prefix_len": len(root),
        "root_status": root_adv.get("status"),
        "root_has_viewer_choice": any(
            e.get("player") == 1 and e.get("label") not in
            ("no_chain", "select:none") for e in root),
    }
    outcome = {"attempted": False}
    try:
        if mode == "P1_direct":
            lib = L.load_library(task["library_path"])
            matched = L.match_tactics(opening, dc, ec, lib)
            matched = POL.selection_order(
                matched, params.get("selection", "first"),
                params.get("tactic_stats"), params.get("tactic_mass"))
            rec["matched_tactics"] = [t["tactic_id"] for t in matched]
            details = []
            any_win = False
            for t in matched[:int(params.get("max_tactics", 3))]:
                route = t.get("route") or []
                r = F.semantic_replay(spec, route, viewer=1, corpus=corpus,
                                      exact=True, flexible_hand=False,
                                      return_prefix=True)
                prefix = r.pop("prefix", []) or []
                ok = False
                if r.get("ok"):
                    chk = verify_route(spec, prefix, 1, corpus=corpus)
                    w = chk.get("win") or {}
                    ok = bool(chk.get("ok") and w.get("status") == "WIN_SELF")
                details.append({"tactic_id": t["tactic_id"],
                                "replay_ok": bool(r.get("ok")),
                                "verified_ok": ok,
                                "diverged_at": r.get("diverged_at"),
                                "reason": r.get("reason")})
                any_win = any_win or ok
            outcome = {"attempted": bool(matched), "win": any_win,
                       "status": "WIN_CONFIRMED" if any_win else "DIRECT_FAIL",
                       "details": details}
        else:
            lib = None
            matched = []
            if params.get("library_path") or task.get("library_path"):
                lp = params.get("library_path") or task["library_path"]
                lib, mass = _worker_state(lp, dc, ec)
                matched = L.match_tactics(opening, dc, ec, lib)
                matched = POL.selection_order(
                    matched, params.get("selection", "coverage"),
                    params.get("tactic_stats"), params.get("tactic_mass") or mass)
                rec["matched_tactics"] = [t["tactic_id"] for t in matched]
                rec["n_matched"] = len(matched)
            if mode == "P0_h1" or mode == "P6_exists":
                outcome = _h1(spec, root, params["budget"],
                              params["time_limit"], corpus)
            elif mode in ("P2_plan", "P3_plan_repair"):
                any_win = False
                per = []
                for t in matched[:int(params.get("max_tactics", 3))]:
                    plan = _plan_for(lib, t["tactic_id"])
                    r = plan_runner.run_plan(
                        spec, plan, viewer=1, root_prefix=root, tier="T1",
                        repair_budget=int(params.get("repair_budget", 0)),
                        repair_time=float(params.get("repair_time", 3.0)),
                        max_nodes=int(params.get("max_nodes", 200)),
                        time_limit=float(params.get("time_limit", 4.0)),
                        corpus=corpus)
                    per.append({
                        "tactic_id": t["tactic_id"], "ok": bool(r.get("ok")),
                        "status": r.get("status"),
                        "route_len": r.get("route_len"),
                        "executed_ops": r.get("executed_ops"),
                        "planned_ops": r.get("planned_ops"),
                        "stats": r.get("stats"),
                        "failure_class": r.get("failure_class"),
                        "repair": r.get("repair"),
                        "elapsed_sec": r.get("elapsed_sec")})
                    if r.get("ok"):
                        any_win = True
                        break
                outcome = {"attempted": bool(matched), "win": any_win,
                           "status": "WIN_CONFIRMED" if any_win else
                           ("NO_MATCH" if not matched else "PLAN_FAIL"),
                           "details": per}
            elif mode == "P4_plan_then_h1":
                any_plan = False
                per = []
                for t in matched[:int(params.get("max_tactics", 3))]:
                    plan = _plan_for(lib, t["tactic_id"])
                    r = plan_runner.run_plan(
                        spec, plan, viewer=1, root_prefix=root, tier="T1",
                        max_nodes=int(params.get("max_nodes", 200)),
                        time_limit=float(params.get("time_limit", 4.0)),
                        corpus=corpus)
                    per.append({"tactic_id": t["tactic_id"],
                                "ok": bool(r.get("ok")),
                                "status": r.get("status")})
                    if r.get("ok"):
                        any_plan = True
                        break
                h1 = None
                if not any_plan:
                    h1 = _h1(spec, root, params["budget"],
                             params["h1_time_limit"], corpus)
                outcome = {"attempted": True,
                           "win": bool(any_plan or (h1 and h1["win"])),
                           "status": "WIN_CONFIRMED" if (any_plan or (h1 and h1["win"]))
                           else (h1 or {}).get("status", "PLAN_FAIL"),
                           "source": "plan" if any_plan else
                           ("h1" if (h1 and h1["win"]) else "none"),
                           "details": per, "h1": h1}
            elif mode == "P5_online":
                sel = params.get("selection", "coverage")
                pol = POL.run_public_policy(
                    spec, prefix=root, viewer=1, library=lib,
                    selection=sel, tactic_stats=params.get("tactic_stats"),
                    tactic_mass=params.get("tactic_mass") or mass,
                    policy_seed=int(params.get("policy_seed", 0)),
                    corpus=corpus,
                    max_steps=int(params.get("max_steps", 700)),
                    verify=True)
                outcome = {"attempted": True, "win": bool(pol["win"]),
                           "verified_ok": bool(pol.get("verified_ok")),
                           "status": pol["status"],
                           "route_len": pol["route_len"],
                           "actions": pol["actions"],
                           "switches": pol["switches"],
                           "plan_actions": pol["plan_actions"],
                           "fallback_actions": pol["fallback_actions"],
                           "active_tactic": pol["active_tactic"],
                           "matched_tactics": pol["matched_tactics"],
                           "final_lp": pol.get("final_lp"),
                           "elapsed_sec": pol["elapsed_sec"]}
            else:
                raise ValueError(f"unknown mode {mode}")
    except Exception as exc:
        outcome = {"attempted": True, "win": False, "status": "ERROR",
                   "error": f"{type(exc).__name__}: {exc}"}
    rec["outcome"] = outcome
    rec["win"] = bool(outcome.get("win"))
    rec["elapsed_sec"] = round(time.perf_counter() - t0, 3)
    if cp:
        p = Path(cp)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(rec, ensure_ascii=False, default=str),
                     encoding="utf-8")
    return rec


def build_task(mode, deck_key, profile, family, deck, opp, seed,
               library_path, params=None, cache_dir=None):
    params = dict(params or {})
    if mode == "P5_online" and params.get("tactic_stats") is None:
        stats = L.empirical_stats_from_audit()
        params["tactic_stats"] = stats
    lib_sha = None
    if library_path:
        lib_path = Path(library_path)
        lib_sha = paths.sha_obj({
            "path": str(lib_path), "sha": paths.sha_file(lib_path)
            if lib_path.exists() else None})
    key_parts = {
        "eval_version": EVAL_VERSION,
        "engine": paths.engine_version(),
        "deck_key": deck_key,
        "deck": paths.sha_file(deck), "opp": paths.sha_file(opp),
        "seed": int(seed), "mode": mode, "library": lib_sha,
        "params": {k: v for k, v in params.items() if k != "tactic_stats"},
        "selection": params.get("selection"),
        "policy_version": POL.POLICY_VERSION if mode == "P5_online" else None,
    }
    if mode == "P5_online":
        key_parts["tactic_stats_sha"] = paths.sha_obj(params.get("tactic_stats"))
    key = paths.cache_key(key_parts)
    cdir = paths.ensure(cache_dir or (paths.CACHE / "eval"))
    cp = cdir / f"{mode}_{key[:16]}.json"
    return {"mode": mode, "deck_key": deck_key, "profile": profile,
            "family": family, "deck": str(deck), "opp": str(opp),
            "seed": int(seed), "library_path": str(library_path)
            if library_path else None, "params": params,
            "cache_key": key, "cache_path": str(cp)}


def run_tasks(tasks, workers=14, cache_dir=None):
    out = []
    pending = []
    for t in tasks:
        cp = t.get("cache_path")
        if cp and Path(cp).exists():
            try:
                c = paths.read_json(cp)
                if c.get("cache_key") == t.get("cache_key"):
                    out.append(c)
                    continue
            except Exception:
                pass
        pending.append(t)
    if pending:
        if workers <= 1:
            out += [eval_sample(t) for t in pending]
        else:
            ctx = mp.get_context("spawn")
            with ctx.Pool(processes=workers) as pool:
                out += list(pool.imap_unordered(eval_sample, pending,
                                                chunksize=1))
    return out


def evaluate_seeds(mode, deck, opp, seeds, library_path, params=None,
                   workers=12, deck_key=None, profile=None, family=None,
                   cache_dir=None):
    """Evaluate one deck across seeds; return records and summary."""
    tasks = [build_task(mode, deck_key or Path(deck).stem, profile, family,
                        deck, opp, int(seed), library_path, params=params,
                        cache_dir=cache_dir)
             for seed in seeds]
    recs = run_tasks(tasks, workers=workers)
    recs.sort(key=lambda r: r["seed"])
    n = len(recs)
    wins = sum(1 for r in recs if r.get("win"))
    matched = sum(1 for r in recs if r.get("matched_tactics"))
    st = Counter((r.get("outcome") or {}).get("status") for r in recs)
    elapsed = sum(r.get("elapsed_sec") or 0 for r in recs)
    return {
        "mode": mode, "deck": paths.rel(deck), "seeds": n,
        "wins": wins, "win_rate": round(wins / n, 6) if n else None,
        "ci95": paths.wilson(wins, n) if n else None,
        "matched": matched,
        "matched_rate": round(matched / n, 6) if n else None,
        "matched_wins": sum(1 for r in recs
                            if r.get("win") and r.get("matched_tactics")),
        "statuses": dict(st),
        "mean_elapsed": round(elapsed / n, 3) if n else None,
        "total_elapsed": round(elapsed, 2),
        "seeds_won": [r["seed"] for r in recs if r.get("win")],
        "records": recs,
    }


def summarize_records(records, group_key="deck_key", mode_key="mode"):
    by = {}
    for r in records:
        by.setdefault((r.get(group_key), r.get(mode_key)), []).append(r)
    out = {}
    for (gk, mk), rs in sorted(by.items(), key=lambda x: (str(x[0][0]),
                                                           str(x[0][1]))):
        n = len(rs)
        wins = sum(1 for r in rs if r.get("win"))
        st = Counter((r.get("outcome") or {}).get("status") for r in rs)
        out.setdefault(gk, {})[mk] = {
            "n": n, "wins": wins,
            "win_rate": round(wins / n, 6) if n else None,
            "ci95": paths.wilson(wins, n) if n else None,
            "statuses": dict(st),
            "mean_elapsed": round(
                sum(r.get("elapsed_sec") or 0 for r in rs) / n, 3)
            if n else None,
            "mean_nodes": round(
                sum(((r.get("outcome") or {}).get("nodes") or
                     (r.get("outcome") or {}).get("expansions") or 0)
                    for r in rs) / n, 2) if n else None,
        }
    return out
