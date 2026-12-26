"""CLI: discover tactics in a card pool (optionally around a target card)."""
import argparse
import json
import sqlite3

from . import build_core as BC, paths as P


def resolve_card(ref):
    if ref is None:
        return None
    ref = str(ref).strip()
    if ref.isdigit():
        return int(ref)
    con = sqlite3.connect(f"file:{P.CARD_DB}?mode=ro", uri=True)
    try:
        row = con.execute("select id from texts where name=? limit 1",
                          (ref,)).fetchone()
        if row:
            return int(row[0])
        row = con.execute("select id from texts where name like ? limit 1",
                          ("%" + ref + "%",)).fetchone()
        return int(row[0]) if row else None
    finally:
        con.close()


def discover(pool="mixed_100", target=None, seed=259, max_starts=24,
             max_plans=6, max_verify=24, max_universe=48,
             time_limit=90.0, extra_max_verify=8, write=True):
    cid = resolve_card(target) if target is not None else None
    if target is not None and cid is None:
        return {"ok": False, "error": "target_not_found", "target": target}
    index = BC.load_index(pool)
    disc = BC.discover_pool(index, target=cid, seed=seed,
                            max_starts=max_starts, max_plans=max_plans,
                            max_verify=max_verify,
                            max_universe=max_universe,
                            time_limit=time_limit,
                            extra_max_verify=extra_max_verify)
    doc = {"schema": "r259_discover_v1", "ok": True, "pool": pool,
           "target": cid, "target_ref": target, "seed": int(seed),
           "stats": disc["stats"],
           "n_verified": len(disc["tactics"]),
           "n_failed": len(disc["failed"]),
           "tactics": [{
               "id": t.get("id"), "evidence": t.get("evidence"),
               "starter": t.get("starter"), "starter_name":
                   P.card_name(t.get("starter")) if t.get("starter") else None,
               "hand": (t.get("plan") or {}).get("hand_init"),
               "steps": [(s.get("op"), s.get("card"), s.get("effect"))
                         for s in (t.get("plan") or {}).get("steps") or ()],
               "required_main": t.get("required_main"),
               "required_extra": t.get("required_extra"),
               "external": (t.get("plan") or {}).get("external") or [],
               "extra_target": t.get("extra_target"),
               "engine_ok": bool((t.get("verification") or {}).get("ok") or
                                 (t.get("engine") or {}).get("ok") or
                                 t.get("evidence") == "S4"),
           } for t in disc["tactics"]],
           "failed": [{"id": t.get("id"), "starter": t.get("starter"),
                       "mismatch": ((t.get("verification") or {}).get(
                           "mismatch") or {}).get("reason")}
                      for t in disc["failed"]]}
    if write:
        name = "discover_%s_%s.json" % (pool, cid or "free")
        P.ensure(P.OUT / "discover")
        P.write_json(P.OUT / "discover" / name, doc)
        P.write_json(P.OUT / "discover" / (name[:-5] + "_full.json"),
                     {"tactics": disc["tactics"],
                      "failed": disc["failed"],
                      "stats": disc["stats"]})
    return doc


def main(argv=None):
    ap = argparse.ArgumentParser(description="R25.9 tactic discovery")
    ap.add_argument("--pool", default="mixed_100")
    ap.add_argument("--target", default=None)
    ap.add_argument("--seed", type=int, default=259)
    ap.add_argument("--max-starts", type=int, default=24)
    ap.add_argument("--max-plans", type=int, default=6)
    ap.add_argument("--max-verify", type=int, default=24)
    ap.add_argument("--time-limit", type=float, default=90.0)
    ap.add_argument("--verify", action="store_true")
    args = ap.parse_args(argv)
    P.utf8_stdio()
    doc = discover(pool=args.pool, target=args.target, seed=args.seed,
                   max_starts=args.max_starts, max_plans=args.max_plans,
                   max_verify=args.max_verify,
                   time_limit=args.time_limit)
    brief = {k: v for k, v in doc.items() if k != "tactics"}
    brief["tactics"] = doc.get("tactics", [])[:12]
    print(json.dumps(brief, ensure_ascii=False, indent=1, default=str))
    return 0 if doc.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
