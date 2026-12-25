"""R25.2 backward discovery + R25.3 compilation + engine verification."""
import time

from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r251 import procedures as PR
from experiments.circular_v2.r252 import backward as B
from experiments.circular_v2.r253 import compile as CP
from experiments.circular_v2.r255 import semantics as SM

from . import paths as P, tactics as TA, verify as VF


def xyz_targets(pool):
    out = []
    for c in pool.get("extra_cids") or ():
        try:
            spec = PR.procedure(int(c))
        except Exception:
            spec = {}
        if spec.get("kind") == "xyz":
            out.append(int(c))
    return out


def discovery_deck(pool, target=None, material=None, size=40):
    main = [int(c) for c in pool.get("main_cids") or ()]
    sc = set()
    for x in (target, material):
        if x is not None:
            sc |= set(C.setcodes(int(x)))
    def acts(c):
        try:
            return SM.card_actions(c)
        except Exception:
            return []
    def prio(c):
        if material is not None and int(c) == int(material):
            return (0, 0, int(c))
        if sc and set(C.setcodes(int(c))) & sc:
            return (1, -len(acts(c)), int(c))
        return (2, -len(acts(c)), int(c))
    order = sorted(main, key=prio)
    counts, total = {}, 0
    for c in order:
        if total >= size:
            break
        take = min(2 if c in order[:16] else 1, size - total)
        counts[c] = counts.get(c, 0) + take
        total += take
    for c in order:
        while total < size and counts.get(c, 0) < 3:
            counts[c] = counts.get(c, 0) + 1
            total += 1
    deck_main = []
    for c, n in counts.items():
        deck_main += [c] * n
    deck_main = deck_main[:size]
    if material is not None and int(material) not in deck_main:
        deck_main = [int(material)] + deck_main[:-1]
    extra = [int(c) for c in (pool.get("extra_cids") or ())]
    if target is not None:
        extra = [int(target)] + [c for c in extra if c != int(target)]
    extra = extra[:15]
    return {"main": deck_main, "extra": extra}


def run_goal(deck, goal, ks=(1, 2), budgets=None, caps=None,
             max_order_nodes=6000, max_material_sets=300,
             max_verify=12, time_limit=120):
    t0 = time.time()
    budgets = budgets or {1: 15000, 2: 80000, 3: 60000}
    caps = caps or {1: 12, 2: 50, 3: 30}
    sols, stats = [], {}
    for k in ks:
        if time.time() - t0 > time_limit:
            stats[str(k)] = {"skipped": "time_limit"}
            break
        r = B.solve(deck, goal, max_hand=k, budget=budgets.get(k, 50000),
                    max_solutions=caps.get(k, 30),
                    max_order_nodes=max_order_nodes,
                    max_material_sets=max_material_sets)
        s = r.get("stats") or {}
        stats[str(k)] = {
            "ok": bool(r.get("ok")), "error": r.get("error"),
            "nodes": s.get("nodes"), "solutions": len(r.get("solutions") or ()),
            "material_sets": s.get("material_sets"),
            "material_sets_truncated": s.get("material_sets_truncated"),
            "budget_exhausted": s.get("budget_exhausted"),
            "elapsed_s": s.get("elapsed_s"),
        }
        sols.extend(r.get("solutions") or ())
    tacs, errs = CP.compile_solutions(sols, goal)
    seen, uniq = set(), []
    for t in tacs:
        ck = (repr(t.get("goal")),
              tuple(TA._cid_of(s) for s in t.get("H") or ()),
              tuple(TA._cid_of(s) for s in t.get("D") or ()),
              tuple(TA._cid_of(s) for s in t.get("E") or ()),
              repr(t.get("A", {}).get("original_steps")))
        if ck not in seen:
            seen.add(ck)
            uniq.append(t)
    verified, failed = [], []
    for t in uniq[:max_verify]:
        rec = TA.from_r253(t, goal)
        vr = VF.verify_tactic(rec)
        rec["verification"] = {k: v for k, v in vr.items()
                               if k not in ("deck", "plan")}
        rec["engine_verified"] = bool(vr.get("ok"))
        rec["engine_level"] = vr.get("level")
        if vr.get("ok"):
            verified.append(rec)
        else:
            failed.append({"id": rec["id"], "level": vr.get("level"),
                           "stage": vr.get("stage"),
                           "mismatch": (vr.get("engine") or {}).get("mismatch"),
                           "reasons": vr.get("reasons"),
                           "H": rec["H"], "D": rec["D"], "E": rec["E"]})
    return {
        "goal": goal, "deck": deck, "ks": list(ks), "stats": stats,
        "n_solutions": len(sols), "n_compiled": len(tacs),
        "n_unique": len(uniq), "n_tried": min(len(uniq), max_verify),
        "compile_errors": errs[:10],
        "verified": verified, "failed": failed,
        "elapsed_s": round(time.time() - t0, 2),
    }


def discover_target(pool, target, material, **kw):
    if int(target) not in [int(c) for c in pool.get("extra_cids") or ()]:
        return {"skipped": "target_not_in_pool_extra"}
    if int(material) not in [int(c) for c in pool.get("main_cids") or ()]:
        return {"skipped": "material_not_in_pool_main"}
    deck = discovery_deck(pool, target=target, material=material)
    goal = {"target": int(target), "goal_level": "G3",
            "granted_by": int(material), "material_card": int(material)}
    out = run_goal(deck, goal, ks=kw.pop("ks", (1, 2)),
                   budgets=kw.pop("budgets", None),
                   caps=kw.pop("caps", None),
                   max_verify=kw.pop("max_verify", 15), **kw)
    out["pool"] = pool.get("name")
    return out


def discover_generic(pool, targets=None, **kw):
    t0 = time.time()
    targets = targets if targets is not None else xyz_targets(pool)
    deck = discovery_deck(pool, target=targets[0] if targets else None)
    results, verified = [], []
    for tgt in targets:
        gdeck = dict(deck, extra=[int(tgt)] +
                     [c for c in deck["extra"] if c != int(tgt)])
        goal = {"target": int(tgt), "goal_level": "G1"}
        r = run_goal(gdeck, goal, ks=(2,), budgets={2: kw.get("budget", 4000)},
                     caps={2: kw.get("cap", 3)},
                     max_order_nodes=kw.get("max_order_nodes", 2000),
                     max_material_sets=kw.get("max_material_sets", 120),
                     max_verify=kw.get("max_verify", 2),
                     time_limit=kw.get("per_target_time", 25))
        results.append({"target": int(tgt), "n_solutions": r["n_solutions"],
                        "n_verified": len(r["verified"]),
                        "n_failed": len(r["failed"]),
                        "elapsed_s": r["elapsed_s"]})
        verified.extend(r["verified"])
    return {"pool": pool.get("name"), "targets": targets,
            "per_target": results, "verified": verified,
            "elapsed_s": round(time.time() - t0, 2)}


def save(db, name):
    p = P.OUT / "tactics" / name
    P.ensure(p.parent)
    P.write_json(p, db)
    return db
