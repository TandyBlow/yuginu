"""Frozen independent acceptance: paired random openings and CIs."""
import argparse
import hashlib
import json
import multiprocessing as mp
import time
from collections import Counter

from ..r16 import decks
from ..r16.turns import prefix_to_turn
from ..r17.backend import shared_corpus_instance
from ..r18.search_runner import run_search
from . import coverage as CV
from . import paths

SEED_START = 5001
N_SAMPLES = 100


def _sha_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        h.update(fh.read())
    return h.hexdigest()


def freeze_manifest():
    files = []
    for name in ("zhanji_r19_free.ydk", "yaosheng_r19_free.ydk",
                 "zhanji_r19_cap2.ydk", "yaosheng_r19_cap2.ydk",
                 "zhanji_r19_singleton.ydk", "yaosheng_r19_singleton.ydk"):
        p = paths.OUT / "decks" / name
        if p.exists():
            files.append({"path": paths.rel(p), "sha256": _sha_file(p)})
    for name in ("tactics_db_refined.json", "deck_optimization.json"):
        p = paths.OUT / name
        if p.exists():
            files.append({"path": paths.rel(p), "sha256": _sha_file(p)})
    man = {
        "seed_start": SEED_START, "n_samples": N_SAMPLES,
        "seed_end": SEED_START + N_SAMPLES - 1,
        "budget": 400, "time_limit": 5.0,
        "sensitivity_budget": 80, "sensitivity_time_limit": 2.0,
        "opponent_policy": "decline_first_turn",
        "information_mode": "public_info",
        "criterion": "win_confirmed iff H1 FOUND_LETHAL + independent replay WIN_SELF",
        "files": files,
        "note": "optimizer never consumed acceptance seeds; samples fixed before run"}
    paths.write_json(paths.OUT / "acceptance_frozen_manifest.json", man)
    return man


def _classify(rec):
    replay = rec.get("independent_replay") or {}
    ok = bool(rec.get("found") and replay.get("ok") and
              (replay.get("win") or {}).get("status") == "WIN_SELF")
    if ok:
        return "win_confirmed"
    if rec.get("status") == "PROVEN_NO_LETHAL":
        return "proven_no_win"
    if rec.get("status") == "BUDGET_EXHAUSTED":
        return "budget_exhausted"
    if rec.get("status") == "REPLAY_MISMATCH":
        return "replay_mismatch"
    if rec.get("status") == "PROTOCOL_UNSUPPORTED":
        return "protocol_unsupported"
    if rec.get("status") in ("ERROR", "ENGINE_ERROR"):
        return "engine_error"
    return "other_unknown"


def _eval_task(task):
    t0 = time.perf_counter()
    corpus = shared_corpus_instance()
    self_deck, opp_deck = task["self_deck"], task["opp_deck"]
    spec, meta = decks.build_initial_state(
        self_deck, opp_deck, seed=task["seed"], self_player=1)
    adv = prefix_to_turn(spec, player=1, corpus=corpus)
    rec = run_search(spec, prefix=adv["prefix"], player=1, algo="H1",
                     budget=task["budget"], time_limit=task["time_limit"],
                     information_mode="public_info", verify=True,
                     corpus=corpus)
    cat = _classify(rec)
    rep = rec.get("independent_replay") or {}
    return {
        "variant": task["variant"], "profile": task["profile"],
        "seed": task["seed"], "budget": task["budget"],
        "time_limit": task["time_limit"],
        "self_deck": self_deck, "opp_deck": opp_deck,
        "opening_hand": list(meta["expected_self_opening"]) + [
            meta["expected_next_draw_self"]],
        "category": cat, "status": rec.get("status"),
        "found": bool(rec.get("found")), "replay_ok": bool(rep.get("ok")),
        "route_len": len(rec.get("route") or []),
        "expansions": (rec.get("stats") or {}).get("decision_expansions"),
        "engine_steps": (rec.get("stats") or {}).get("engine_steps"),
        "search_sec": (rec.get("stats") or {}).get("elapsed_sec"),
        "wall_sec": round(time.perf_counter() - t0, 3)}


def _variant_decks():
    out = {}
    pairs = {
        "zhanji": (paths.DECKS["user_zhanji"], paths.DECKS["user_yaosheng"]),
        "yaosheng": (paths.DECKS["user_yaosheng"], paths.DECKS["user_zhanji"]),
    }
    caps = {3: "free", 2: "cap2", 1: "singleton"}
    for prof in ("zhanji", "yaosheng"):
        base_self, opp = pairs[prof]
        out[(prof, "base")] = (str(paths.ROOT / base_self),
                               str(paths.ROOT / opp))
        for cap, label in caps.items():
            p = paths.OUT / "decks" / f"{prof}_r19_{label}.ydk"
            if p.exists():
                out[(prof, label)] = (str(p), str(paths.ROOT / opp))
    return out


def run_acceptance(samples=100, budget=400, time_limit=5.0, workers=14,
                   sensitive=True):
    freeze_manifest()
    variants = _variant_decks()
    seeds = list(range(SEED_START, SEED_START + samples))
    tasks = []
    for (prof, label), (sd, od) in variants.items():
        for seed in seeds:
            tasks.append({"variant": label, "profile": prof, "seed": seed,
                          "self_deck": sd, "opp_deck": od,
                          "budget": budget, "time_limit": time_limit})
    t0 = time.perf_counter()
    if workers <= 1:
        recs = [_eval_task(t) for t in tasks]
    else:
        ctx = mp.get_context("spawn")
        with ctx.Pool(processes=workers) as pool:
            recs = list(pool.imap_unordered(_eval_task, tasks, chunksize=1))
    recs.sort(key=lambda r: (r["profile"], r["variant"], r["seed"]))
    # paired summaries
    summary = {}
    for prof in ("zhanji", "yaosheng"):
        labels = [l for (p, l) in variants if p == prof]
        by = {}
        for label in labels:
            rs = [r for r in recs if r["profile"] == prof and
                  r["variant"] == label]
            n = len(rs)
            wins = sum(1 for r in rs if r["category"] == "win_confirmed")
            cats = Counter(r["category"] for r in rs)
            by[label] = {
                "n": n, "wins": wins,
                "win_rate": round(wins / n, 4) if n else 0.0,
                "ci95": paths.wilson(wins, n),
                "categories": dict(cats),
                "mean_expansions": round(
                    sum((r["expansions"] or 0) for r in rs) / n, 1)
                if n else 0,
                "mean_search_sec": round(
                    sum((r["search_sec"] or 0) for r in rs) / n, 3)
                if n else 0}
        paired = {}
        if "base" in labels:
            b = {r["seed"]: r["category"] == "win_confirmed"
                 for r in recs if r["profile"] == prof and
                 r["variant"] == "base"}
            for label in labels:
                if label == "base":
                    continue
                o = {r["seed"]: r["category"] == "win_confirmed"
                     for r in recs if r["profile"] == prof and
                     r["variant"] == label}
                ss = sorted(set(b) & set(o))
                paired[f"{label}_minus_base"] = paths.paired_diff_ci(
                    [o[s] for s in ss], [b[s] for s in ss])
        summary[prof] = {"variants": by, "paired": paired}
    out = {
        "samples_per_deck": samples, "budget": budget,
        "time_limit": time_limit, "seed_start": SEED_START,
        "n": len(recs), "summary": summary, "records": recs,
        "elapsed_sec": round(time.perf_counter() - t0, 2)}
    paths.write_json(paths.OUT / "acceptance.json", out)
    if sensitive:
        out["sensitivity"] = run_sensitivity(
            samples=min(30, samples), workers=workers)
    return {k: v for k, v in out.items() if k != "records"}


def run_sensitivity(samples=30, workers=14):
    variants = _variant_decks()
    seeds = list(range(SEED_START, SEED_START + samples))
    tasks = []
    for (prof, label), (sd, od) in variants.items():
        if label not in ("base", "free", "cap2", "singleton"):
            continue
        for seed in seeds:
            tasks.append({"variant": label, "profile": prof, "seed": seed,
                          "self_deck": sd, "opp_deck": od,
                          "budget": 80, "time_limit": 2.0})
    ctx = mp.get_context("spawn")
    with ctx.Pool(processes=workers) as pool:
        recs = list(pool.imap_unordered(_eval_task, tasks, chunksize=1))
    out = {}
    for prof in ("zhanji", "yaosheng"):
        rs = [r for r in recs if r["profile"] == prof]
        labels = sorted(set(r["variant"] for r in rs))
        out[prof] = {label: {
            "n": sum(1 for r in rs if r["variant"] == label),
            "wins": sum(1 for r in rs if r["variant"] == label and
                        r["category"] == "win_confirmed"),
            "categories": dict(Counter(r["category"] for r in rs
                                       if r["variant"] == label))}
            for label in labels}
    paths.write_json(paths.OUT / "acceptance_sensitivity.json", out)
    return out


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--samples", type=int, default=100)
    p.add_argument("--budget", type=int, default=400)
    p.add_argument("--time-limit", type=float, default=5.0)
    p.add_argument("--workers", type=int, default=14)
    p.add_argument("--no-sensitivity", action="store_true")
    a = p.parse_args(argv)
    res = run_acceptance(a.samples, a.budget, a.time_limit, a.workers,
                         not a.no_sensitivity)
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
