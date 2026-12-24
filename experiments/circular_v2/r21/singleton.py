"""All-unique (singleton / cap2) deck evaluation with dedicated tactics."""
import json
import time
from pathlib import Path

from ..r20 import paths as P20
from . import discover as D
from . import evaluate as EV
from . import library as L
from . import paths

EVAL_SEEDS = tuple(range(31001, 31025))
DISC_SEEDS = tuple(range(20001, 20025))
SHARED = paths.R20_OUT / "tactics_db_final.json"
PROFILES = {
    "yaosheng": {"deck_key": "user_yaosheng", "opp_key": "user_zhanji"},
    "zhanji": {"deck_key": "user_zhanji", "opp_key": "user_yaosheng"},
}


def _opp(profile):
    return paths.ROOT / P20.DECKS[PROFILES[profile]["opp_key"]]


def _candidate_decks():
    out = []
    for prof in ("yaosheng", "zhanji"):
        for out_dir, tag in ((paths.R19_OUT, "r19"), (paths.R20_OUT, "r20")):
            for cap in ("cap2", "singleton"):
                p = out_dir / "decks" / f"{prof}_{tag}_{cap}.ydk"
                if p.exists():
                    out.append((prof, tag, cap, p))
    return out


def _eval(dtag, deck, opp, lib_path, profile, workers, mode):
    rec = EV.evaluate_seeds(
        mode, str(deck), str(opp), EVAL_SEEDS, str(lib_path),
        params={"selection": "coverage"} if mode != "P0_h1" else {},
        workers=workers, deck_key=dtag, profile=profile,
        family="singleton", cache_dir=str(paths.CACHE / "eval"))
    rec.pop("records", None)
    return rec


def run_singleton(workers=8):
    t0 = time.perf_counter()
    shared = L.load_library(str(SHARED))
    libs_dir = paths.ensure(paths.OUT / "libraries" / "singleton")
    rows = []
    for prof, tag, cap, deck in _candidate_decks():
        opp = _opp(prof)
        dtag = f"{prof}_{tag}_{cap}"
        shared_on = _eval(dtag, deck, opp, SHARED, prof, workers, "P5_online")
        shared_plan = _eval(dtag, deck, opp, SHARED, prof, workers, "P2_plan")
        disc = D.discover_deck(str(deck), str(opp), DISC_SEEDS, workers,
                               budget=400, time_limit=5.0, group="singleton")
        lib = L.normalize_library(disc["tactics"])
        lp = libs_dir / f"{dtag}_dedicated.json"
        L.write_library(lib, str(lp))
        ded_on = _eval(dtag, deck, opp, lp, prof, workers, "P5_online")
        ded_plan = _eval(dtag, deck, opp, lp, prof, workers, "P2_plan")
        # Functional substitution surface: distinct cards named in clauses.
        cards_in_lib = sorted({int(c) for t in lib for cl in
                               (t.get("clauses") or [t]) for c in
                               (cl.get("hand_min") or {})})
        rows.append({
            "profile": prof, "build_tag": tag, "cap": cap,
            "deck": paths.rel(deck), "disc_wins": disc["wins"],
            "disc_seeds": disc["seeds"], "n_dedicated": len(lib),
            "dedicated_library": paths.rel(lp),
            "dedicated_clause_cards": cards_in_lib,
            "shared": {"online": shared_on, "plan": shared_plan},
            "dedicated": {"online": ded_on, "plan": ded_plan},
        })
    out = {"seeds": list(EVAL_SEEDS), "discovery_seeds": list(DISC_SEEDS),
           "shared_library": paths.rel(SHARED), "rows": rows,
           "elapsed_sec": round(time.perf_counter() - t0, 2)}
    paths.write_json(paths.OUT / "singleton_r21.json", out)
    return out


def main(argv=None):
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--workers", type=int, default=8)
    a = p.parse_args(argv)
    out = run_singleton(workers=a.workers)
    for r in out["rows"]:
        print(r["profile"], r["build_tag"], r["cap"], "disc",
              r["disc_wins"], "dedic", r["n_dedicated"],
              "shared", r["shared"]["online"]["wins"],
              r["shared"]["plan"]["wins"], "ded",
              r["dedicated"]["online"]["wins"],
              r["dedicated"]["plan"]["wins"])
    print("elapsed", out["elapsed_sec"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
