"""Shared-prefix structure, switching statistics and selection comparison."""
import json
import time
from collections import Counter

from ..r20 import paths as P20
from . import evaluate as EV
from . import library as L
from . import paths
from . import policy as POL


def shared_prefix_stats(lib=None):
    lib = lib or L.load_library()
    tids = [t["tactic_id"] for t in lib]
    lens = []
    per_tac = {t: [] for t in tids}
    for i in range(len(lib)):
        for j in range(i + 1, len(lib)):
            k = POL.shared_prefix_len(lib[i].get("ops"), lib[j].get("ops"))
            lens.append(k)
            per_tac[tids[i]].append(k)
            per_tac[tids[j]].append(k)
    n = len(lens)
    nonzero = [x for x in lens if x > 0]
    ops_len = {t["tactic_id"]: len(t.get("ops") or []) for t in lib}
    return {
        "n_tactics": len(lib),
        "pairs": n,
        "pairs_shared_prefix_gt0": len(nonzero),
        "shared_pair_fraction": round(len(nonzero) / n, 6) if n else None,
        "max_shared_prefix": max(lens) if lens else 0,
        "mean_shared_prefix_all_pairs": round(sum(lens) / n, 3) if n else None,
        "mean_shared_prefix_nonzero": round(sum(nonzero) / len(nonzero), 3)
        if nonzero else None,
        "per_tactic_ops_len": ops_len,
        "per_tactic_max_shared_prefix": {
            t: (max(v) if v else 0) for t, v in per_tac.items()},
        "per_tactic_mean_shared_prefix": {
            t: round(sum(v) / len(v), 3) if v else 0.0
            for t, v in per_tac.items()},
        "top_shared_tactics": sorted(
            [{"tactic_id": t, "ops": ops_len.get(t, 0),
              "max_shared": max(v) if v else 0,
              "mean_shared": round(sum(v) / len(v), 3) if v else 0.0}
             for t, v in per_tac.items()],
            key=lambda x: (-x["max_shared"], -x["mean_shared"], x["tactic_id"])
        )[:10],
    }


def switching_stats(records_path=None):
    p = records_path or (paths.OUT / "revaluation_records.json")
    if not paths.Path(p).exists():
        return None
    doc = paths.read_json(p)
    recs = doc.get("records")
    if recs is None:
        recs = [r for v in doc.values() if isinstance(v, list) for r in v]
    p5 = [r for r in recs if r.get("mode") == "P5_online"]
    rows = []
    tot = {"n": len(p5), "wins": 0, "switched": 0, "switched_wins": 0,
           "switched_losses": 0, "no_switch_wins": 0, "plan_actions": 0,
           "fallback_actions": 0, "matched": 0, "mean_elapsed": 0.0,
           "mean_route_len": 0.0}
    for r in p5:
        o = r.get("outcome") or {}
        sw = int(o.get("switches") or 0)
        win = bool(r.get("win"))
        tot["wins"] += int(win)
        tot["matched"] += int(bool(r.get("matched_tactics")))
        tot["plan_actions"] += int(o.get("plan_actions") or 0)
        tot["fallback_actions"] += int(o.get("fallback_actions") or 0)
        tot["mean_elapsed"] += r.get("elapsed_sec") or 0
        tot["mean_route_len"] += o.get("route_len") or 0
        if sw > 0:
            tot["switched"] += 1
            if win:
                tot["switched_wins"] += 1
            else:
                tot["switched_losses"] += 1
            rows.append({"deck_key": r.get("deck_key"), "seed": r.get("seed"),
                         "switches": sw, "win": win,
                         "status": o.get("status")})
        elif win:
            tot["no_switch_wins"] += 1
    n = max(1, tot["n"])
    tot["mean_elapsed"] = round(tot["mean_elapsed"] / n, 3)
    tot["mean_route_len"] = round(tot["mean_route_len"] / n, 1)
    return {"totals": tot, "switched_records": rows[:200]}


def run_selection_comparison(workers=8, seeds=range(6001, 6021)):
    t0 = time.perf_counter()
    rows = []
    for prof in ("yaosheng", "zhanji"):
        deck = paths.OUT / "decks" / f"{prof}_r21_free.ydk"
        if not deck.exists():
            continue
        opp = str(paths.ROOT / P20.DECKS[
            "user_zhanji" if prof == "yaosheng" else "user_yaosheng"])
        lp = paths.OUT / "libraries" / f"{prof}_r21_library.json"
        if not lp.exists():
            lp = paths.R20_OUT / "tactics_db_final.json"
        for sel in POL.SELECTION_MODES:
            rec = EV.evaluate_seeds(
                "P5_online", str(deck), opp, list(seeds), str(lp),
                params={"selection": sel}, workers=workers,
                deck_key=f"{prof}_sel_{sel}", profile=prof,
                family="selection", cache_dir=str(paths.CACHE / "eval"))
            rec.pop("records", None)
            rows.append({"profile": prof, "selection": sel,
                         "wins": rec["wins"], "seeds": rec["seeds"],
                         "matched": rec["matched"],
                         "statuses": rec["statuses"],
                         "mean_elapsed": rec["mean_elapsed"]})
    out = {"seeds": list(seeds), "rows": rows,
           "elapsed_sec": round(time.perf_counter() - t0, 2)}
    paths.write_json(paths.OUT / "selection_comparison_r21.json", out)
    return out


def main(argv=None):
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--workers", type=int, default=8)
    p.add_argument("--selection-only", action="store_true")
    a = p.parse_args(argv)
    if not a.selection_only:
        out = {"library": shared_prefix_stats(),
               "switching_revaluation": switching_stats()}
        sp = paths.OUT / "acceptance_records.json"
        if sp.exists():
            out["switching_acceptance"] = switching_stats(sp)
        paths.write_json(paths.OUT / "policy_analysis.json", out)
        print(json.dumps(out["library"], ensure_ascii=False, indent=1)[:1500])
    sel = run_selection_comparison(workers=a.workers)
    for r in sel["rows"]:
        print(r["profile"], r["selection"], r["wins"], "/", r["seeds"],
              "matched", r["matched"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
