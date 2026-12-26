"""Experiment D: multi-axis joint real-engine verification."""
import time

from experiments.circular_v2.r257 import cases_common as RC

from . import build_core as BC, composition as CO, extra_planner as XP
from . import paths as P, tactic_discover as TD
from .discover_target import discover_target  # noqa

BE = 89631139
RC.CASES = P.ENGINE / "cases"
P.ensure(RC.CASES)


def _relay_probe():
    def checks(res, rec):
        ev = rec.get("events_brief") or []
        def has(kind, code=None):
            return any(e.get("kind") == kind and
                       (code is None or e.get("code") == code) for e in ev)
        return {
            "a_negated": has("chain_negated"),
            "a_card_sent_to_grave": has("move", 32807846),
            "b_activated": has("chain_activate", 36521307),
            "b_summoned": has("spsummoned"),
            "b_sent_cost": has("move", 16360142),
        }
    res, rec = RC.run_spec(
        "r259_relay_interrupted_A_then_B",
        "R25.9 interrupted A then independent B",
        "神之宣告 negates 增援 activation (preloaded); 圆武 in hand still "
        "resolves its effect and puts 减武 in GY / summons itself",
        RC.make_deck([32807846, 36521307, 16360142, 40044918]),
        [32807846, 36521307] + [BE] * 3,
        [{"name": "SELECT_IDLECMD", "player": 0,
          "prefix": "activate:c32807846"},
         {"name": "SELECT_PLACE", "player": 0, "prefix": "place:"},
         {"name": "SELECT_CHAIN", "player": 1, "prefix": "chain:0:c41420027"},
         {"name": "SELECT_CHAIN", "player": 0, "prefix": "no_chain"},
         {"name": "SELECT_CHAIN", "player": 0, "prefix": "no_chain"},
         {"name": "SELECT_CHAIN", "player": 0, "prefix": "no_chain"},
         {"name": "SELECT_IDLECMD", "player": 0, "prefix": "activate:c36521307"},
         {"name": "SELECT_CARD", "player": 0, "prefix": "select:c16360142"}],
        checks, "A negated, B resolves", classification=["relay", "interference"],
        opp_szone=[{"code": 41420027, "position": 8, "sequence": 0}],
        opp_hand=[BE] * 5, opp_deck=[BE] * 40, max_prompts=24)
    return {"engine_verification": rec.get("engine_verification"),
            "checks": rec.get("checks"), "trace_n": len(rec.get("trace") or []),
            "events_brief": rec.get("events_brief"),
            "preloaded": "opp 神之宣告 set on field"}


def _foolish_loop(seed=259):
    idx = BC.load_index("case_foolish_gy")
    res = discover_target(idx, 81439173, max_starts=8, max_verify=12,
                             time_limit=40, seed=seed)
    loops = []
    for t in res.get("verified") or []:
        plan = t.get("plan") or {}
        cards = [s.get("card") for s in plan.get("steps") or ()]
        moved = [mv.get("target") for o in plan.get("outcomes") or ()
                 for mv in o.get("moves") or ()]
        if len(cards) >= 3 and cards[1] in moved:
            loops.append({
                "id": t.get("id"), "evidence": t.get("evidence"),
                "steps": [(s.get("op"), s.get("card"), s.get("effect"))
                          for s in plan.get("steps") or ()],
                "outcomes": [(mv.get("op"), mv.get("target"))
                             for o in plan.get("outcomes") or ()
                             for mv in o.get("moves") or ()],
                "engine_ok": bool((t.get("verification") or {}).get("ok")),
                "pattern": "A(81439173)->B(30328508)->A(searches 30328508 back)"})
    return {"n_verified": len(res.get("verified") or []), "loops": loops}


def _shared_material(seed=259):
    try:
        idx = BC.load_index("case_zhanji")
    except Exception as exc:
        return {"ok": False, "error": str(exc)}
    targets = [c for c in (85692042, 9608555, 15248594, 12450071)
               if c in idx._extraset]
    out = XP.discover_extra(idx, targets=targets, max_verify=8, seed=seed,
                            pool_extra=idx.extra)
    return {"ok": True, "targets": out.get("targets"),
            "n_attempts": out.get("n_attempts"),
            "verified": [{
                "target": r.get("extra_target"),
                "target_name": P.card_name(r.get("extra_target")),
                "materials": r.get("materials"),
                "hand": (r.get("plan") or {}).get("hand_init"),
                "steps": [(s.get("op"), s.get("target"), s.get("materials"))
                          for s in (r.get("plan") or {}).get("steps") or ()],
                "engine_ok": bool((r.get("verification") or {}).get("ok")),
                "checks": (r.get("verification") or {}).get("checks"),
            } for r in (out.get("verified") or [])]}


def run_all(seed=259, pool="mixed_500"):
    t0 = time.perf_counter()
    P.ensure(P.OUT / "experiments")
    idx = BC.load_index(pool)
    disc = BC.discover_pool(idx, target=None, seed=seed, max_starts=32,
                            max_plans=6, max_verify=32, max_universe=48,
                            time_limit=150, extra_max_verify=0)
    tactics = disc["tactics"]
    comp = CO.find_compositions(tactics, index=idx, max_pairs=300)
    vc = CO.verify_compositions(tactics, idx, pairs=comp["pairs"],
                               max_verify=12, seed=seed, counterfactual=True)
    triples = CO.find_triples(tactics, comp["effs"], idx)
    by_kind = {}
    for r in vc["verified"]:
        by_kind.setdefault(r["kind"], []).append(r)
    doc = {
        "experiment": "D_joint_engine", "seed": seed, "pool": pool,
        "pool_discovery": disc["stats"],
        "n_tactics": len(tactics),
        "composed_verified": [{
            "a": r["a"], "b": r["b"], "kind": r["kind"], "order": r["order"],
            "hand": r["hand"], "kinds": r["kinds"], "evidence": r["evidence"],
            "counterfactual": r["counterfactual"],
            "checks_all_true": all((r.get("checks") or {}).values()),
            "checks_n": len(r.get("checks") or {}),
        } for r in vc["verified"]],
        "composed_failed": len(vc["failed"]),
        "composed_skipped": len(vc["skipped"]),
        "verified_by_kind": {k: len(v) for k, v in by_kind.items()},
        "triples_found": triples["triples"][:8],
        "n_triples_checked": triples["n_triples_checked"],
        "foolish_loop": _foolish_loop(seed=seed),
        "shared_material_extra": _shared_material(seed=seed),
        "relay_probe": _relay_probe(),
        "elapsed_s": round(time.perf_counter() - t0, 2),
    }
    P.write_json(P.OUT / "experiments" / "exp_d_joint.json", doc)
    print("D joint verified=%d fail=%d skip=%d triples=%d loop=%d shared=%d "
          "relay=%s %.1fs" % (
              len(doc["composed_verified"]), doc["composed_failed"],
              doc["composed_skipped"], len(doc["triples_found"]),
              len(doc["foolish_loop"]["loops"]),
              len((doc["shared_material_extra"].get("verified") or [])),
              doc["relay_probe"]["engine_verification"], doc["elapsed_s"]),
          flush=True)
    return doc
