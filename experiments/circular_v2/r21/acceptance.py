"""Frozen independent acceptance for R21 (new seeds 14001+)."""
import json
import time
from collections import Counter
from pathlib import Path

from pathlib import Path as _P

from ..r20 import paths as P20
from . import evaluate as EV
from . import library as L
from . import paths
from . import policy as POL

SEED_START = 14001
MODES_MAIN = ("P5_online", "P2_plan", "P1_direct", "P0_h1", "P3_plan_repair",
              "P6_exists")
PROBE_MODES = ("P0_h1", "P1_direct", "P2_plan", "P3_plan_repair", "P5_online")
SHARED = paths.R20_OUT / "tactics_db_final.json"
PROFILE = {"yaosheng": ("user_yaosheng", "user_zhanji"),
           "zhanji": ("user_zhanji", "user_yaosheng")}


def _opp(profile):
    return str(paths.ROOT / P20.DECKS[PROFILE[profile][1]])


def main_decks():
    rows = []
    for prof in ("yaosheng", "zhanji"):
        for tag, p in (
                ("human", paths.ROOT / P20.DECKS[PROFILE[prof][0]]),
                ("r19_free", paths.R19_OUT / "decks" /
                 f"{prof}_r19_free.ydk"),
                ("r20_free", paths.R20_OUT / "decks" /
                 f"{prof}_r20_free.ydk"),
                ("r21_free", paths.OUT / "decks" /
                 f"{prof}_r21_free.ydk")):
            if Path(p).exists():
                rows.append({"deck_key": f"{prof}_{tag}", "profile": prof,
                             "tag": tag, "deck": str(p),
                             "opp": _opp(prof)})
    return rows


def secondary_decks():
    rows = []
    for prof in ("yaosheng", "zhanji"):
        for out, tag in ((paths.R20_OUT, "r20"), (paths.R19_OUT, "r19")):
            for cap in ("cap2", "singleton"):
                p = out / "decks" / f"{prof}_{tag}_{cap}.ydk"
                if Path(p).exists():
                    rows.append({"deck_key": f"{prof}_{tag}_{cap}",
                                 "profile": prof, "tag": f"{tag}_{cap}",
                                 "deck": str(p), "opp": _opp(prof)})
    return rows


def _code_manifest():
    files = sorted((paths.ROOT / "experiments/circular_v2/r21").glob("*.py"))
    return {f.name: paths.sha_file(f) for f in files}


def freeze_manifest(n_primary=300, n_cap=100, n_exists=30, n_rest=100):
    lib = L.load_library(str(SHARED))
    decks_m = main_decks()
    decks_s = secondary_decks()
    man = {
        "round": "R21", "frozen": True,
        "policy_version": POL.POLICY_VERSION,
        "eval_version": EV.EVAL_VERSION,
        "engine_version": paths.engine_version(),
        "library": paths.rel(SHARED), "library_sha": paths.sha_file(SHARED),
        "normalized_library_sha": L.library_sha(lib),
        "code_hashes": _code_manifest(),
        "mode_defaults": EV.MODE_DEFAULTS,
        "mode_descriptions": EV.MODE_DESCRIPTION,
        "seed_start": SEED_START,
        "sample_sizes": {"primary": int(n_primary),
                         "secondary": int(n_cap),
                         "exists": int(n_exists),
                         "rest": int(n_rest)},
        "primary_decks": [{"deck_key": r["deck_key"],
                           "profile": r["profile"], "tag": r["tag"],
                           "deck": paths.rel(r["deck"]),
                           "sha": paths.sha_file(r["deck"]),
                           "opp": paths.rel(r["opp"]),
                           "opp_sha": paths.sha_file(r["opp"])}
                          for r in decks_m],
        "secondary_decks": [{"deck_key": r["deck_key"],
                             "profile": r["profile"], "tag": r["tag"],
                             "deck": paths.rel(r["deck"]),
                             "sha": paths.sha_file(r["deck"]),
                             "opp": paths.rel(r["opp"])}
                            for r in decks_s],
        "opponent_behavior": ("opponent declines optional actions during "
                              "viewer's lethal turn; root prefix includes "
                              "forced/declined opening turn only"),
        "goal": ("normal going-second hand after opponent's declined first "
                 "turn; win within viewer's turn under real rules"),
        "statistics": ("Wilson 95% CI per cell; exact McNemar two-sided "
                       "paired test between decks; status-category split; "
                       "probe=30 samples/deck"),
        "seeds_generated_from": "fixed range 14001+ frozen before first run",
    }
    p = paths.OUT / "acceptance_manifest.json"
    paths.write_json(p, man)
    return man


def _tasks(rows, mode, seeds, params=None, cache_dir=None):
    out = []
    for r in rows:
        for s in seeds:
            out.append(EV.build_task(
                mode, r["deck_key"], r["profile"], r["tag"], r["deck"],
                r["opp"], int(s), str(SHARED), params=params or {},
                cache_dir=cache_dir or (paths.CACHE / "acceptance_eval")))
    return out


def _summ(recs):
    n = len(recs)
    wins = sum(1 for r in recs if r.get("win"))
    matched = sum(1 for r in recs if r.get("matched_tactics"))
    mw = sum(1 for r in recs if r.get("win") and r.get("matched_tactics"))
    return {
        "n": n, "wins": wins,
        "win_rate": round(wins / n, 6) if n else None,
        "ci95": paths.wilson(wins, n) if n else None,
        "matched": matched,
        "matched_rate": round(matched / n, 6) if n else None,
        "matched_wins": mw,
        "matched_success_rate": round(mw / matched, 6) if matched else None,
        "statuses": dict(Counter((r.get("outcome") or {}).get("status")
                                 for r in recs)),
        "mean_elapsed": round(sum(r.get("elapsed_sec") or 0
                                  for r in recs) / n, 3) if n else None,
        "mean_nodes": round(sum(
            (((r.get("outcome") or {}).get("nodes")) or
             ((r.get("outcome") or {}).get("expansions")) or 0)
            for r in recs) / n, 2) if n else None,
        "seeds_won": [r["seed"] for r in recs if r.get("win")],
    }


def _run_cell(rows, mode, seeds, workers, params=None, cache_dir=None):
    recs = EV.run_tasks(_tasks(rows, mode, seeds, params, cache_dir),
                        workers=workers)
    by = {}
    for r in recs:
        by.setdefault(r["deck_key"], []).append(r)
    return recs, {k: _summ(v) for k, v in by.items()}


def run_acceptance(workers=12, n_primary=300, n_cap=100, n_exists=30,
                   n_p1=300, n_p3=100, n_h1=300, n_probe=30,
                   probe_only=False, manifest_only=False):
    t0 = time.perf_counter()
    cdir = paths.ensure(paths.CACHE / "acceptance_eval")
    if manifest_only:
        return freeze_manifest(n_primary, n_cap, n_exists, n_p3)
    mp_manifest = paths.OUT / "acceptance_manifest.json"
    if not mp_manifest.exists():
        freeze_manifest(n_primary, n_cap, n_exists, n_p3)
    main_rows = main_decks()
    sec_rows = secondary_decks()
    # 1) 30-sample cost probe on main decks.
    probe = {}
    for mode in PROBE_MODES:
        recs, by = _run_cell(main_rows, mode, range(SEED_START,
                                                   SEED_START + n_probe),
                            workers, cache_dir=cdir)
        probe[mode] = {
            "n_per_deck": n_probe,
            "total_elapsed": round(sum(r.get("elapsed_sec") or 0
                                       for r in recs), 2),
            "wall_elapsed_est_serial": None,
            "by_deck": {k: {"wins": v["wins"], "n": v["n"],
                            "mean_elapsed": v["mean_elapsed"],
                            "statuses": v["statuses"]}
                        for k, v in by.items()},
        }
    probe_doc = {"sample_size": n_probe, "modes": probe,
                 "elapsed_sec": round(time.perf_counter() - t0, 2)}
    paths.write_json(paths.OUT / "acceptance_cost_probe.json", probe_doc)
    if probe_only:
        return {"probe": probe_doc}
    # 2) Full frozen acceptance on independent seed ranges.
    results, records = {}, {}
    plan = [("P5_online", main_rows, n_primary, {}),
            ("P2_plan", main_rows, n_primary, {}),
            ("P1_direct", main_rows, n_p1, {}),
            ("P0_h1", main_rows, n_h1, {}),
            ("P3_plan_repair", main_rows, n_p3, {}),
            ("P6_exists", main_rows, n_exists, {}),
            ("P5_online", sec_rows, n_cap, {}),
            ("P2_plan", sec_rows, n_cap, {})]
    for mode, rows, n, params in plan:
        if n <= 0 or not rows:
            continue
        seeds = range(SEED_START, SEED_START + int(n))
        key = f"{mode}__{'main' if rows is main_rows else 'secondary'}"
        recs, by = _run_cell(rows, mode, seeds, workers,
                             params=params, cache_dir=cdir)
        results[key] = by
        records[key] = recs
        print(f"[acceptance] {key} n={n} decks={len(rows)} "
              f"elapsed={round(time.perf_counter() - t0, 1)}s", flush=True)
    # 3) paired tests between primary decks per mode.
    paired = {}
    for key, by in results.items():
        if not key.endswith("main"):
            continue
        mode = key.split("__")[0]
        names = sorted(by)
        pm = {}
        for i in range(len(names)):
            for j in range(i + 1, len(names)):
                a, b = names[i], names[j]
                sa, sb = set(by[a]["seeds_won"]), set(by[b]["seeds_won"])
                ao, bo, both = len(sa - sb), len(sb - sa), len(sa & sb)
                p = paths.binom_p_two_sided(ao, ao + bo) if (ao + bo) else 1.0
                pm[f"{a}__vs__{b}"] = {
                    "a_wins": len(sa), "b_wins": len(sb),
                    "both": both, "a_only": ao, "b_only": bo,
                    "win_rate_diff": round(
                        (len(sa) - len(sb)) / max(1, by[a]["n"]), 6),
                    "mcnemar_exact_p": round(p, 6)}
        paired[mode] = pm
    # 4) per-seed category split across strategies (P5/P2/P0/P6).
    cats = _seed_categories(results, main_rows)
    out = {
        "manifest": paths.rel(mp_manifest),
        "seed_start": SEED_START, "sample_sizes": {
            "primary": n_primary, "cap": n_cap, "exists": n_exists,
            "p1": n_p1, "p3": n_p3, "h1": n_h1},
        "results": results, "paired": paired,
        "seed_categories": cats,
        "probe": paths.rel(paths.OUT / "acceptance_cost_probe.json"),
        "elapsed_sec": round(time.perf_counter() - t0, 2),
    }
    paths.write_json(paths.OUT / "acceptance_r21.json", out)
    paths.write_json(paths.OUT / "acceptance_records.json", records)
    return out


def _seed_categories(results, main_rows):
    """Classify per deck/seed: no method won, strategy-specific, etc."""
    keys = [k for k in results if k.endswith("__main")]
    by_deck = {}
    for r in main_rows:
        dk = r["deck_key"]
        wins = {}
        statuses = {}
        for k in keys:
            mode = k.split("__")[0]
            row = results[k].get(dk)
            if not row:
                continue
            wins[mode] = set(row.get("seeds_won") or [])
        # rebuild statuses from aggregate only; per-seed use wins sets.
        universe = set()
        for s in wins.values():
            universe |= s
        seeds_all = set()
        for k in keys:
            row = results[k].get(dk)
            if row:
                seeds_all.add(row["n"])
        n = max(seeds_all) if seeds_all else 0
        all_seeds = set(range(SEED_START, SEED_START + n)) if n else set()
        no_strategy = len(all_seeds - universe)
        by_deck[dk] = {
            "n": n,
            "any_strategy_win": len(universe),
            "no_strategy_win": no_strategy,
            "p5_only": len(wins.get("P5_online", set()) -
                           set().union(*[v for k, v in wins.items()
                                         if k != "P5_online"] or [set()])),
            "h1_only": len(wins.get("P0_h1", set()) -
                           set().union(*[v for k, v in wins.items()
                                         if k != "P0_h1"] or [set()])),
            "exists_only": len(wins.get("P6_exists", set()) -
                               set().union(*[v for k, v in wins.items()
                                             if k != "P6_exists"] or [set()])),
        }
    return by_deck


def main(argv=None):
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--workers", type=int, default=12)
    p.add_argument("--n-primary", type=int, default=300)
    p.add_argument("--n-cap", type=int, default=100)
    p.add_argument("--n-exists", type=int, default=30)
    p.add_argument("--n-p1", type=int, default=300)
    p.add_argument("--n-p3", type=int, default=100)
    p.add_argument("--n-h1", type=int, default=300)
    p.add_argument("--probe-only", action="store_true")
    p.add_argument("--manifest-only", action="store_true")
    a = p.parse_args(argv)
    out = run_acceptance(workers=a.workers, n_primary=a.n_primary,
                         n_cap=a.n_cap, n_exists=a.n_exists, n_p1=a.n_p1,
                         n_p3=a.n_p3, n_h1=a.n_h1,
                         probe_only=a.probe_only,
                         manifest_only=a.manifest_only)
    if a.manifest_only:
        print("manifest written")
        return 0
    if a.probe_only:
        print(json.dumps(out["probe"], ensure_ascii=False, indent=1)[:3000])
        return 0
    for k, by in out["results"].items():
        print(k, {d: f"{v['wins']}/{v['n']}" for d, v in by.items()})
    print("elapsed", out["elapsed_sec"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
