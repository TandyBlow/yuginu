"""Real-ocgcore verification of cached evidence routes, chunked per hand."""
import argparse
import concurrent.futures as CF
import json
import os
import time

from experiments.circular_v2.r25112 import constants as K
from experiments.circular_v2.r25112 import paths as P
from experiments.circular_v2.r25112 import route_lib as RL
from experiments.circular_v2.r25112 import runtime as RT
from experiments.circular_v2.r25112 import handspace as HSP

def vdir(mode, variant, tag="main", filler="A"):
    return P.ensure_cache("verify_%s_%s_%s_%s" % (mode, variant, tag, filler))
def vfile(mode, hvec, variant, tag="main", filler="A"):
    return vdir(mode, variant, tag, filler) / (K.hand_key(hvec) + ".json")
def verify_one(args):
    hvec, mode, variant, tag, filler, caps_filter = args
    path = vfile(mode, hvec, variant, tag, filler)
    hk = K.hand_key(hvec)
    if path.exists():
        try:
            d = json.loads(path.read_text(encoding="utf-8"))
            return {"hk": hk, "skipped": True, "n_ok": d.get("n_ok"),
                    "n_caps": d.get("n_caps")}
        except Exception:
            pass
    src = RL.hand_file(mode, hvec, tag, filler)
    if not src.exists():
        return {"hk": hk, "skipped": True, "missing": True}
    hd = json.loads(src.read_text(encoding="utf-8"))
    ev = (hd.get("evidence") or {}).get(variant) or {}
    pool = RT.get_pool()
    fill = RT.fillers(pool, filler)
    hand = RT.make_hand(hvec, fill)
    deck = RT.build_deck(pool, (3, 3, 3, 3), fill,
                         extra_variant=("base" if variant == "base" else "loose"))
    from experiments.circular_v2.r25102 import engine_hand as EH
    wanted = [c for c in ev if not caps_filter or c in caps_filter]
    routes = {}
    for cap in wanted:
        r = ev[cap]
        rid = r.get("route_id")
        if rid not in routes:
            routes[rid] = {"route": r, "caps": []}
        routes[rid]["caps"].append(cap)
    t0 = time.time()
    recs = {}
    n_ok = 0
    for rid, item in routes.items():
        r = item["route"]
        res = EH.verify_route(deck, hand, r)
        ok = bool(res.get("ok"))
        ch = res.get("chosen") or {}
        rec = {
            "route_id": rid, "ok": ok, "caps": sorted(item["caps"]),
            "depth": r.get("depth"), "route_caps": r.get("caps"),
            "deck_used": r.get("deck_used"), "extra_used": r.get("extra_used"),
            "final_zones": r.get("final_zones"),
            "chosen": {k: ch.get(k) for k in
                       ("option_mode", "executed", "run_ok", "checks_all",
                        "mismatch", "error", "core_errors",
                        "unclosed_steps", "zones_match_model", "zone_diffs",
                        "seconds")},
            "checks": res.get("checks"),
            "attempts": [{"option_mode": a.get("option_mode"),
                          "executed": a.get("executed"),
                          "checks_all": a.get("checks_all"),
                          "zones_match_model": a.get("zones_match_model"),
                          "mismatch": a.get("mismatch"),
                          "error": a.get("error")}
                         for a in (res.get("attempts") or ())],
            "trace": (ch.get("trace") or [])[:120],
            "steps": r.get("steps"),
        }
        recs[rid] = rec
        if ok:
            n_ok += 1
    by_cap = {}
    for rid, rec in recs.items():
        for cap in rec["caps"]:
            prev = by_cap.get(cap)
            if prev is None or (rec["ok"] and not prev.get("ok")) or \
                    (rec["ok"] == prev.get("ok") and
                     (rec.get("depth") or 99) < (prev.get("depth") or 99)):
                prev = by_cap.get(cap) or {}
                r = ev[cap]
                by_cap[cap] = {
                    "ok": rec["ok"], "route_id": rid,
                    "depth": r.get("depth"),
                    "deck_used": r.get("deck_used"),
                    "extra_used": r.get("extra_used"),
                    "zones_match_model":
                        (rec["chosen"] or {}).get("zones_match_model")}
    out = {
        "hvec": list(hvec), "hk": hk, "mode": mode, "variant": variant,
        "n_routes": len(routes), "n_ok": n_ok, "n_caps": len(by_cap),
        "n_cap_ok": sum(1 for v in by_cap.values() if v.get("ok")),
        "seconds": round(time.time() - t0, 2),
        "by_cap": by_cap,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"),
                  default=str)
    os.replace(tmp, path)
    with (path.parent / (hk + ".routes.jsonl")).open("a",
                                                     encoding="utf-8") as f:
        for rec in recs.values():
            f.write(json.dumps(rec, ensure_ascii=False, default=str) + "\n")
    return {"hk": hk, "skipped": False, "n_routes": len(routes),
            "n_ok": n_ok, "n_caps": len(by_cap),
            "n_cap_ok": out["n_cap_ok"], "seconds": out["seconds"]}
def aggregate(tag="main", filler="A"):
    pdoc = P.OUT / "engine_verified_routes.json"
    doc = json.loads(pdoc.read_text(encoding="utf-8")) if pdoc.exists() else {}
    psum = P.OUT / "engine_verification_summary.json"
    summary = {}
    if psum.exists():
        try:
            summary = json.loads(psum.read_text(encoding="utf-8")).get(
                "summary") or {}
        except Exception:
            summary = {}
    for mode in K.MODES:
        for variant in ("base", "loose"):
            key = "%s|%s|%s|%s" % (mode, variant, tag, filler)
            hands = {}
            p = vdir(mode, variant, tag, filler)
            for f in sorted(p.glob("[0-9][0-9][0-9][0-9].json")):
                d = json.loads(f.read_text(encoding="utf-8"))
                hands[d["hk"]] = d.get("by_cap") or {}
            doc[key] = hands
            summary[key] = {
                "hands": len(hands),
                "caps_ok": sum(sum(1 for v in c.values() if v.get("ok"))
                               for c in hands.values()),
                "caps_total": sum(len(c) for c in hands.values()),
                "hands_with_ok": sum(1 for c in hands.values()
                                     if any(v.get("ok") for v in c.values())),
            }
    P.write_json("engine_verified_routes.json", doc)
    P.write_json("engine_verification_summary.json",
                 {"summary": summary, "tag": tag, "filler": filler})
    P.write_json("engine_verification_summary_%s.json" % filler,
                 {"summary": summary, "tag": tag, "filler": filler})
    return summary
def run(args):
    P.utf8_stdio()
    P.ensure_cache()
    modes = [args.mode] if args.mode else list(K.MODES)
    variants = [args.variant] if args.variant else ["base", "loose"]
    caps_filter = tuple(c.strip() for c in args.caps.split(",") if c.strip()) \
        if args.caps else ()
    hs = list(K.all_hand_multisets())
    if args.only:
        want = set(args.only.split(";"))
        hs = [h for h in hs if K.hand_key(h) in want]
    if args.limit:
        hs = hs[:int(args.limit)]
    jobs = [(h, mode, variant, args.tag, args.filler, caps_filter)
            for mode in modes for variant in variants for h in hs]
    t0 = time.time()
    done = []
    if args.workers <= 1:
        for j in jobs:
            done.append(verify_one(j))
            print("V", done[-1], flush=True)
    else:
        with CF.ProcessPoolExecutor(max_workers=args.workers) as ex:
            for i, r in enumerate(ex.map(verify_one, jobs)):
                done.append(r)
                print("V %d/%d %s %s routes=%s ok=%s sec=%s" % (
                    i + 1, len(jobs), r.get("hk"),
                    "skip" if r.get("skipped") else "done",
                    r.get("n_routes"), r.get("n_ok"),
                    r.get("seconds")), flush=True)
    summary = aggregate(args.tag, args.filler)
    print("VERIFY DONE", json.dumps(summary), round(time.time() - t0, 1),
          flush=True)
    return summary
def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", default="", choices=["", "strict", "cost_only"])
    ap.add_argument("--variant", default="", choices=["", "base", "loose"])
    ap.add_argument("--tag", default="main")
    ap.add_argument("--filler", default="A")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--caps", default="")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--only", default="")
    args = ap.parse_args(argv)
    run(args)
    return 0
if __name__ == "__main__":
    raise SystemExit(main())
