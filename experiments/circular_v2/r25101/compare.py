"""CLI: compare two recorded routes (resources, capabilities, E0-E5)."""
import argparse
import json

from experiments.circular_v2.r25101 import paths as P
from experiments.circular_v2.r25101 import route_model as RO


def _pick(doc, route_id=None):
    if isinstance(doc, list):
        if route_id:
            for r in doc:
                if r.get("route_id") == route_id:
                    return r
            raise KeyError(route_id)
        return doc[0]
    if isinstance(doc, dict) and doc.get("routes") and not doc.get("steps"):
        return _pick(doc["routes"], route_id)
    return doc


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--before", required=True)
    ap.add_argument("--after", required=True)
    ap.add_argument("--before-id", default=None)
    ap.add_argument("--after-id", default=None)
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)
    P.utf8_stdio()
    P.ensure()
    b = _pick(json.load(open(args.before, encoding="utf-8")), args.before_id)
    a = _pick(json.load(open(args.after, encoding="utf-8")), args.after_id)
    res = RO.compare_routes(b, a)
    out = args.out or str(P.OUT / (
        "compare_%s_%s.json" % (b.get("route_id"), a.get("route_id"))))
    P.write_json(out, res)
    print(json.dumps({
        "before": res["before"], "after": res["after"],
        "axes_better": res["axes_better"], "axes_worse": res["axes_worse"],
        "strict_dominates_original": res["dominates"],
        "equivalence": res["equivalence"],
        "caps_gained": res["caps_gained"], "caps_lost": res["caps_lost"],
    }, ensure_ascii=False, indent=2))
    print("wrote", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
