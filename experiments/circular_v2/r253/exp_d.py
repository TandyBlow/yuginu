"""Experiment D: iterative tactic-DB update driven by optimized decks."""
import time
from collections import Counter

from . import common as CM
from . import compile as CP
from . import deck as D
from . import discover as DI
from . import grid as GR
from . import paths as P
from . import prune as PR
from . import tactic as T
from .exp_d_util import (BUDGETS, CAPS, GOAL, KS, best_le, cfg,
                         deck_from_cfg, overlap)


def _legal_on(tactic, deck):
    counts = Counter(int(c) for c in deck["main"])
    extra_c = Counter(int(c) for c in deck["extra"])
    fills = list(deck["fillers"].elements())
    hand = DI._witness_hand(tactic, counts, fills + list(D.FILLER_POOL))
    if hand is None:
        return {"legal": False, "status": "no_witness_hand"}
    r = T.feasible(tactic, counts, hand, extra=extra_c)
    return {"legal": r["status"] in (T.SATISFIED, T.SATISFIED_ASSUMED),
            "status": r["status"], "reasons": r.get("reasons"),
            "hand": hand}


def _merge(existing, items, decks):
    keys = {T.condition_key(t) for t in existing["tactics"]}
    fresh, seen = [], set()
    for t, label in items:
        k = T.condition_key(t)
        if k in keys or k in seen:
            continue
        seen.add(k)
        fresh.append((t, label))
    if not fresh:
        return existing, [], []
    universe = set(existing["universe"]) | set(D.FILLER_POOL)
    for dk in decks.values():
        universe |= set(int(c) for c in dk["main"])
        universe |= set(int(c) for c in dk["extra"])
    combined = existing["tactics"] + [t for t, _ in fresh]
    kept = PR.prune(combined, universe)
    kept_ids = {t["id"] for t in kept}
    added = [(t, label) for t, label in fresh if t["id"] in kept_ids]
    ver, old_ids = [], {id(t) for t in existing["tactics"]}
    for t, label in added:
        vr = DI.verify_tactic(t, decks[label], GOAL,
                              list(decks[label]["fillers"].elements()))
        t["meta"]["engine_verified"] = bool(vr.get("ok"))
        t["meta"]["verify"] = vr
        t["meta"]["verified_on"] = label
        if vr.get("ok"):
            t["sources"]["E"].append("real_engine_verification")
            t["sources"]["A"].append("real_engine_verification")
        ver.append({"id": t["id"], "label": label,
                    "ok": bool(vr.get("ok")), "stage": vr.get("stage"),
                    "mismatch": vr.get("mismatch")})
    kept = [t for t in kept if id(t) in old_ids or
            t.get("meta", {}).get("engine_verified")]
    out = dict(existing)
    out["tactics"] = kept
    out["universe"] = sorted(universe)
    out["n_kept"] = len(kept)
    out["n_engine_verified"] = sum(
        1 for t in kept if t["meta"].get("engine_verified"))
    out["version"] = P.canonical_sha(
        [T.condition_key(t) for t in kept])[:16]
    return out, added, ver


def run(v0, full_db, rounds=3):
    db = dict(v0)
    history = []
    grid_before = GR.build_grid(db, with_addon=False, save=None)
    for rnd in range(1, rounds + 1):
        t0 = time.time()
        rows = grid_before["rows"]
        b12, b16 = best_le(rows, 12), best_le(rows, 16)
        decks, items, per_deck = {}, [], []
        for label, row in (("le12", b12), ("le16", b16)):
            deck = deck_from_cfg(cfg(row))
            decks[label] = deck
            legal = {t["id"]: r for t in db["tactics"]
                     for r in [_legal_on(t, deck)] if not r["legal"]}
            t1 = time.time()
            disc = DI.run_discovery(
                {"main": deck["main"], "extra": deck["extra"]},
                GOAL, ks=KS, budgets=BUDGETS, caps=CAPS)
            compiled, errs = CP.compile_solutions(disc["solutions"], GOAL)
            items.extend((t, label) for t in compiled)
            per_deck.append({
                "label": label, "cfg": cfg(row), "slots": row["slots"],
                "old_illegal": legal, "wall_s": round(time.time() - t1, 2),
                "stats": {k: {kk: vv for kk, vv in v.items()
                              if kk != "hands"}
                          for k, v in disc["stats"].items()},
                "n_solutions": len(disc["solutions"]),
                "n_compiled": len(compiled), "compile_errors": len(errs)})
        new_db, added, ver = _merge(db, items, decks)
        added_ok = [a for a in ver if a["ok"]]
        rec = {
            "round": rnd, "version_before": db["version"],
            "version_after": new_db["version"],
            "n_before": len(db["tactics"]),
            "n_after": len(new_db["tactics"]),
            "n_new_verified": len(added_ok), "verify": ver,
            "per_deck": per_deck, "wall_s": round(time.time() - t0, 2)}
        for B, row in (("12", b12), ("16", b16)):
            rec[f"best_le{B}_before"] = {
                "cfg": cfg(row), "num": row["numerator"],
                "p": row["probability"], "slots": row["slots"]}
        db = new_db
        grid_before = GR.build_grid(db, with_addon=False, save=None)
        for B in (8, 12, 16, 20):
            row2 = best_le(grid_before["rows"], B)
            rec[f"best_le{B}_after"] = {
                "cfg": cfg(row2), "num": row2["numerator"],
                "p": row2["probability"], "slots": row2["slots"]}
        P.write_json(f"tactics_db_round{rnd}.json", db)
        history.append(rec)
        print("round", rnd, "new", len(added), "ok", len(added_ok),
              "tactics", len(new_db["tactics"]),
              "P12", round(rec["best_le12_after"]["p"], 5),
              "P16", round(rec["best_le16_after"]["p"], 5),
              "wall", rec["wall_s"], flush=True)
    final_rows = grid_before["rows"]
    v0_rows = GR.build_grid(v0, with_addon=False, save=None)["rows"]
    full_rows = GR.build_grid(full_db, with_addon=False,
                              save=None)["rows"]

    def p_of(rows, c):
        for r in rows:
            if cfg(r) == c:
                return r["probability"]
        return None
    compare = {}
    for B in (8, 12, 16, 20):
        rf = best_le(final_rows, B)
        c = cfg(rf)
        compare[str(B)] = {
            "final_cfg": c, "final_slots": rf["slots"],
            "p_iter": rf["probability"], "p_v0_fixed": p_of(v0_rows, c),
            "p_full31_independent": p_of(full_rows, c)}
    out = {
        "schema": "r253_exp_d_v1", "rounds": history,
        "final_version": db["version"],
        "final_n_tactics": len(db["tactics"]),
        "overlap_iter_vs_full31": overlap(db, full_db),
        "overlap_v0_vs_iter": overlap(v0, db),
        "compare": compare, "v0_version": v0["version"],
        "full31_version": full_db["version"]}
    P.write_json("tactics_db_iter_final.json", db)
    P.write_json("tactics_db_v0.json", v0)
    P.write_json("results_exp_d.json", out)
    return out


def main():
    v0_path = P.ensure() / "tactics_db_v0.json"
    if not v0_path.exists():
        v0_path = P.ensure() / "_v0_probe.json"
    v0 = P.read_json(v0_path)
    out = run(v0, CM.load_db(), rounds=3)
    print("final", out["final_version"], out["final_n_tactics"],
          "overlap", out["overlap_iter_vs_full31"])
    print("compare", out["compare"])


if __name__ == "__main__":
    main()
