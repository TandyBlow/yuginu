"""Discovery worker: explore seeds, extract tactics, cache."""
import json
from . import coldstart as CS
from . import paths
from .explore import run_explore
from .extract import extract_trace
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
