"""Rerun cached branch probes with current branch matching/event logic."""
import time

from experiments.circular_v2.r258 import env_branch_one as EBO
from experiments.circular_v2.r258 import env_probe as EP
from experiments.circular_v2.r258 import env_probe_util as U
from experiments.circular_v2.r258 import opp_samples as OS, paths as P, routes as RT


def rerun_env(env):
    t0 = time.perf_counter()
    path = P.OUT / "cache" / ("env_probe_%s.json" % env)
    doc = P.read_json(path)
    samples = OS.natural_samples(env, n=EP.BRANCH_SCAN_N, seed0=50000)
    by_seed = {int(s["seed"]): s for s in samples}
    starters = doc.get("starters_discovered") or []
    stats = {}
    n_branches = 0
    for cid_s, detail in (doc.get("branch_detail") or {}).items():
        cid = int(cid_s)
        hand = [cid] + [U.NORMAL_FILLER] * 4
        new_samples = []
        for rec in detail.get("samples") or ():
            seed = int(rec["seed"])
            s = by_seed.get(seed)
            if s is None or not rec.get("outcome"):
                new_samples.append(rec)
                continue
            spec = OS.spec_for(s, hand, U.our_deck(
                include_rescue=cid == 38339996), U.our_extra(env))
            route = RT.drive_route(spec, watch_cids=[cid],
                                   record_all_windows=True,
                                   collect_actions=True)
            hits = [w for w in route["windows"]
                    if w.get("watch_hit_labels")]
            fresh = EBO.base_record(s, route, hits)
            if hits:
                fresh.update(EBO.branch_fields(spec, cid, route, hits[0],
                                               starters))
                n_branches += 1
            fresh["rerun"] = True
            new_samples.append(fresh)
        detail["samples"] = new_samples
        stats[cid_s] = U.aggregate_card(detail)
    doc["branch_cards"] = stats
    doc["schema"] = EP.SCHEMA_PROBE
    doc["branch_rerun_elapsed_s"] = round(time.perf_counter() - t0, 2)
    P.write_json(path, doc)
    return doc


def rerun_all(envs=("yaosheng", "zhanji")):
    return {env: rerun_env(env) for env in envs}
