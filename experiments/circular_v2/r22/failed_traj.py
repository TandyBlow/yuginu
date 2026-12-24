"""A/B/C/D experiment: failed-trajectory tactics vs win-only/empty DBs."""
import json
import time
from pathlib import Path

from . import decks_map as DM
from . import graph as GR
from . import paths
from . import repair as RP


def _subset_db(db, kind):
    ts = db.get("tactics") or []
    if kind == "empty":
        sel = []
    elif kind == "win_only":
        sel = [t for t in ts if (t.get("n_win_sources") or 0) > 0]
    elif kind == "failure_only":
        sel = [t for t in ts if (t.get("n_win_sources") or 0) == 0 and
               (t.get("n_fail_sources") or 0) > 0]
    elif kind == "union":
        sel = list(ts)
    else:
        raise ValueError(kind)
    meta = dict(db.get("meta") or {})
    meta["ablation"] = kind
    return {
        "tactics": sel, "meta": meta,
        "attack_profile": db.get("attack_profile") or {},
        "seeds": db.get("seeds") or [],
    }


def _provenance(res, sel_by_id):
    steps = res.get("steps") or []
    support_sets = []
    failure_only_used = []
    seeds = set()
    for s in steps:
        t = sel_by_id.get(s.get("tactic_id")) or {}
        sup = {int(x.get("seed")) for x in (t.get("support") or [])
               if x.get("seed") is not None}
        if sup:
            support_sets.append(sup)
            seeds |= sup
        if (t.get("n_win_sources") or 0) == 0 and \
                (t.get("n_fail_sources") or 0) > 0:
            failure_only_used.append(t.get("id"))
    inter = set.intersection(*support_sets) if support_sets else set()
    return {
        "support_seeds_union": sorted(seeds),
        "support_seeds_intersection": sorted(inter),
        "must_cross_trajectory": bool(support_sets) and not inter,
        "failure_only_tactics": failure_only_used,
        "uses_failure_only_tactic": bool(failure_only_used),
        "n_steps": len(steps),
    }


def run(tag="zhanji", seed=14003, max_attempts=12, db_path=None):
    deck, opp = DM.deck_paths(tag)
    db_path = db_path or (paths.OUT / "db" / f"{tag}.json")
    db = json.loads(Path(db_path).read_text(encoding="utf-8"))
    goal = {"kind": "lethal", "opp_lp": 8000}
    out = {
        "deck": tag, "seed": seed, "goal": goal,
        "split_definition": {
            "empty": "no tactics",
            "win_only": "tactics with >=1 winning trajectory support "
                        "(local tactics, not full route replay)",
            "failure_only": "tactics observed only in non-winning "
                            "trajectories",
            "union": "all tactics from frozen local DB",
        },
        "variants": {},
    }
    t0 = time.perf_counter()
    for kind in ("empty", "win_only", "failure_only", "union"):
        sub = _subset_db(db, kind)
        gr = GR.build_resource_graph(sub["tactics"], deck_tag=tag)
        r0 = time.perf_counter()
        res = RP.repair_plan(
            deck, opp, seed, sub, graph=gr, goal=goal,
            max_attempts=max_attempts, return_route=True,
            planner_kwargs={"max_depth": 12, "max_nodes": 5000,
                            "time_limit": 4.0},
            executor_kwargs={"time_limit": 8.0})
        sel_by_id = {t["id"]: t for t in sub["tactics"]}
        prov = _provenance(res, sel_by_id)
        out["variants"][kind] = {
            "n_tactics": len(sub["tactics"]),
            "n_graph_edges": gr["stats"]["n_hyperedges"],
            "ok": res.get("ok"), "win": res.get("win"),
            "verified": res.get("verified"),
            "failure": res.get("failure"),
            "repair_success_attempt": res.get("repair_success_attempt"),
            "n_attempts": len(res.get("attempts") or []),
            "attempt_failures": [
                {"attempt": a.get("attempt"), "stage": a.get("stage"),
                 "status": a.get("status"), "failure_category":
                 a.get("failure_category"),
                 "failure_type": (a.get("failure") or {}).get("type")
                 if isinstance(a.get("failure"), dict) else a.get("failure"),
                 "marked_suspect": a.get("marked_suspect")}
                for a in (res.get("attempts") or [])],
            "planner_nodes_total": sum(
                int(a.get("planner_nodes") or a.get("nodes") or 0)
                for a in (res.get("attempts") or [])),
            "provenance": prov,
            "elapsed": round(time.perf_counter() - r0, 3),
            "final_lp": (res.get("execution") or {}).get("final_state", {})
            .get("lp") if isinstance(
                (res.get("execution") or {}).get("final_state"), dict) else
            None,
        }
        paths.write_json(paths.OUT / "failed_trajectory_abcd.json", out)
        print(kind, out["variants"][kind]["win"],
              out["variants"][kind]["failure"],
              out["variants"][kind]["n_attempts"],
              out["variants"][kind]["elapsed"], flush=True)
    out["wall_elapsed"] = round(time.perf_counter() - t0, 3)
    b = out["variants"]["win_only"]
    c = out["variants"]["failure_only"]
    d = out["variants"]["union"]
    out["comparison"] = {
        "union_wins": bool(d["win"]),
        "win_only_wins": bool(b["win"]),
        "failure_only_wins": bool(c["win"]),
        "union_uses_failure_only": d["provenance"][
            "uses_failure_only_tactic"],
        "union_must_cross_trajectory": d["provenance"][
            "must_cross_trajectory"],
        "union_planner_nodes": d["planner_nodes_total"],
        "win_only_planner_nodes": b["planner_nodes_total"],
        "failure_only_planner_nodes": c["planner_nodes_total"],
        "b_vs_d_mcnemar_seed_level_not_applicable": True,
        "note": ("single-seed paired diagnostic on dev seed; holdout "
                 "evaluation is reported separately in eval_official_all"),
    }
    paths.write_json(paths.OUT / "failed_trajectory_abcd.json", out)
    return out


if __name__ == "__main__":
    r = run()
    print(json.dumps(r["comparison"], ensure_ascii=False, indent=1))
