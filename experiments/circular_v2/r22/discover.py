"""Cold-start discovery orchestration: explore seeds, extract, merge, cache."""
import json
import os
import time
from concurrent.futures import ProcessPoolExecutor, as_completed

from . import coldstart as CS
from . import card_meta as CM
from . import paths
from .explore import run_explore
from .extract import extract_trace, merge_into, db_stats
from .extract_ops import battle_cutoff
from .trace import replay_trajectory


EXPLORER_VERSION = "v2-passwindow-mat5-overlay"


def _cache_dir(deck, cfg, bank_hash):
    tag = paths.sha_file(deck)[:12]
    nm = (f"{EXPLORER_VERSION}_{cfg['mode']}_b{cfg['node_budget']}_t"
          f"{int(cfg['time_limit'] * 1000)}_br{cfg['branch']}"
          f"_sow{int(cfg.get('stop_on_win', True))}"
          f"_k{cfg.get('max_keep', 3)}_bank{bank_hash[:8]}")
    p = paths.COLD / tag / "seeds" / nm
    paths.ensure(p)
    return p


def _seed_core(deck, opp, seed, cfg, bank):
    res = run_explore(
        deck, opp, seed, mode=cfg["mode"],
        node_budget=cfg["node_budget"], time_limit=cfg["time_limit"],
        branch=cfg["branch"], viewer=cfg.get("viewer", 1),
        stop_on_win=cfg.get("stop_on_win", True),
        max_keep=cfg.get("max_keep", 3),
        min_depth=cfg.get("min_depth", 4),
        max_actions=cfg.get("max_actions", 260),
        targets=cfg.get("targets"), bank=bank)
    all_tactics, traj_summaries, battle_obs = [], [], []
    viewer = cfg.get("viewer", 1)
    for ti, trj in enumerate(res.get("trajectories") or []):
        trace = replay_trajectory(deck, opp, seed, trj["actions"],
                                  viewer=viewer)
        tacs, diags = extract_trace(
            trace, seed, cfg["mode"], trj.get("win"), trj.get("terminal"),
            ti, viewer=viewer,
            max_tactics=cfg.get("max_tactics", 120))
        all_tactics.extend(tacs)
        steps = trace.get("steps") or []
        cut = battle_cutoff(trace, viewer)
        if cut < len(steps):
            cs = steps[cut].get("pre") or steps[cut].get("post") or {}
            mz = [{"code": c.get("code"), "atk": c.get("atk"),
                   "position": c.get("position")}
                  for c in (cs.get("own") or {}).get("mzone", [])
                  if c.get("code") is not None]
            if mz:
                gtypes = set()
                for c in (cs.get("own") or {}).get("grave", []):
                    fl = CM.type_flags(c.get("code"))
                    for t in ("fusion", "synchro", "xyz", "ritual"):
                        if fl.get(t):
                            gtypes.add(t)
                battle_obs.append({
                    "seed": seed, "mode": cfg["mode"], "traj": ti,
                    "win": bool(trj.get("win")), "step": cut,
                    "field": mz,
                    "sum_atk": sum((c.get("atk") or 0) for c in mz),
                    "grave_extra_types": sorted(gtypes),
                    "grave_extra_type_count": len(gtypes),
                })
        traj_summaries.append({
            "traj": ti, "win": bool(trj.get("win")),
            "terminal": trj.get("terminal"),
            "n_actions": len(trj.get("actions") or []),
            "trace_status": trace.get("status"),
            "n_steps": len(steps),
            "n_tactics": len(tacs), "extract_diags": diags,
        })
    return {
        "seed": seed, "win": bool(res.get("win")),
        "nodes_used": res.get("nodes_used"),
        "engine_steps": res.get("engine_steps"),
        "elapsed": res.get("elapsed"),
        "stopped_reason": res.get("stopped_reason"),
        "trajectories": traj_summaries,
        "tactics": all_tactics,
        "battle_observations": battle_obs,
        "bank": res.get("bank"),
    }


def _worker_batch(args):
    deck, opp, seeds, cfg, bank, bank_hash = args
    with CS.guard(label=f"discover:{cfg['mode']}:b{cfg['node_budget']}",
                  deck_path=deck, audit=False) as g:
        cur_bank = bank
        out = []
        cdir = _cache_dir(deck, cfg, bank_hash)
        for seed in seeds:
            cf = cdir / f"seed_{seed}.json"
            if cf.exists():
                try:
                    out.append(json.loads(cf.read_text(encoding="utf-8")))
                    continue
                except Exception:
                    pass
            rec = _seed_core(deck, opp, seed, cfg, cur_bank)
            paths.write_json(cf, rec)
            out.append(rec)
            if cfg["mode"].upper() in ("E3", "E4", "E5", "E6", "E7"):
                from .novelty import import_bank, merge_bank
                cur_bank = merge_bank(import_bank(cur_bank), import_bank(
                    rec.get("bank") or {}))
                cur_bank = __import__(
                    "experiments.circular_v2.r22.novelty",
                    fromlist=["export_bank"]).export_bank(cur_bank)
        gs = None
    gs = {
        "violations": g["violations"],
        "allowed_engine_reads": g["allowed_engine_reads"],
        "root_reads": g["root_reads"],
        "events_n": g["events_n"], "elapsed": g["elapsed"],
    }
    return {"results": out, "bank": cur_bank, "guard": gs}


def discover_seeds(deck, opp, seeds, mode="E2", node_budget=250,
                   time_limit=3.0, branch=4, workers=4, cfg_extra=None,
                   bank=None):
    t0 = time.perf_counter()
    cfg = {
        "mode": mode, "node_budget": node_budget,
        "time_limit": time_limit, "branch": branch,
        "stop_on_win": True, "max_keep": 3, "viewer": 1,
    }
    if cfg_extra:
        cfg.update(cfg_extra)
    bank = bank or {"effects": [], "transitions": [], "states": [],
                    "targets": []}
    bank_hash = paths.sha_obj(bank)
    seeds = list(seeds)
    if workers <= 1 or len(seeds) == 1:
        chunks = [seeds]
    else:
        n = max(1, (len(seeds) + workers - 1) // workers)
        chunks = [seeds[i:i + n] for i in range(0, len(seeds), n)]
    tasks = [(str(deck), str(opp), ch, cfg, bank, bank_hash)
             for ch in chunks]
    results, guards = [], []
    if len(tasks) == 1 or workers <= 1:
        for t in tasks:
            r = _worker_batch(t)
            results.extend(r["results"]); guards.append(r["guard"])
    else:
        with ProcessPoolExecutor(max_workers=min(workers, len(tasks))) as ex:
            futs = [ex.submit(_worker_batch, t) for t in tasks]
            for f in as_completed(futs):
                r = f.result()
                results.extend(r["results"]); guards.append(r["guard"])
    results.sort(key=lambda r: r["seed"])
    db = {"tactics": [], "meta": {
        "deck": paths.rel_path(deck), "opp": paths.rel_path(opp),
        "discovery_seeds": seeds, "config": cfg,
        "bank_hash": bank_hash, "explorer_version": EXPLORER_VERSION,
    }}
    n_raw = 0
    seed_summaries = []
    battle_observations = []
    for r in results:
        battle_observations.extend(r.get("battle_observations") or [])
        merges = []
        for tac in r.get("tactics") or []:
            merges.append(tac)
        n_raw += len(merges)
        merge_into(db, merges)
        seed_summaries.append({
            "seed": r["seed"], "win": r.get("win"),
            "nodes_used": r.get("nodes_used"),
            "engine_steps": r.get("engine_steps"),
            "elapsed": r.get("elapsed"),
            "stopped_reason": r.get("stopped_reason"),
            "trajectories": [
                {k: v for k, v in tr.items() if k != "extract_diags"}
                for tr in (r.get("trajectories") or [])],
            "n_raw_tactics": len(merges),
        })
    prof = {}
    for obs in battle_observations:
        for c in obs.get("field") or []:
            code, atk = c.get("code"), c.get("atk")
            if code is None or atk is None:
                continue
            k = str(code)
            d = prof.setdefault(k, {
                "code": code, "max_battle_atk": atk, "min_battle_atk": atk,
                "n_obs": 0, "n_win_obs": 0, "_seeds": set(),
                "samples": [], "battle_atk_by_grave_types": {},
            })
            d["max_battle_atk"] = max(d["max_battle_atk"], atk)
            d["min_battle_atk"] = min(d["min_battle_atk"], atk)
            gt = str(int(obs.get("grave_extra_type_count") or 0))
            by = d["battle_atk_by_grave_types"]
            by[gt] = max(int(by.get(gt, atk)), int(atk))
            d["n_obs"] += 1
            if obs.get("win"):
                d["n_win_obs"] += 1
            d["_seeds"].add(obs.get("seed"))
            if len(d["samples"]) < 5:
                d["samples"].append({
                    "seed": obs.get("seed"), "win": obs.get("win"),
                    "atk": atk, "field_size": len(obs.get("field") or []),
                })
    for d in prof.values():
        d["seeds"] = sorted(x for x in d.pop("_seeds") if x is not None)
    elapsed = round(time.perf_counter() - t0, 3)
    stats = db_stats(db["tactics"])
    stats.update({
        "n_raw_tactics_collected": n_raw,
        "dedup_ratio": round(1 - stats["n_tactics"] / n_raw, 4)
        if n_raw else 0.0,
        "wall_elapsed": elapsed,
        "n_discovery_seeds": len(seeds),
        "n_explorer_wins": sum(1 for r in results if r.get("win")),
        "n_trajectories": sum(len(r.get("trajectories") or [])
                              for r in results),
        "engine_nodes": sum(r.get("nodes_used") or 0 for r in results),
        "engine_steps": sum(r.get("engine_steps") or 0 for r in results),
        "tactics_per_sec": round(stats["n_tactics"] / elapsed, 3)
        if elapsed > 0 else None,
    })
    violations = [v for g in guards for v in (g.get("violations") or [])]
    root_reads = sorted({p for g in guards
                         for p in (g.get("root_reads") or [])})
    db["stats"] = stats
    db["seeds"] = seed_summaries
    db["isolation"] = {
        "violations": violations,
        "guard_summaries": [{k: g[k] for k in
                             ("events_n", "elapsed")}
                            for g in guards],
        "root_reads": root_reads,
        "allowed_engine_reads": sorted({
            p for g in guards for p in g.get("allowed_engine_reads")}),
    }
    db["attack_profile"] = prof
    db["battle_observations_evaluated"] = len(battle_observations)
    db["stats"]["n_battle_observations"] = len(battle_observations)
    db["stats"]["n_attack_profile_cards"] = len(prof)
    db["stats"]["n_profiled_with_battle_boost"] = sum(
        1 for d in prof.values()
        if d["max_battle_atk"] > (CM.meta(d["code"]).get("atk") or 0))
    return db
