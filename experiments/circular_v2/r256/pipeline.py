"""End-to-end deck build: pool -> tactics -> search -> explain -> verify."""
import time
from collections import Counter

from . import constraints as K, deckspace as DS, eval_sem as ES
from . import evaluate as EV, explain as EX, output as O, paths as P
from . import pools as PO, search as SR, tactics_db as TDB, theme as TH
from . import validate as VA


def _filter_pool_tactics(pool, tactics):
    mains = set(DS.main_cids(pool))
    extras = set(DS.extra_cids(pool))
    out = []
    for t in tactics:
        if not t.get("engine_verified", True):
            continue
        ok = True
        for z, poolset in (("H", mains), ("D", mains), ("E", extras)):
            for s in t.get(z) or ():
                c = s.get("source_cid") if s.get("source_cid") is not None \
                    else s.get("cid")
                if c is not None and int(c) not in poolset:
                    ok = False
                    break
            if not ok:
                break
        if ok:
            out.append(t)
    return out


def deck_from_rec(rec):
    return {"main_counts": dict(rec["main"]), "extra_counts": dict(rec["extra"])}


def build(pool_ref, mode="free", target=None, granted=None, theme=None,
          around_card=None, copy_limit=3, use_banlist=False, main_size=40,
          extra_limit=15, seed=256, max_evals=140, verify=False, n_hands=200,
          name=None, counterfactual=True):
    t0 = time.time()
    pool = PO.load_pool(pool_ref) if isinstance(pool_ref, str) else pool_ref
    pool_name = pool.get("name") or "custom"
    sem = ES.build_sem(DS.main_cids(pool) + DS.extra_cids(pool),
                       cache_name=pool_name)
    db = TDB.ensure(pool, target=target, granted=granted)
    tactics = _filter_pool_tactics(pool, db.get("tactics") or [])
    rules = K.default_rules(copy_limit=copy_limit, main_size=main_size,
                            extra_max=extra_limit)
    if use_banlist:
        rules = K.with_banlist(rules, section="2026.1")
    if around_card is not None and int(around_card) in DS.main_cids(pool):
        rules["required_main"] = {int(around_card): 1}
    groups, theme_codes = {}, set()
    if mode == "target":
        ids = {t["id"] for t in tactics
               if target is not None and
               int((t.get("goal") or {}).get("target") or 0) == int(target)
               and (granted is None or int((t.get("goal") or {}).get(
                   "granted_by") or 0) == int(granted))}
        groups["target"] = ids
        axes = ["target", "handtrap", "startup"]
        primary = "target"
    elif mode == "theme":
        theme_codes = TH.theme_codes(theme)
        groups["theme"] = TH.theme_tactic_ids(tactics, pool, theme_codes)
        axes = ["theme", "startup", "handtrap"]
        primary = "theme"
    elif mode == "card":
        cid = int(around_card)
        ids = set()
        from experiments.circular_v2.r253 import tactic as T
        for t in tactics:
            if any(T.slot_matches(s, cid) for z in ("H", "D", "E")
                   for s in t.get(z) or ()):
                ids.add(t["id"])
        groups["card"] = ids
        axes = ["card", "startup", "handtrap"]
        primary = "card"
    else:
        axes = ["free", "handtrap"]
        primary = "free"
    s = SR.Search(pool, tactics, sem, rules, groups=groups, deep=True,
                  max_evals=max_evals)
    if mode == "free":
        seed_tactics = [t for t in tactics if SR.ES.is_startup(t)]
        best = s.run_axes(axes, seed_modes=("tactic",), seed=seed,
                          seed_tactics=seed_tactics, max_iters=10)
        main_rec = best.get("free") or (s.evaluated[0] if s.evaluated
                                        else None)
    else:
        best = s.run_axes(axes, seed_modes=("tactic",), seed=seed,
                          max_iters=10)
        main_rec = best.get(primary) or (s.evaluated[0] if s.evaluated
                                         else None)
    if main_rec is None:
        return {"ok": False, "error": "no_legal_deck_found",
                "mode": mode, "pool": pool_name}
    main_c, extra_c = main_rec["main"], main_rec["extra"]
    ok = K.validate_deck([c for c, n in main_c.items() for _ in range(n)],
                         [c for c, n in extra_c.items() for _ in range(n)],
                         rules)
    if not ok["ok"]:
        return {"ok": False, "error": "illegal_deck", "detail": ok}
    ex = EX.explain_deck(main_c, extra_c, tactics, sem, main_rec["result"],
                         pool, rules, groups=groups, theme_codes=theme_codes,
                         counterfactual=counterfactual)
    out_name = name or ("%s_%s" % (pool_name, mode))
    rec = {
        "ok": True, "schema": "r256_run_v1", "name": out_name,
        "args": {"pool": pool_name, "mode": mode, "target": target,
                 "granted_by": granted, "theme": theme,
                 "around_card": around_card, "copy_limit": copy_limit,
                 "use_banlist": use_banlist, "main_size": main_size,
                 "extra_limit": extra_limit, "seed": seed,
                 "max_evals": max_evals, "verify": verify},
        "pool_name": pool_name, "rules": {k: v for k, v in rules.items()
                                          if k != "banlist"},
        "n_banlist_entries": len(rules.get("banlist") or {}),
        "tactics_available": len(tactics),
        "groups": {g: len(v) for g, v in groups.items()},
        "theme_codes": sorted(theme_codes),
        "main_counts": {str(k): int(v) for k, v in sorted(main_c.items())},
        "extra_counts": {str(k): int(v) for k, v in sorted(extra_c.items())},
        "metrics": main_rec["result"],
        "pareto": [{"main": r["main"], "extra": r["extra"],
                    "vec": r["vec"]} for r in s.pareto(primary)[:10]],
        "n_evaluated": s.n_evals, "n_lookups": s.n_lookups,
        "n_invalid_candidates": s.n_invalid, "n_capped_by_budget": s.n_capped,
        "cache_hit_rate": (round((s.n_lookups - s.n_evals) /
                                 s.n_lookups, 4) if s.n_lookups else 0.0),
        "explanation": ex,
        "unexplained_main_cids": [r["cid"] for r in ex["main"]
                                  if not r["roles"]],
        "unexplained_extra_cids": [r["cid"] for r in ex["extra"]
                                   if not r["roles"]],
        "elapsed_s": round(time.time() - t0, 2),
    }
    if verify:
        rec["verification"] = VA.validate_deck(
            out_name, [c for c, n in sorted(main_c.items())
                       for _ in range(n)],
            [c for c, n in sorted(extra_c.items()) for _ in range(n)],
            tactics, sem, pool, groups=groups, n_hands=n_hands,
            seed=seed + 9000)
    rec["outputs"] = O.write_outputs(rec, out_name)
    return rec
