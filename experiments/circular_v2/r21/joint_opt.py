"""Joint deck/tactic discovery + optimization with controls A-F (R21)."""
import copy
import json
import multiprocessing as mp
import time
from collections import Counter

from ..r16 import decks
from ..r19 import optimizer as O
from ..r19 import substitutes as S
from ..r20 import paths as P20
from . import discover as D
from . import evaluate as EV
from . import library as L
from . import paths

DSEEDS = tuple(range(20001, 20041))
ESEEDS = tuple(range(20041, 20065))
CAP = 3
PROFILES = {
    "yaosheng": {"deck_key": "user_yaosheng", "opp_key": "user_zhanji"},
    "zhanji": {"deck_key": "user_zhanji", "opp_key": "user_yaosheng"},
}


def _human(profile):
    return paths.ROOT / P20.DECKS[PROFILES[profile]["deck_key"]]


def _opp(profile):
    return paths.ROOT / P20.DECKS[PROFILES[profile]["opp_key"]]


def _base_deck(profile):
    p = paths.R20_OUT / "decks" / f"{profile}_r20_free.ydk"
    return p if p.exists() else _human(profile)


def _deck_counts(path):
    yd = decks.parse_ydk(str(path))
    return Counter(int(c) for c in yd["main"]), [int(c) for c in yd["extra"]]


def _write_ydk(profile, name, counts, extra):
    d = paths.ensure(paths.OUT / "decks")
    p = d / f"{profile}_{name}.ydk"
    main = sorted(int(c) for c, n in counts.items() for _ in range(int(n)))
    decks.write_ydk(p, main, extra=list(extra))
    return p


def _optimize(start_counts, tactics, extra_list, pool, cap=CAP,
              max_rounds=2, workers=12):
    slim = O.slim_tactics(tactics)
    if not slim:
        return {"best_counts": dict(start_counts), "numerator": 0,
                "percent": 0.0, "history": [], "evaluated": 0,
                "elapsed_sec": 0.0, "note": "empty_tactics"}
    extra_c = Counter(int(x) for x in extra_list)
    pool_mp = None
    if workers > 1 and len(slim) >= 2:
        ctx = mp.get_context("spawn")
        pool_mp = ctx.Pool(processes=min(workers, 12),
                           initializer=O._init_worker,
                           initargs=(slim, dict(extra_c)))
    try:
        return O.optimize_from(Counter(start_counts), slim, extra_c, pool,
                               cap, pool_mp=pool_mp, max_rounds=max_rounds,
                               use_two_card=False)
    finally:
        if pool_mp is not None:
            pool_mp.close()
            pool_mp.join()


def _eval_online(profile, deck, opp, lib_path, seeds, workers, tag,
                 cache_dir=None):
    rec = EV.evaluate_seeds("P5_online", str(deck), str(opp), seeds,
                            str(lib_path), params={"selection": "coverage"},
                            workers=workers, deck_key=tag,
                            profile=profile, family="joint",
                            cache_dir=cache_dir)
    rec.pop("records", None)
    return rec


def _eval_plan(profile, deck, opp, lib_path, seeds, workers, tag,
               cache_dir=None):
    rec = EV.evaluate_seeds("P2_plan", str(deck), str(opp), seeds,
                            str(lib_path), params={"selection": "coverage"},
                            workers=workers, deck_key=tag,
                            profile=profile, family="joint",
                            cache_dir=cache_dir)
    rec.pop("records", None)
    return rec


def run_joint(profile, workers=12, rounds=2, force=False, run_controls=True):
    t0 = time.perf_counter()
    human, opp = _human(profile), _opp(profile)
    base = _base_deck(profile)
    shared_path = paths.R20_OUT / "tactics_db_final.json"
    work = paths.ensure(paths.CACHE / "joint" / profile)
    out_dir = paths.ensure(paths.OUT / "joint")
    if profile not in ("yaosheng", "zhanji"):
        raise ValueError(profile)

    shared_lib = L.load_library(str(shared_path))
    base_counts, extra_list = _deck_counts(base)
    pool = S.v2_expand_pool(list(base_counts.elements()),
                            include_generic=False)
    cur_deck = base
    cur_counts = Counter(base_counts)
    T_disc, rounds_log = [], []
    shared_exec = None
    T_exec_final, exec_path = [], None
    for r in range(int(rounds)):
        disc = D.discover_deck(str(cur_deck), str(opp), DSEEDS, workers,
                               budget=400, time_limit=5.0, group="R21",
                               force=force)
        new_lib = L.normalize_library(disc["tactics"])
        T_disc = D.merge_libraries(T_disc, new_lib)
        if shared_exec is None:
            se = D.executable_tactics(str(cur_deck), str(opp), ESEEDS,
                                      str(shared_path), workers=workers,
                                      max_tactics=6)
            shared_exec = {"ids": se["executable_ids"], "eval": se}
        shared_t = [t for t in shared_lib
                    if t["tactic_id"] in set(shared_exec["ids"])]
        cand = D.merge_libraries(T_disc, shared_t)
        cand_path = work / f"candidate_r{r}.json"
        L.write_library(cand, str(cand_path))
        exc = D.executable_tactics(str(cur_deck), str(opp), ESEEDS,
                                   str(cand_path), workers=workers,
                                   max_tactics=6)
        T_exec = [t for t in cand if t["tactic_id"] in
                  set(exc["executable_ids"])]
        T_opt = D.merge_libraries(T_disc, T_exec) or cand
        opt = _optimize(cur_counts, T_opt, extra_list, pool, CAP,
                        max_rounds=2, workers=workers)
        next_counts = Counter({int(k): int(v)
                               for k, v in (opt.get("best_counts") or
                                            cur_counts).items()
                               if int(v) > 0})
        rdeck = _write_ydk(profile, f"r21_round{r + 1}", next_counts,
                           extra_list)
        exec_path = work / f"exec_r{r}.json"
        L.write_library(T_exec or T_opt, str(exec_path))
        online = _eval_online(profile, rdeck, opp, exec_path, ESEEDS,
                              workers, f"r21_r{r + 1}")
        plan = _eval_plan(profile, rdeck, opp, exec_path, ESEEDS,
                          workers, f"r21_r{r + 1}")
        rounds_log.append({
            "round": r + 1, "deck": paths.rel(cur_deck),
            "next_deck": paths.rel(rdeck),
            "discovery": {k: v for k, v in disc.items()
                          if k not in ("tactics", "wins_by_seed")},
            "n_new_tactics": len(new_lib),
            "new_tactic_ids": [t["tactic_id"] for t in new_lib],
            "n_T_disc": len(T_disc), "n_candidate": len(cand),
            "n_executable": len(T_exec),
            "executable_ids": [t["tactic_id"] for t in T_exec],
            "exec_eval": {k: v for k, v in exc.items()
                          if k != "winning_tactics"},
            "static_percent_before": round(opt.get("percent"), 4)
            if opt.get("percent") is not None else None,
            "optimizer": {k: v for k, v in opt.items()
                          if k != "best_counts"},
            "online_eval": online, "plan_eval": plan,
        })
        cur_deck, cur_counts = rdeck, next_counts
        T_exec_final = T_exec or T_opt

    final_deck = _write_ydk(profile, "r21_free", cur_counts, extra_list)
    final_lib_path = paths.OUT / "libraries" / f"{profile}_r21_library.json"
    paths.ensure(final_lib_path.parent)
    final_lib = D.merge_libraries(T_disc, T_exec_final)
    L.write_library(final_lib, str(final_lib_path))
    final_online = _eval_online(profile, final_deck, opp, final_lib_path,
                                ESEEDS, workers, "r21_final")
    final_plan = _eval_plan(profile, final_deck, opp, final_lib_path,
                            ESEEDS, workers, "r21_final")

    controls = {}
    if run_controls:
        eval_sets = {
            "A_r19_free_shared": (
                paths.R19_OUT / "decks" / f"{profile}_r19_free.ydk",
                shared_path),
            "B_r20_free_shared": (
                paths.R20_OUT / "decks" / f"{profile}_r20_free.ydk",
                shared_path),
            "human_shared": (human, shared_path),
        }
        if shared_exec is not None:
            se_lib = [t for t in shared_lib
                      if t["tactic_id"] in set(shared_exec["ids"])]
            se_path = work / "shared_exec.json"
            L.write_library(se_lib, str(se_path))
            eval_sets["C_r20_executable_set"] = (
                paths.R20_OUT / "decks" / f"{profile}_r20_free.ydk", se_path)
            # C deck: optimize from R20 with executable shared tactics.
            r20_counts, _ex = _deck_counts(
                paths.R20_OUT / "decks" / f"{profile}_r20_free.ydk")
            if se_lib:
                opt_c = _optimize(r20_counts, se_lib, extra_list, pool, CAP,
                                  max_rounds=2, workers=workers)
                c_counts = Counter({int(k): int(v) for k, v in
                                    (opt_c.get("best_counts") or
                                     r20_counts).items() if int(v) > 0})
                c_deck = _write_ydk(profile, "r21_controlC_exec", c_counts,
                                    extra_list)
                eval_sets["C_exec_optimized_deck_exec_set"] = (c_deck,
                                                               se_path)
            # D: fixed deck (R20 free), discovered tactics only (round 1).
            if rounds_log and rounds_log[0].get("n_T_disc"):
                d_lib_path = work / "disc_only_r1.json"
                # Reconstruct discovered tactics from cached round logs.
                dlib = [t for t in L.load_library(str(final_lib_path))
                        if t["tactic_id"] in set(rounds_log[0]
                                                 ["new_tactic_ids"])]
                if dlib:
                    L.write_library(dlib, str(d_lib_path))
                    eval_sets["D_fixed_deck_disc_only"] = (
                        paths.R20_OUT / "decks" /
                        f"{profile}_r20_free.ydk", d_lib_path)
            # E: fixed shared library (static R21) optimized deck.
            opt_e = _optimize(base_counts, shared_lib, extra_list, pool, CAP,
                              max_rounds=2, workers=workers)
            e_counts = Counter({int(k): int(v) for k, v in
                               (opt_e.get("best_counts") or
                                base_counts).items() if int(v) > 0})
            e_deck = _write_ydk(profile, "r21_controlE_static",
                                e_counts, extra_list)
            eval_sets["E_static_shared_deck"] = (e_deck, shared_path)
        for tag, (dpath, lpath) in eval_sets.items():
            if not dpath.exists():
                continue
            controls[tag] = {
                "deck": paths.rel(dpath), "library": paths.rel(lpath) if
                isinstance(lpath, paths.Path) else str(lpath),
                "online": _eval_online(profile, dpath, opp, lpath, ESEEDS,
                                       workers, tag),
                "plan": _eval_plan(profile, dpath, opp, lpath, ESEEDS,
                                   workers, tag),
            }
    out = {
        "profile": profile, "human_deck": paths.rel(human),
        "opp_deck": paths.rel(opp), "base_deck": paths.rel(base),
        "discovery_seeds": list(DSEEDS), "eval_seeds": list(ESEEDS),
        "cap": CAP, "rounds": rounds_log,
        "final_deck": paths.rel(final_deck),
        "final_library": paths.rel(final_lib_path),
        "n_final_tactics": len(final_lib),
        "final_online": final_online, "final_plan": final_plan,
        "shared_executable_eval": shared_exec["eval"] if shared_exec else None,
        "controls": controls,
        "elapsed_sec": round(time.perf_counter() - t0, 2),
    }
    paths.write_json(out_dir / f"{profile}_joint_optimization.json", out)
    return out


def main(argv=None):
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--profile", choices=("yaosheng", "zhanji", "both"),
                   default="both")
    p.add_argument("--workers", type=int, default=12)
    p.add_argument("--rounds", type=int, default=2)
    p.add_argument("--force", action="store_true")
    p.add_argument("--no-controls", action="store_true")
    a = p.parse_args(argv)
    profiles = ("yaosheng", "zhanji") if a.profile == "both" else (a.profile,)
    for pr in profiles:
        out = run_joint(pr, workers=a.workers, rounds=a.rounds, force=a.force,
                        run_controls=not a.no_controls)
        print(json.dumps({
            "profile": pr, "final_deck": out["final_deck"],
            "n_final_tactics": out["n_final_tactics"],
            "final_online": {k: out["final_online"].get(k) for k in
                             ("wins", "seeds", "matched", "statuses")},
            "final_plan": {k: out["final_plan"].get(k) for k in
                           ("wins", "seeds", "matched", "statuses")},
            "controls": {k: {"online_wins": v["online"].get("wins"),
                             "plan_wins": v["plan"].get("wins")}
                         for k, v in out["controls"].items()},
            "elapsed_sec": out["elapsed_sec"],
        }, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
