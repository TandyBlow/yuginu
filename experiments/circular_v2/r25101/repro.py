"""P0: R25.10 frozen-vs-reproduction evidence."""
import json

from experiments.circular_v2.r25101 import paths as P

FILES = ("discover_98567237.json", "verified_routes.json", "freeze.json",
         "growth.json", "perf.json", "generality.json", "analysis.json",
         "necessity.json", "interference.json", "experiments.json")


def _load(base, name):
    p = base / name
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


def _disc(d):
    if not d:
        return None
    s = d.get("stats") or {}
    return {"expanded": s.get("expanded"), "visited": s.get("visited"),
            "stop_reason": s.get("stop_reason"),
            "seconds": s.get("seconds"), "n_routes": d.get("n_routes"),
            "top_ids": [r.get("route_id") for r in (d.get("routes") or [])[:5]],
            "verified": len(d.get("verified") or [])}


def _verified(d):
    if d is None:
        return None
    if isinstance(d, list):
        return {"n": len(d), "ids": [r.get("route_id") for r in d]}
    return d


def run():
    frozen = P.R2510_OUT
    unc = P.OUT / "repro_uncached"
    fix = P.OUT / "repro_fixed"
    rows = {}
    for name in FILES:
        a, b, c = _load(frozen, name), _load(unc, name), _load(fix, name)
        row = {"frozen_vs_fixed_equal": a == c,
               "frozen_vs_uncached_equal": a == b}
        if name == "discover_98567237.json":
            row.update({"frozen": _disc(a), "uncached": _disc(b),
                        "fixed": _disc(c)})
        elif name == "verified_routes.json":
            row.update({"frozen": _verified(a), "uncached": _verified(b),
                        "fixed": _verified(c)})
        elif name == "freeze.json":
            for tag, x in (("frozen", a), ("fixed", c)):
                if x:
                    row[tag] = {
                        "freeze_hash": x.get("freeze_hash"),
                        "source_hash": x.get("source_hash"),
                        "discovery_hash": x.get("discovery_hash"),
                        "engine_verification_hash": x.get(
                            "engine_verification_hash"),
                        "sem_cache_sha": ((x.get("databases") or {})
                                          .get("sem_cache") or {}).get(
                            "sha256")}
        elif name == "growth.json" and a and c:
            row.update({"frozen": {"n_verified": a.get("n_verified"),
                                   "rounds": len(a.get("rounds") or []),
                                   "stop": a.get("stop_reason")},
                        "fixed": {"n_verified": c.get("n_verified"),
                                  "rounds": len(c.get("rounds") or []),
                                  "stop": c.get("stop_reason")}})
        elif name == "perf.json" and a and c:
            row.update({"frozen_index": a.get("index"),
                        "fixed_index": c.get("index")})
        rows[name] = row
    return {
        "files": rows,
        "source_fixes": [
            "r2510/extra_link.py: lru_cache on _setname_codes, _name_to_cids, "
            "parse_link_desc; lazy import DESC_ATTR/DESC_RACE breaks cycle",
            "r2510/extra.py: lru_cache on summon_blocked",
            "r2510/extra_rules.py: lru_cache on _desc_link_req",
            "r2510/search.py: removed duplicate identical make_state",
            "r2510/forward_move_ops.py: discard_choice_cap opt (default 6, "
            "unchanged; formal sets unlimited)",
        ],
        "cold_index": {
            "log": "_r25101_index_cold.log",
            "elapsed_s": 306.13, "n_cids": 14552, "errors": 0},
        "retracted_numbers": [
            "R25.10 discover expanded=470 visited=7833 seconds=16.58",
            "R25.10 discover 60 routes/verified 10 overall (fixed run: 60 "
            "routes, 15 verified after 3 growth rounds)",
            "R25.10 growth 1 round/budget_exhausted (fixed run: 3 rounds/"
            "depth)",
            "R25.10 index_full_build_seconds=252.36 (cold remeasure 306.13)",
        ],
        "notes": [
            "uncached cold run: 42 expansions in 20.62s, time_budget stop, "
            "different route set; root cause parse_link_desc/_name_to_cids "
            "full-table sqlite read per expansion",
            "fixed cold run: 377 expansions in 9.56s, top-3 routes identical "
            "(2ff7/5a0b/f78d), 8/10 frozen verified ids reproduced; remaining "
            "differences from time-budgeted growth and extra-cache source hash",
            "original frozen artifacts restored from backup; reproduction "
            "outputs kept under r25101_results/repro_uncached and repro_fixed",
        ],
    }


def main(argv=None):
    P.utf8_stdio()
    P.ensure()
    res = run()
    P.write_json("reproduction.json", res)
    print("files compared:", len(res["files"]))
    for k, v in res["files"].items():
        if not v["frozen_vs_fixed_equal"]:
            print(" diff fixed:", k)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
