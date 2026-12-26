"""P12: real handtrap interference comparison (original vs improved routes)."""
import json

from experiments.circular_v2.r25101 import formal_record as FR
from experiments.circular_v2.r25101 import paths as P
from experiments.circular_v2.r25101 import route_match as RM
from experiments.circular_v2.r25101 import route_model as RO
from experiments.circular_v2.r25101 import verify as VF
from experiments.circular_v2.r2510 import interference as IF
from experiments.circular_v2.r2510 import interference_tools as IT

REQUESTED = ("ash", "veiler", "imperm", "ghost_ogre", "dd_crow",
             "ghost_belle", "droll", "nibiru")


def lurrie_route(pool, frozen_route, drop_extra=True):
    rep = RM.replay(pool, frozen_route,
                    mapping={96576187: 97651498},
                    drop_extra=drop_extra, max_states=8)
    if not rep["ok"]:
        return None
    rec = FR.record_route(pool, rep["states"][0], frozen_route["target"],
                          experiment="interference_lurrie")
    v = VF.verify_route(pool, rec)
    rec["engine_verify"] = {"ok": v["engine_verify"].get("ok")}
    rec["status"] = v["status"]
    return rec


def summarize_probe(pr):
    rows = []
    for r in pr.get("probes") or ():
        rows.append({
            "trap": r.get("trap"), "name": r.get("name"),
            "cid": r.get("cid"),
            "injected": r.get("injected"), "window": r.get("window"),
            "window_label": r.get("window_label"),
            "ok": r.get("ok"), "executed": r.get("executed"),
            "mismatch": str(r.get("mismatch"))[:200],
            "final_field": r.get("final_field"),
        })
    return {"summary": pr.get("summary"), "rows": rows}


def run(pool, frozen_route, keys=REQUESTED):
    orig = dict(frozen_route)
    lur = lurrie_route(pool, frozen_route, drop_extra=True)
    out = {
        "original": {"route_id": orig.get("route_id"),
                     "resource_vector": RO.route_resources(orig),
                     "probe": summarize_probe(
                         IF.probe_route(pool, orig, keys=keys))},
        "lurrie_improved": None,
        "comparison": [],
    }
    if lur is not None:
        out["lurrie_improved"] = {
            "route_id": lur.get("route_id"),
            "status": lur.get("status"),
            "resource_vector": RO.route_resources(lur),
            "probe": summarize_probe(IF.probe_route(pool, lur, keys=keys)),
        }
        om = {r["trap"]: r for r in out["original"]["probe"]["rows"]}
        lm = {r["trap"]: r for r in
              out["lurrie_improved"]["probe"]["rows"]}
        for k in keys:
            a, b = om.get(k), lm.get(k)
            if not a or not b:
                continue
            out["comparison"].append({
                "trap": k, "name": a.get("name"),
                "orig_injected": a["injected"], "orig_window": a["window"],
                "orig_ok": a["ok"], "lur_injected": b["injected"],
                "lur_window": b["window"], "lur_ok": b["ok"],
                "orig_final_field": a["final_field"],
                "lur_final_field": b["final_field"],
            })
    return out


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--route", required=True)
    ap.add_argument("--route-id", default="r2510-2ff7ebb1cbe0")
    args = ap.parse_args(argv)
    P.utf8_stdio()
    P.ensure()
    from experiments.circular_v2.r2510 import pool as PL
    pool = PL.load_pool("all")
    routes = json.load(open(args.route, encoding="utf-8"))
    r = next((x for x in routes if x.get("route_id") == args.route_id),
             routes[0])
    res = run(pool, r)
    P.write_json("interference_compare.json", res)
    for k, v in (("original", res["original"]),
                 ("lurrie", res.get("lurrie_improved"))):
        if v:
            print(k, v["route_id"], v["probe"]["summary"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
