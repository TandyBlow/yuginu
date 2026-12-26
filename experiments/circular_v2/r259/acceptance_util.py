"""Helpers for P9 counterfactual deck validation (split for module size)."""
from collections import Counter

from . import build_core as BC, deck_verify as DV, handeval as HE, paths as P


def _load_deck(name):
    base = P.DECKS / name
    rec = P.read_json(base.with_suffix(".json"))
    tpath = P.DECKS / (name + "_tactics.json")
    tactics = P.read_json(tpath) if tpath.exists() else []
    return rec, tactics


def _metrics(main_c, extra_c, tactics, index):
    m = HE.exact_metrics(Counter({int(k): int(v) for k, v in
                                  main_c.items()}),
                         Counter({int(k): int(v) for k, v in
                                  extra_c.items()}), tactics, index=index)
    return {k: round(m[k], 4) for k in
            ("p_combo", "p_one_card", "p_multi_line", "p_brick",
             "p_utility", "p_dup_hopt", "n_active_tactics")}


def _build_quiet(index, tactics, name, **kw):
    kw.setdefault("verify_lines", False)
    kw.setdefault("n_hands", 0)
    kw.setdefault("write", False)
    try:
        r = BC.build_deck(index, tactics, name, **kw)
    except Exception as exc:
        return {"ok": False, "error": type(exc).__name__ + ":" + str(exc)}
    if not r.get("ok"):
        return {"ok": False, "reason": r.get("reason")}
    return {"ok": True,
            "metrics": {k: round(r["metrics"][k], 4) for k in
                        ("p_combo", "p_one_card", "p_multi_line", "p_brick",
                         "p_dup_hopt")},
            "core": r.get("core_tactic_ids"),
            "main_counts": r.get("main_counts")}


def _natural_check(rec, index, tactics, seed):
    """Independent 200-hand sample classification."""
    arr = rec["deck"]["main"]
    tids = {r["tactic_id"] for r in rec.get("tactic_verification") or ()
            if r.get("ok")}
    fids = {r["tactic_id"] for r in rec.get("tactic_verification") or ()
            if not r.get("ok")}
    jrecs = [{"pair": r["pair"], "hand": sorted(
        r.get("hand") or [])} for r in rec.get("pair_verification") or ()
        if r.get("ok")]
    hc = DV.classify_hands(arr, tactics, index=index, n_hands=200,
                           seed=seed + 100, verified_ids=tids,
                           failed_ids=fids, joint_records=jrecs)
    unknown = hc["counts"].get("static_line_unverified", 0)
    return {"n_hands": hc["n_hands"], "counts": hc["counts"],
            "probabilities": {k: round(v, 4) for k, v in
                              hc["probabilities"].items()},
            "unknown_unverified_hands": unknown,
            "note": "static classification on natural 5-card hands; engine "
                    "replay done on key routes, not all 200 hands"}
