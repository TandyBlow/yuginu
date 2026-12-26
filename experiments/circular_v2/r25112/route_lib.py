"""Chunked, resumable route-library builder over the 106 hand multisets."""
import argparse
import concurrent.futures as CF
import json
import os
import time
from pathlib import Path
from experiments.circular_v2.r25112 import constants as K
from experiments.circular_v2.r25112 import paths as P
from experiments.circular_v2.r25112 import runtime as RT
from experiments.circular_v2.r25112 import templates as TP

EVIDENCE_CAPS = (
    "expand", "effective_terminal_any", "effective_terminal_normal_preserved",
    "effective_terminal_no_extra_hand_cost", "two_lvl6_fiends",
    "caesar_1mat", "caesar_2mat", "caesar_two_negates", "desirae_field",
    "desirae_equip_seq", "desirae_equipped_any", "desirae_negate_any",
    "desirae_negate_two", "rextremende_field", "rextremende_equipped",
    "rextremende_immune", "protect_target", "protect_effect",
    "disruption_any", "disruption_two_independent", "normal_unused",
    "next_turn_resource", "enter_requiem", "extra_summon_used",
    "has_zone_action", "lacrima_revive_or_hand_used", "lacrima_fusion_field",
    "grave_usable_resource", "seq_grave_fusion_used",
    "tract_grave_fusion_used", "rextremende_summon_mill_used")
DEFAULT_CFG = {"max_depth": 14, "max_expansions": 2500,
               "time_limit": 30.0, "max_states": 8000}
def cache_dir(mode, tag="main", filler="A"):
    return P.ensure_cache("hands_%s_%s_%s" % (mode, tag, filler))
def hand_file(mode, hvec, tag="main", filler="A"):
    return cache_dir(mode, tag, filler) / (K.hand_key(hvec) + ".json")
def _extra_ok(req, variant):
    caps = K.extra_caps(variant)
    return all(int(v) <= int(caps.get(int(k), 0))
               for k, v in (req or {}).items())
def solve_one(args):
    hvec, mode, filler_variant, tag, cfg = args
    path = hand_file(mode, hvec, tag, filler_variant)
    if path.exists() and not cfg.get("force"):
        try:
            return {"hvec": list(hvec), "skipped": True,
                    "path": str(path)}
        except Exception:
            pass
    from experiments.circular_v2.r25102 import hand_search as HS
    pool = RT.get_pool()
    fill = RT.fillers(pool, filler_variant)
    hand = RT.make_hand(hvec, fill)
    deck = RT.build_deck(pool, (3, 3, 3, 3), fill,
                         extra_variant="loose")
    opts = RT.opts_for(deck, mode)
    t0 = time.time()
    res = HS.solve_hand(
        pool, deck, hand, opts=opts,
        max_depth=int(cfg["max_depth"]),
        max_expansions=int(cfg["max_expansions"]),
        time_limit=float(cfg["time_limit"]),
        max_states=int(cfg["max_states"]), route_cap=0,
        experiment="r25112:lib", compute_capabilities="none",
        return_states=True)
    states = res.get("_states") or []
    shfn = RT.self_hand_fn(pool)
    groups = {}
    evidence = {"base": {}, "loose": {}}
    invalid = 0
    cap_union = set()
    n_templates = 0
    seen_sig = set()
    def req_key(tpl):
        return (tuple(tpl["hand_req"]), int(tpl["filler_req"]),
                tuple(sorted((int(k), int(v)) for k, v in
                             tpl["deck_req"].items())),
                tuple(sorted((int(k), int(v)) for k, v in
                             tpl["extra_req"].items())))
    for st in states:
        if not st.get("steps"):
            continue
        tpl, err = TP.compile_template(st, hand, pool, opts, mode, shfn)
        if tpl is None:
            invalid += 1
            continue
        n_templates += 1
        seen_sig.add(TP.template_sig(tpl))
        key = req_key(tpl)
        row = groups.get(key)
        if row is None:
            row = {"hand_req": list(tpl["hand_req"]),
                   "filler_req": int(tpl["filler_req"]),
                   "deck_req": tpl["deck_req"],
                   "extra_req": tpl["extra_req"],
                   "caps": set(), "min_depth": tpl["depth"]}
            groups[key] = row
        row["caps"].update(tpl["caps"])
        row["min_depth"] = min(row["min_depth"], tpl["depth"])
        caps = set(tpl["caps"])
        cap_union |= caps
        usable = caps & set(EVIDENCE_CAPS)
        if usable:
            for variant in ("loose", "base"):
                if variant == "base" and not _extra_ok(tpl["extra_req"],
                                                       "base"):
                    continue
                for cap in usable:
                    prev = evidence[variant].get(cap)
                    if prev is None or tpl["depth"] < prev["depth"]:
                        route = TP.route_of(pool, st, hand, deck,
                                            caps=tpl["caps"])
                        route["depth"] = tpl["depth"]
                        route["hvec"] = list(hvec)
                        evidence[variant][cap] = route
    grp_list = [{"hand_req": r["hand_req"],
                 "filler_req": r["filler_req"],
                 "deck_req": r["deck_req"],
                 "extra_req": r["extra_req"],
                 "min_depth": int(r["min_depth"]),
                 "caps": sorted(r["caps"])}
                for r in groups.values()]
    out = {
        "hvec": list(hvec), "mode": mode, "filler": filler_variant,
        "status": res.get("status"), "n_states": len(states),
        "n_templates": len(seen_sig), "n_template_states": n_templates,
        "n_groups": len(grp_list), "invalid_states": invalid,
        "stats": res.get("stats"), "seconds": round(time.time() - t0, 2),
        "cfg": cfg,
        "cap_union": sorted(cap_union),
        "groups": grp_list,
        "evidence": evidence,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"),
                  default=str)
    os.replace(tmp, path)
    return {"hvec": list(hvec), "skipped": False, "status": out["status"],
            "n_states": out["n_states"], "n_templates": out["n_templates"],
            "n_groups": out["n_groups"],
            "seconds": out["seconds"], "path": str(path)}
def hand_list(mode, tag="main", filler="A", limit=0, only=""):
    hs = list(K.all_hand_multisets())
    if only:
        want = set(only.split(";"))
        hs = [h for h in hs if K.hand_key(h) in want]
    if limit:
        hs = hs[:int(limit)]
    return hs
def build(args):
    P.utf8_stdio()
    P.ensure_cache()
    cfg = {"max_depth": args.max_depth,
           "max_expansions": args.expansions,
           "time_limit": args.time_limit,
           "max_states": args.max_states,
           "force": bool(args.force)}
    hs = hand_list(args.mode, args.tag, args.filler, args.limit, args.only)
    jobs = [(h, args.mode, args.filler, args.tag, cfg) for h in hs]
    t0 = time.time()
    done = []
    if args.workers <= 1:
        for j in jobs:
            done.append(solve_one(j))
            print("DONE", j[0], done[-1].get("status"),
                  done[-1].get("n_templates"), flush=True)
    else:
        with CF.ProcessPoolExecutor(max_workers=args.workers) as ex:
            for i, r in enumerate(ex.map(solve_one, jobs)):
                done.append(r)
                print("DONE %d/%d %s %s states=%s tpl=%s sec=%s" % (
                    i + 1, len(jobs), r.get("hvec"), r.get("status"),
                    r.get("n_states"), r.get("n_templates"),
                    r.get("seconds")), flush=True)
    summary = {"mode": args.mode, "tag": args.tag, "filler": args.filler,
               "n_hands": len(jobs), "seconds": round(time.time() - t0, 2),
               "status_counts": {},
               "results": done}
    for r in done:
        s = r.get("status") or "skipped"
        summary["status_counts"][s] = summary["status_counts"].get(s, 0) + 1
    P.write_json("route_lib_%s_%s_%s_summary.json" % (
        args.mode, args.tag, args.filler), summary, out=P.CACHE)
    print("BUILD DONE", json.dumps(summary["status_counts"]),
          summary["seconds"], flush=True)
    return summary
def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", default="strict",
                    choices=list(K.MODES))
    ap.add_argument("--tag", default="main")
    ap.add_argument("--filler", default="A", choices=["A", "B"])
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--expansions", type=int, default=2500)
    ap.add_argument("--time-limit", type=float, default=30.0)
    ap.add_argument("--max-depth", type=int, default=14)
    ap.add_argument("--max-states", type=int, default=8000)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--only", default="")
    ap.add_argument("--force", action="store_true")
    build(ap.parse_args(argv))
    return 0
if __name__ == "__main__":
    raise SystemExit(main())
