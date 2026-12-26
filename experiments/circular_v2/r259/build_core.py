"""Blank-pool deck builder: discover → core → counts → fill → real-engine check."""
import time
from collections import Counter

from . import composition as CO, deck_verify as DV, handeval as HE
from . import mixed_pools as MP, paths as P, poolindex as PI, recipes as RC
from .build_discover import discover_pool  # noqa
from .build_select import _core_cards, _select_variant  # noqa


def load_index(pool_name):
    path = P.POOLS / ("%s.json" % pool_name)
    if path.exists():
        doc = MP.load_pool(pool_name)
    else:
        doc = P.read_json(pool_name)
    return PI.PoolIndex(pool_name, doc["main_cids"], doc["extra_cids"])


def build_deck(index, tactics, name, variant="primary", main_size=40,
               extra_limit=15, max_copies=3, seed=259, target=None,
               banned=(), fixed_counts=None, verify_lines=True, n_hands=200,
               max_line_verify=6, max_pair_verify=4, write=True,
               out_dir=None):
    t0 = time.perf_counter()
    fixed_counts = dict(fixed_counts or {})
    mc = min(int(max_copies), 3)
    core = _select_variant(index, tactics, variant, mc, extra_limit,
                           main_size, target, seed)
    opt = None
    while core and opt is None:
        opt = RC.optimize_counts(
            index, core, index.main, main_size=main_size, max_copies=mc,
            extra_limit=extra_limit, fixed_counts=fixed_counts,
            banned=banned, seed=seed)
        if opt is None:
            core = core[:-1]
    if not core or opt is None:
        return {"ok": False, "name": name, "variant": variant,
                "reason": "no_legal_recipe",
                "pool": index.name, "target": target,
                "n_tactics_available": len(tactics)}
    chosen = opt["chosen"]
    main_c = Counter({int(k): int(v) for k, v in chosen["main"].items()})
    extra_c = Counter({int(k): int(v) for k, v in chosen["extra"].items()})
    main_arr = sorted(main_c.elements())
    extra_arr = sorted(extra_c.elements())
    deck = {"main": main_arr, "extra": extra_arr, "side": []}
    metrics = HE.exact_metrics(main_c, extra_c, core, index=index)
    t_res, p_res, p_recs = [], [], []
    if verify_lines:
        for t in core[:int(max_line_verify)]:
            r = DV.verify_tactic_in_deck(deck, t, seed=seed)
            r["tactic_id"] = t.get("id")
            r["starter"] = t.get("starter")
            t_res.append(r)
        pairs = CO.find_compositions(core, index=index)["pairs"]
        by_id = {t["id"]: t for t in core}
        for p in pairs:
            if len(p_res) >= int(max_pair_verify):
                break
            ta, tb = by_id.get(p["a"]), by_id.get(p["b"])
            if ta is None or tb is None:
                continue
            r = DV.verify_pair_in_deck(deck, ta, tb, index=index, seed=seed)
            r["pair"] = [p["a"], p["b"]]
            r["kinds"] = p["kinds"]
            p_res.append(r)
            if r.get("ok"):
                p_recs.append({"pair": [p["a"], p["b"]], "hand": r["hand"],
                               "kind": r["kind"], "kinds": p["kinds"]})
    verified_ids = {r["tactic_id"] for r in t_res if r.get("ok")}
    failed_ids = {r["tactic_id"] for r in t_res if not r.get("ok")}
    hand_cls = DV.classify_hands(main_arr, core, index=index, n_hands=n_hands,
                                 seed=seed, verified_ids=verified_ids,
                                 failed_ids=failed_ids,
                                 joint_records=p_recs)
    core_ids = [t.get("id") for t in core]
    rec = {
        "ok": True, "name": name, "pool": index.name, "variant": variant,
        "seed": int(seed), "target": target, "main_size": main_size,
        "extra_limit": extra_limit, "max_copies": mc,
        "main_counts": {str(k): int(v) for k, v in sorted(main_c.items())},
        "extra_counts": {str(k): int(v) for k, v in sorted(extra_c.items())},
        "deck": deck, "metrics": metrics, "hand_classes": {
            "n_hands": hand_cls["n_hands"], "counts": hand_cls["counts"],
            "probabilities": hand_cls["probabilities"]},
        "core_tactic_ids": core_ids,
        "core_tactics_summary": [{
            "id": t.get("id"), "starter": t.get("starter"),
            "evidence": t.get("evidence"),
            "hand": (t.get("plan") or {}).get("hand_init"),
            "steps": [(s.get("op"), s.get("card"), s.get("effect"))
                      for s in (t.get("plan") or {}).get("steps") or ()],
            "required_main": t.get("required_main"),
            "required_extra": t.get("required_extra"),
            "opponent": bool((t.get("P") or {}).get("opponent_play_required")),
            "external": (t.get("plan") or {}).get("external") or [],
        } for t in core],
        "tactic_verification": [{k: v for k, v in r.items()
                                 if k not in ("trace", "zones", "final")}
                                for r in t_res],
        "pair_verification": [{k: v for k, v in r.items()
                               if k not in ("trace", "zones", "final")}
                              for r in p_res],
        "pareto": [{
            "main": {str(k): int(v) for k, v in r["main"].items()},
            "p_combo": r["metrics"]["p_combo"],
            "p_multi_line": r["metrics"]["p_multi_line"],
            "p_brick": r["metrics"]["p_brick"],
            "p_dup_hopt": r["metrics"]["p_dup_hopt"],
            "p_one_card": r["metrics"]["p_one_card"],
        } for r in opt["pareto"][:12]],
        "counts_optimization": {
            "n_evaluated": opt["n_evals"],
            "variable_cards": opt["variable_cards"],
            "chosen_var": chosen["var"],
            "core_main": opt["core_main"],
            "fillers_top": opt["fillers"][:10],
            "fixed_counts": fixed_counts,
        },
        "unverified_cards": sorted(
            (set(main_c) | set(extra_c)) - _core_cards(core)),
        "elapsed_s": round(time.perf_counter() - t0, 2),
    }
    rec["engine_traces"] = {
        "tactics": [{"id": r.get("tactic_id"), "ok": r.get("ok"),
                     "hand": r.get("hand"), "trace": r.get("trace"),
                     "checks": r.get("checks"),
                     "mismatch": r.get("mismatch")} for r in t_res],
        "pairs": [{"pair": r.get("pair"), "ok": r.get("ok"),
                   "kind": r.get("kind"), "hand": r.get("hand"),
                   "attempts": r.get("attempts")} for r in p_res],
    }
    rec["core_tactics"] = core
    if write:
        from . import builder_report as BR
        paths = BR.write_build(rec, index, out_dir=out_dir)
        rec["outputs"] = paths
    rec.pop("core_tactics", None)
    return rec
