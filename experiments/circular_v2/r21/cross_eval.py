"""Cross-evaluation: shared DB vs per-deck dedicated DBs and swapped DBs."""
import json
import time
from pathlib import Path

from ..r16 import decks
from ..r19 import coverage as CV
from ..r19 import optimizer as O
from ..r20 import paths as P20
from . import discover as D
from . import evaluate as EV
from . import library as L
from . import paths

CROSS_SEEDS = tuple(range(30001, 30025))
DISC_SEEDS = tuple(range(20001, 20033))
SHARED = paths.R20_OUT / "tactics_db_final.json"
PROFILES = {
    "yaosheng": {"deck_key": "user_yaosheng", "opp_key": "user_zhanji"},
    "zhanji": {"deck_key": "user_zhanji", "opp_key": "user_yaosheng"},
}


def _opp(profile):
    return paths.ROOT / P20.DECKS[PROFILES[profile]["opp_key"]]


def deck_list(profile):
    out = [("human", paths.ROOT / P20.DECKS[PROFILES[profile]["deck_key"]]),
           ("r19_free", paths.R19_OUT / "decks" /
            f"{profile}_r19_free.ydk"),
           ("r20_free", paths.R20_OUT / "decks" /
            f"{profile}_r20_free.ydk")]
    r21 = paths.OUT / "decks" / f"{profile}_r21_free.ydk"
    if r21.exists():
        out.append(("r21_free", r21))
    else:
        r21 = paths.OUT / "decks" / f"{profile}_r21_round2.ydk"
        if r21.exists():
            out.append(("r21_free", r21))
    return [(k, p) for k, p in out if Path(p).exists()]


def _static_percent(lib, deck):
    yd = decks.parse_ydk(str(deck))
    from collections import Counter
    dc = Counter(int(c) for c in yd["main"])
    ec = Counter(int(c) for c in yd["extra"])
    slim = O.slim_tactics(lib)
    r = CV.CoverageEngine(slim).evaluate(dc, extra_counts=ec)
    return round(r["percent"], 4), r["numerator"]


def run_cross_eval(workers=8, force_discovery=False):
    t0 = time.perf_counter()
    libs_dir = paths.ensure(paths.OUT / "libraries" / "dedicated")
    shared = L.load_library(str(SHARED))
    out = {"cross_seeds": list(CROSS_SEEDS),
           "discovery_seeds": list(DISC_SEEDS),
           "shared_library": paths.rel(SHARED),
           "shared_sha": paths.sha_file(SHARED), "profiles": {}}
    for profile in ("yaosheng", "zhanji"):
        opp = _opp(profile)
        decks_p = deck_list(profile)
        dedicated = {}
        for tag, dpath in decks_p:
            disc = D.discover_deck(str(dpath), str(opp), DISC_SEEDS, workers,
                                   budget=400, time_limit=5.0, group="cross",
                                   force=force_discovery)
            lib = L.normalize_library(disc["tactics"])
            lp = libs_dir / f"{profile}_{tag}_dedicated.json"
            L.write_library(lib, str(lp))
            dedicated[tag] = {"path": lp, "lib": lib, "disc": disc}
        libs = {"shared": {"path": SHARED, "lib": shared}}
        for tag, v in dedicated.items():
            libs[f"ded:{tag}"] = {"path": v["path"], "lib": v["lib"]}
        matrix = {}
        for dtag, dpath in decks_p:
            row = {"deck": paths.rel(dpath), "libraries": {}}
            for ltag, lv in libs.items():
                lp = lv["path"]
                online = EV.evaluate_seeds(
                    "P5_online", str(dpath), str(opp), CROSS_SEEDS, str(lp),
                    params={"selection": "coverage"}, workers=workers,
                    deck_key=f"{dtag}__{ltag}", profile=profile,
                    family="cross", cache_dir=str(paths.CACHE / "eval"))
                plan = EV.evaluate_seeds(
                    "P2_plan", str(dpath), str(opp), CROSS_SEEDS, str(lp),
                    params={"selection": "coverage"}, workers=workers,
                    deck_key=f"{dtag}__{ltag}", profile=profile,
                    family="cross", cache_dir=str(paths.CACHE / "eval"))
                for r in (online, plan):
                    r.pop("records", None)
                sp, sn = _static_percent(lv["lib"], dpath)
                row["libraries"][ltag] = {
                    "online": online, "plan": plan,
                    "static_percent": sp, "library_size": len(lv["lib"])}
            h1 = EV.evaluate_seeds(
                "P0_h1", str(dpath), str(opp), CROSS_SEEDS, str(SHARED),
                params={}, workers=workers, deck_key=f"{dtag}__h1",
                profile=profile, family="cross",
                cache_dir=str(paths.CACHE / "eval"))
            h1.pop("records", None)
            row["P0_h1"] = h1
            matrix[dtag] = row
        out["profiles"][profile] = {
            "opp": paths.rel(opp),
            "dedicated_discovery": {
                tag: {"wins": v["disc"]["wins"], "seeds": v["disc"]["seeds"],
                      "n_tactics": v["disc"]["n_tactics"],
                      "elapsed_sec": v["disc"]["elapsed_sec"]}
                for tag, v in dedicated.items()},
            "matrix": matrix,
        }
    out["elapsed_sec"] = round(time.perf_counter() - t0, 2)
    paths.write_json(paths.OUT / "cross_eval_r21.json", out)
    return out


def main(argv=None):
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--workers", type=int, default=8)
    p.add_argument("--force-discovery", action="store_true")
    a = p.parse_args(argv)
    out = run_cross_eval(workers=a.workers,
                         force_discovery=a.force_discovery)
    for prof, v in out["profiles"].items():
        print("==", prof, "dedicated:",
              {k: (x["n_tactics"], x["wins"]) for k, x in
               v["dedicated_discovery"].items()})
        for dtag, row in v["matrix"].items():
            print(dtag, "H1", row["P0_h1"]["wins"], {
                ltag: (row["libraries"][ltag]["online"]["wins"],
                       row["libraries"][ltag]["plan"]["wins"])
                for ltag in row["libraries"]})
    print("elapsed", out["elapsed_sec"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
