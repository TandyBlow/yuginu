"""Three rounds of DB update <-> deck optimization with controls A-E."""
import json
import multiprocessing as mp
import time
from collections import Counter

from ..r16 import decks
from ..r19 import coverage as CV
from ..r19 import optimizer as O
from ..r19 import paths as P19
from . import audit_common as AC
from . import iterate_helpers as H
from . import optimizer_r20 as OPT
from . import paths

PROFILES = ("yaosheng", "zhanji")
CAPS = (3, 2, 1)
ROUNDS = 3
FRESH_START = 9001
FRESH_N = 12


def run_iteration(workers=14, opt_workers=6, max_rounds=2, fresh_n=FRESH_N,
                  rounds=ROUNDS):
    t0 = time.perf_counter()
    AC.init_worker()
    base_db = json.loads((paths.OUT / "tactics_db_fixed.json")
                         .read_text(encoding="utf-8"))
    db = H._slim_current(base_db)
    disc_db = paths.read_json(paths.OUT / "tactics_db_fixed_v2.json")
    fixed_ids = {t["tactic_id"] for t in db["tactics"]}
    discovery_new = [t for t in disc_db["tactics"]
                     if t["tactic_id"] not in fixed_ids]
    snaps = paths.ensure(paths.OUT / "db_snapshots")
    rounds_out = []
    prev_counts = {}
    for rnd in range(1, rounds + 1):
        r_start = time.perf_counter()
        db_path = snaps / f"db_round{rnd}_start.json"
        paths.write_json(db_path, db)
        db_sha = paths.sha_obj(db["tactics"])
        opt_tasks = []
        for prof in PROFILES:
            for cap in CAPS:
                suffix = "_round%d" % rnd
                if rnd == rounds:
                    suffix = ""
                opt_tasks.append({
                    "profile": prof, "cap": cap, "db_path": str(db_path),
                    "max_rounds": max_rounds, "suffix": suffix,
                    "start_counts": prev_counts.get((prof, cap))})
        if opt_workers <= 1:
            opt_res = [H._opt_worker(t) for t in opt_tasks]
        else:
            ctx = mp.get_context("spawn")
            with ctx.Pool(processes=opt_workers) as pool:
                opt_res = list(pool.imap_unordered(H._opt_worker, opt_tasks,
                                                   chunksize=1))
        opt_by = {(x["profile"], x["cap"]): x for x in opt_res}
        for k, v in opt_by.items():
            prev_counts[k] = v["counts"]
        fresh_start = FRESH_START + (rnd - 1) * 100
        tasks = []
        for prof in PROFILES:
            opp = "user_zhanji" if prof == "yaosheng" else "user_yaosheng"
            opp_path = str(paths.ROOT / paths.DECKS[opp])
            human = str(paths.ROOT / paths.DECKS[O.PROFILES[prof]["deck_key"]])
            r19 = str(P19.OUT / "decks" / f"{prof}_r19_free.ydk")
            r20 = str(paths.ROOT / opt_by[(prof, 3)]["ydk"])
            decks_c = {"A_human": human, "B_r19": r19, "C_r20": r20}
            for ctrl, dp in decks_c.items():
                for s in range(fresh_start, fresh_start + fresh_n):
                    tasks.append({"profile": prof, "variant": ctrl,
                                  "seed": s, "self_deck": dp,
                                  "opp_deck": opp_path,
                                  "extract": ctrl == "C_r20"})
        new_plans_pre = {t["tactic_id"]: t["plan"] for t in db["tactics"]
                         if (t.get("plan") or {}).get("ops")}
        eval_res = H._eval_pool(db["tactics"], new_plans_pre, tasks, workers)
        counterexamples = [{"profile": x["profile"],
                            "control": x["variant"], "seed": x["seed"],
                            "hand": x["hand"],
                            "matched_tactics": x["matched_tactics"],
                            "plan_tries": x["plan_tries"],
                            "search_win": x["search_win"]}
                           for x in eval_res
                           if x["matched"] and not x["plan_win"]]
        new_tacts, seen_dg = [], set()
        for x in eval_res:
            nt = x.get("new_tactic")
            if not nt:
                continue
            dg = nt["source_route_digest"]
            if dg in seen_dg:
                continue
            seen_dg.add(dg)
            new_tacts.append(nt)
        added = []
        if rnd == 1 and discovery_new:
            cur_ids = {x["tactic_id"] for x in db["tactics"]}
            for t in discovery_new:
                if t["tactic_id"] not in cur_ids:
                    db["tactics"].append(t)
                    added.append({"tactic_id": t["tactic_id"],
                                  "source": "active_discovery"})
        for t in new_tacts:
            if t["tactic_id"] not in {x["tactic_id"] for x in db["tactics"]}:
                db["tactics"].append(t)
                added.append({"tactic_id": t["tactic_id"],
                              "source": "fresh_round_eval"})
        db["db_version"] = f"r20_iter_round{rnd}"
        end_db_path = snaps / f"db_round{rnd}_end.json"
        paths.write_json(end_db_path, db)
        controls = {}
        for prof in PROFILES:
            cur_t = H._profile_tactics(db, prof)
            old_t = O.load_profile_tactics(prof)
            human = str(paths.ROOT / paths.DECKS[O.PROFILES[prof]["deck_key"]])
            r19 = str(P19.OUT / "decks" / f"{prof}_r19_free.ydk")
            r20 = str(paths.ROOT / opt_by[(prof, 3)]["ydk"])
            yd = decks.parse_ydk(r20)
            dc = Counter(int(c) for c in yd["main"])
            ec = Counter(int(c) for c in yd["extra"])
            pt = CV.CoverageEngine(O.slim_tactics(cur_t)).evaluate(
                dc, extra_counts=ec, per_tactic=True).get("per_tactic") or {}
            top_id = max(pt, key=lambda k: pt[k]["numerator"]) if pt else None
            abl_t = [t for t in cur_t if t["tactic_id"] != top_id]
            controls[prof] = {
                "A_human": {"static_percent": H._static_percent(cur_t, human)},
                "B_r19": {"static_percent": H._static_percent(cur_t, r19)},
                "C_r20": {"static_percent": H._static_percent(cur_t, r20)},
                "D_ablate_top_tactic": {
                    "static_percent": H._static_percent(abl_t, r20),
                    "removed_tactic": top_id, "removed_numerator":
                        (pt.get(top_id) or {}).get("numerator"),
                    "empirical_note": "static only in this run"},
                "E_old_r19_db": {
                    "static_percent": H._static_percent(old_t, r20),
                    "empirical_note": "static only in this run"},
            }
            for ctrl in ("A_human", "B_r19", "C_r20"):
                controls[prof][ctrl]["empirical"] = H._summary_eval(
                    eval_res, ctrl, prof)
        rounds_out.append({
            "round": rnd, "db_start_sha256": db_sha,
            "db_start_path": paths.rel(db_path),
            "db_end_path": paths.rel(end_db_path),
            "db_end_sha256": paths.sha_obj(db["tactics"]),
            "optimizer": {
                f"{p}_cap{c}": {
                    "percent": opt_by[(p, c)]["percent"],
                    "numerator": opt_by[(p, c)]["numerator"],
                    "start": opt_by[(p, c)]["start"],
                    "ydk": opt_by[(p, c)]["ydk"],
                    "ydk_sha256": opt_by[(p, c)]["ydk_sha256"],
                    "evaluated": opt_by[(p, c)]["elapsed_sec"],
                    "starts": opt_by[(p, c)]["starts"]}
                for (p, c) in sorted(opt_by)},
            "fresh_seeds": [fresh_start, fresh_start + fresh_n - 1],
            "fresh_n": fresh_n,
            "controls": controls,
            "counterexamples": counterexamples,
            "new_tactics_extracted": [t["tactic_id"] for t in new_tacts],
            "db_added": added,
            "elapsed_sec": round(time.perf_counter() - r_start, 2),
        })
        print(json.dumps({"round": rnd, "db_sha": db_sha[:12],
                           "added": [a["tactic_id"] for a in added],
                           "counterexamples": len(counterexamples),
                           "elapsed": rounds_out[-1]["elapsed_sec"]}))
    final_db = snaps / "db_final.json"
    paths.write_json(final_db, db)
    paths.write_json(paths.OUT / "tactics_db_final.json", db)
    out = {
        "rounds": rounds_out,
        "final_db": paths.rel(final_db),
        "final_db_sha256": paths.sha_obj(db["tactics"]),
        "final_decks": {
            f"{p}_cap{c}": paths.rel(paths.OUT / "decks" /
                                     f"{p}_r20_{OPT.CAP_LABEL[c]}.ydk")
            for p in PROFILES for c in CAPS},
        "max_rounds_optimizer": max_rounds,
        "controls_definition": {
            "A_human": "original human 40-card deck",
            "B_r19": "R19 optimized free deck",
            "C_r20": "R20 free deck optimized on the round-start DB",
            "D_ablate_top_tactic": "C_r20 deck with top per-tactic contributor "
                                   "removed from DB (static only)",
            "E_old_r19_db": "C_r20 deck scored by old R19 DB (static only)"},
        "elapsed_sec": round(time.perf_counter() - t0, 2),
    }
    paths.write_json(paths.OUT / "optimization_rounds.json", out)
    return {k: v for k, v in out.items() if k != "rounds"}
