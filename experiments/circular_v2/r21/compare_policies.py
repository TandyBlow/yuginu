"""Fair re-evaluation matrix: decks x evaluator modes x paired seeds (R21)."""
import json
import time
from collections import Counter
from pathlib import Path

from ..r20 import paths as P20
from . import evaluate as EV
from . import paths

DIAG_SEEDS = tuple(range(6001, 6031))
MAIN_MODES = ("P0_h1", "P1_direct", "P2_plan", "P3_plan_repair",
              "P5_online", "P6_exists")
CAP_MODES = ("P0_h1", "P2_plan", "P5_online")
LIB = paths.R20_OUT / "tactics_db_final.json"


def deck_table(include_cap=True):
    rows = []

    def add(key, profile, family, path):
        p = Path(path)
        if p.exists():
            rows.append({"deck_key": key, "profile": profile,
                         "family": family, "deck": str(p),
                         "modes": MAIN_MODES if family in (
                             "human", "r19_free", "r20_free") else CAP_MODES})
    add("zhanji_human", "zhanji", "human",
        paths.ROOT / P20.DECKS["user_zhanji"])
    add("zhanji_r19_free", "zhanji", "r19_free",
        paths.R19_OUT / "decks" / "zhanji_r19_free.ydk")
    add("zhanji_r20_free", "zhanji", "r20_free",
        paths.R20_OUT / "decks" / "zhanji_r20_free.ydk")
    add("yaosheng_human", "yaosheng", "human",
        paths.ROOT / P20.DECKS["user_yaosheng"])
    add("yaosheng_r19_free", "yaosheng", "r19_free",
        paths.R19_OUT / "decks" / "yaosheng_r19_free.ydk")
    add("yaosheng_r20_free", "yaosheng", "r20_free",
        paths.R20_OUT / "decks" / "yaosheng_r20_free.ydk")
    if include_cap:
        for prof, out, tag in (("zhanji", paths.R19_OUT, "r19"),
                               ("zhanji", paths.R20_OUT, "r20"),
                               ("yaosheng", paths.R19_OUT, "r19"),
                               ("yaosheng", paths.R20_OUT, "r20")):
            for cap in ("cap2", "singleton"):
                add(f"{prof}_{tag}_{cap}", prof, f"{tag}_{cap}",
                    out / "decks" / f"{prof}_{tag}_{cap}.ydk")
    return rows


def _opp(profile):
    return paths.ROOT / P20.DECKS["user_zhanji"] if profile == "yaosheng" \
        else paths.ROOT / P20.DECKS["user_yaosheng"]


def run_matrix(seeds=DIAG_SEEDS, workers=12, decks=None, modes=None,
               cache_dir=None):
    t0 = time.perf_counter()
    rows = decks or deck_table()
    cdir = paths.ensure(cache_dir or (paths.CACHE / "eval"))
    all_recs, deck_summaries = [], {}
    for row in rows:
        opp = str(_opp(row["profile"]))
        use_modes = modes or row["modes"]
        for mode in use_modes:
            recs = []
            for seed in seeds:
                t = EV.build_task(mode, row["deck_key"], row["profile"],
                                  row["family"], row["deck"], opp, int(seed),
                                  str(LIB), cache_dir=cdir)
                recs.append(t)
            done = EV.run_tasks(recs, workers=workers)
            done.sort(key=lambda r: r["seed"])
            all_recs += done
            n = len(done)
            wins = sum(1 for r in done if r.get("win"))
            matched = sum(1 for r in done if r.get("matched_tactics"))
            mwins = sum(1 for r in done if r.get("win") and
                        r.get("matched_tactics"))
            st = Counter((r.get("outcome") or {}).get("status")
                         for r in done)
            deck_summaries.setdefault(row["deck_key"], {})[mode] = {
                "n": n, "wins": wins,
                "win_rate": round(wins / n, 6) if n else None,
                "ci95": paths.wilson(wins, n) if n else None,
                "matched": matched,
                "matched_rate": round(matched / n, 6) if n else None,
                "matched_plan_wins": mwins,
                "matched_success_rate": round(mwins / matched, 6)
                if matched else None,
                "statuses": dict(st),
                "mean_elapsed": round(sum(r.get("elapsed_sec") or 0
                                          for r in done) / n, 3) if n else None,
                "mean_nodes": round(sum(
                    (((r.get("outcome") or {}).get("nodes")) or
                     ((r.get("outcome") or {}).get("expansions")) or 0)
                    for r in done) / n, 2) if n else None,
                "seeds_won": [r["seed"] for r in done if r.get("win")],
            }
    paired = paired_comparisons(deck_summaries)
    out = {
        "seeds": list(seeds), "modes": list(MAIN_MODES),
        "library": paths.rel(LIB), "library_sha": paths.sha_file(LIB),
        "eval_version": EV.EVAL_VERSION,
        "engine_version": paths.engine_version(),
        "summary": deck_summaries, "paired": paired,
        "elapsed_sec": round(time.perf_counter() - t0, 2),
    }
    paths.write_json(paths.OUT / "revaluation_r21.json", out)
    paths.write_json(paths.OUT / "revaluation_records.json",
                     {"records": all_recs})
    return out


def paired_comparisons(summary, min_n=10):
    out = {}
    by_mode = {}
    for dk, modes in summary.items():
        for mode, row in modes.items():
            if row.get("n", 0) >= min_n:
                by_mode.setdefault(mode, {})[dk] = set(row.get("seeds_won")
                                                       or [])
    for mode, decks in by_mode.items():
        names = sorted(decks)
        out[mode] = {}
        for i in range(len(names)):
            for j in range(i + 1, len(names)):
                a, b = names[i], names[j]
                sa, sb = decks[a], decks[b]
                both = len(sa & sb)
                a_only = len(sa - sb)
                b_only = len(sb - sa)
                p = paths.binom_p_two_sided(a_only, a_only + b_only) \
                    if (a_only + b_only) else 1.0
                out[mode][f"{a}__vs__{b}"] = {
                    "a_wins": len(sa), "b_wins": len(sb),
                    "both": both, "a_only": a_only, "b_only": b_only,
                    "mcnemar_exact_p": round(p, 6)}
    return out


def main(argv=None):
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--workers", type=int, default=12)
    p.add_argument("--seeds", type=int, default=30)
    p.add_argument("--start", type=int, default=6001)
    p.add_argument("--no-cap", action="store_true")
    a = p.parse_args(argv)
    seeds = tuple(range(a.start, a.start + a.seeds))
    out = run_matrix(seeds=seeds, workers=a.workers,
                     decks=deck_table(include_cap=not a.no_cap))
    for dk, modes in out["summary"].items():
        print(dk, {m: f"{v['wins']}/{v['n']} m={v['matched']}"
                   for m, v in modes.items()})
    print("elapsed", out["elapsed_sec"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
