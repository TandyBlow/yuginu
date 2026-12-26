"""Real-engine environment probes: opportunities and branch impacts."""
import time
from collections import Counter

from experiments.circular_v2.r258 import cache as CA
from experiments.circular_v2.r258 import env_branch_one as EBO
from experiments.circular_v2.r258 import env_probe_util as U
from experiments.circular_v2.r258 import opp_samples as OS, paths as P, routes as RT

NORMAL_FILLER = U.NORMAL_FILLER
RESCUE_TARGET = U.RESCUE_TARGET
PROBE_GROUPS = (
    ([14558127, 23434538, 10045474, 97268402], 100),
    ([59438930, 24508238, 27204311, 94145021], 25),
    ([62015408, 52038441, 38339996, 84192580], 25),
    ([87988305, 88240999, 67750322, 73642296], 25),
)
BRANCH_CARDS = (14558127, 23434538, 10045474, 97268402, 59438930,
                24508238, 27204311, 94145021, 62015408, 52038441,
                38339996, 87988305, 88240999, 60018643, 67750322,
                73642296, 90861137, 84192580, 42141493)
BRANCH_SCAN_N = 40
MAX_BRANCHES_PER_CARD = 12
SCHEMA_PROBE = "r258_env_probe_v3"


def _branch_probe(env, cid, samples, starter_codes):
    out = []
    hand = [int(cid)] + [NORMAL_FILLER] * 4
    ran = 0
    for s in samples:
        spec = OS.spec_for(s, hand, U.our_deck(include_rescue=cid == 38339996),
                           U.our_extra(env))
        route = RT.drive_route(spec, watch_cids=[cid], record_all_windows=True,
                               collect_actions=True)
        hits = [w for w in route["windows"] if w.get("watch_hit_labels")]
        rec = EBO.base_record(s, route, hits)
        if not hits or ran >= MAX_BRANCHES_PER_CARD:
            out.append(rec)
            continue
        ran += 1
        rec.update(EBO.branch_fields(spec, cid, route, hits[0],
                                     starter_codes))
        out.append(rec)
    return {"cid": int(cid), "samples": out}


def probe_env(env, n_natural=100, force=False):
    ver = CA.env_version(env)
    path = P.OUT / "cache" / ("env_probe_%s.json" % env)
    if path.exists() and not force:
        old = P.read_json(path)
        if old.get("schema") == SCHEMA_PROBE and \
                old.get("version", {}).get("key") == ver["key"] and \
                old.get("n_natural", 0) >= min(n_natural, 100):
            return old
    t0 = time.perf_counter()
    samples = OS.natural_samples(env, n=n_natural)
    specified = OS.specified_samples(env)
    disc = OS.discover(env)["cards"]
    starters = [int(c) for c, v in disc.items() if v.get("starts")]
    groups_doc = []
    for group, cap in PROBE_GROUPS:
        use_n = min(int(cap), len(samples))
        rs = U.route_group(env, group, samples[:use_n],
                           include_rescue=38339996 in group)
        offered, wins = Counter(), 0
        for r in rs:
            wins += r["windows"]
            for k, v in r["offered"].items():
                offered[k] += v
        groups_doc.append({"watch": group, "n_routes": use_n,
                           "windows_total": wins,
                           "offered_windows": dict(offered),
                           "routes_with_offer": {
                               str(c): sum(1 for r in rs
                                           if r["offered"].get(str(c), 0) > 0)
                               for c in group},
                           "routes": rs[:8],
                           "route_summary": {
                               "mean_windows": wins / use_n if use_n else 0,
                               "truncated": sum(1 for r in rs
                                                if r["truncated"])}})
    branch_doc = {}
    for cid in BRANCH_CARDS:
        use = samples[:min(len(samples), BRANCH_SCAN_N)]
        br = _branch_probe(env, cid, use, starters)
        branch_doc[str(cid)] = {"detail": br, "stats": U.aggregate_card(br)}
    spec_routes = []
    watch = [14558127, 23434538, 10045474, 97268402]
    for s in specified:
        hand = watch + [NORMAL_FILLER]
        spec = OS.spec_for(s, hand, U.our_deck(include_rescue=True),
                           U.our_extra(env))
        route = RT.drive_route(spec, watch_cids=watch, record_all_windows=True,
                               collect_actions=False)
        rec = U.summary_route(route, watch)
        rec["category"], rec["core"] = s["category"], s["core"]
        rec["opponent_hand"], rec["provenance"] = s["hand"], s["provenance"]
        spec_routes.append(rec)
    doc = {
        "schema": SCHEMA_PROBE, "version": ver, "env": env,
        "n_natural": len(samples), "natural_route_summaries": [],
        "specified_routes": spec_routes, "groups": groups_doc,
        "branch_cards": {k: v["stats"] for k, v in branch_doc.items()},
        "branch_detail": {k: v["detail"] for k, v in branch_doc.items()},
        "starters_discovered": starters,
        "elapsed_s": round(time.perf_counter() - t0, 2),
    }
    P.write_json(path, doc)
    return doc
