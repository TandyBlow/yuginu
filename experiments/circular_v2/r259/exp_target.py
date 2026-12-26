"""Experiment C: fixed-target partner discovery on frozen pools."""
import hashlib
import time

from . import build_core as BC, mixed_pools as MP, paths as P, poolindex as PI
from . import tactic_discover as TD, witch_probe as WP
from .discover_target import discover_target  # noqa


def _h(*parts):
    return hashlib.sha256(":".join(str(p) for p in parts).encode()).hexdigest()


def _heldout_random_card(seed=259):
    doc = MP.load_pool("heldout")
    from experiments.circular_v2.r251 import cards as C
    skip = set(MP.HANDTRAPS) | set(MP.GENERIC_ST)
    cands = [c for c in doc["main_cids"] if c not in skip and C.is_monster(c)]
    cands.sort(key=lambda c: _h(seed, "heldout_target", c))
    return cands[0]


TARGETS = [
    {"name": "witch_strike", "cid": 36458063, "pool": "all"},
    {"name": "zhanji_maru", "cid": 36521307, "pool": "all"},
    {"name": "icebarrier_kagami", "cid": 9396662, "pool": "all"},
    {"name": "rescue_pulse", "cid": 38339996, "pool": "all"},
    {"name": "heldout_random", "cid": None, "pool": "heldout"},
]


def run_one(spec, seed=259, max_starts=16, max_verify=12, time_limit=60.0):
    t0 = time.perf_counter()
    cid = spec["cid"] if spec.get("cid") is not None else _heldout_random_card(seed)
    pool = spec["pool"]
    idx = BC.load_index(pool)
    res = discover_target(idx, cid, max_starts=max_starts,
                             max_verify=max_verify, time_limit=time_limit,
                             seed=seed)
    verified = res.get("verified") or []
    partners = []
    for t in verified:
        plan = t.get("plan") or {}
        used = set(int(c) for c in (plan.get("hand_init") or ()) if c)
        for s in plan.get("steps") or ():
            if s.get("card"):
                used.add(int(s["card"]))
            for key in ("targets", "search", "materials"):
                for x in s.get(key) or ():
                    if x:
                        used.add(int(x))
        for o in plan.get("outcomes") or ():
            for mv in o.get("moves") or ():
                if mv.get("target"):
                    used.add(int(mv["target"]))
        partners.append({
            "id": t.get("id"), "evidence": t.get("evidence"),
            "starter": t.get("starter"),
            "hand": plan.get("hand_init"),
            "steps": [(s.get("op"), s.get("card"), s.get("effect"))
                      for s in plan.get("steps") or ()],
            "used_cards": sorted(used),
            "external": plan.get("external") or [],
            "counterfactual": (t.get("verification") or {}).get(
                "counterfactual"),
        })
    cards_used = sorted({c for p in partners for c in p["used_cards"]} - {cid})
    out = {
        "name": spec["name"], "target": cid, "target_name": P.card_name(cid),
        "pool": pool, "pool_size": idx.summary(),
        "stats": res.get("stats"), "n_enablers": len(res.get("enablers") or []),
        "enablers": (res.get("enablers") or [])[:12],
        "n_verified": len(verified),
        "partner_cards": [{"cid": c, "name": P.card_name(c)}
                          for c in cards_used[:20]],
        "partners": partners[:12],
        "elapsed_s": round(time.perf_counter() - t0, 2),
    }
    if cid == 36458063:
        out["generic_discovery_note"] = (
            "generic own-turn planner has no opponent-negation event model; "
            "verified separately with preloaded scripted probes")
        out["preloaded_probes"] = {
            k: {"engine_verification": v.get("engine_verification"),
                "checks": v.get("checks")}
            for k, v in WP.run_all().items()}
    return out


def run_all(seed=259):
    P.ensure(P.OUT / "experiments")
    rows = []
    for spec in TARGETS:
        r = run_one(spec, seed=seed)
        rows.append(r)
        print("C %-18s target=%s(%s) verified=%d partners=%d %.1fs" % (
            r["name"], r["target"], r["target_name"], r["n_verified"],
            len(r["partner_cards"]), r["elapsed_s"]), flush=True)
    doc = {"experiment": "C_fixed_targets", "seed": seed, "rows": rows}
    P.write_json(P.OUT / "experiments" / "exp_c_target.json", doc)
    return doc
