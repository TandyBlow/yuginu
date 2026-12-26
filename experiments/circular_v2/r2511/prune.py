"""Dominance pruning of compiled route templates (R25.11 P13).

Template t1 dominates t2 when t1 needs no more resources (hand/deck/extra
copies, filler costs) and satisfies every condition t2 satisfies in both the
rich and poor remaining-deck contexts.  Dropping t2 is sound for all monotone
conditions in the condition library.
"""
import argparse
import json
from collections import defaultdict

from experiments.circular_v2.r2511 import constants as K
from experiments.circular_v2.r2511 import paths as P

EXTRA_UNIQUE = (2463794, 49867899, 28143384, 46640168)
EXTRA_CAP = (1, 1, 1, 2)


def compact(t):
    hr = tuple(int(x) for x in t["hand_req"])
    dr = [0] * K.N
    for k, v in (t.get("deck_req") or {}).items():
        if int(k) not in K.COMPONENTS:
            return None
        dr[K.COMPONENTS.index(int(k))] += int(v)
    er = [0] * len(EXTRA_UNIQUE)
    for k, v in (t.get("extra_req") or {}).items():
        if int(k) not in EXTRA_UNIQUE:
            return None
        er[EXTRA_UNIQUE.index(int(k))] += int(v)
    return {
        "tid": t["tid"], "r": hr, "f": int(t.get("filler_req") or 0),
        "d": tuple(dr), "e": tuple(er),
        "mr": int(t.get("mask_rich") or 0), "mp": int(t.get("mask_poor") or 0),
        "depth": int(t.get("depth") or 0),
        "source_hand": t.get("source_hand"),
        "prof_rich": t.get("prof_rich"), "prof_poor": t.get("prof_poor"),
    }


def dominates(a, b):
    if a["f"] > b["f"]:
        return False
    if any(x > y for x, y in zip(a["r"], b["r"])):
        return False
    if any(x > y for x, y in zip(a["d"], b["d"])):
        return False
    if any(x > y for x, y in zip(a["e"], b["e"])):
        return False
    if b["mr"] & ~a["mr"]:
        return False
    if b["mp"] & ~a["mp"]:
        return False
    return True


def pareto_group(items):
    items.sort(key=lambda x: (sum(x["d"]) + sum(x["e"]),
                              -(bin(x["mr"]).count("1") +
                                bin(x["mp"]).count("1")),
                              x["r"], x["d"], x["e"], x["mr"], x["mp"]))
    front = []
    for it in items:
        if any(dominates(f, it) for f in front):
            continue
        front = [f for f in front if not dominates(it, f)]
        front.append(it)
    return front


def run(args):
    P.utf8_stdio()
    P.ensure()
    src = P.read_json(args.profiles)
    items = [compact(t) for t in src["templates"]]
    items = [x for x in items if x is not None and (x["mr"] or x["mp"])]
    if args.extra_cap:
        cap = tuple(int(x) for x in args.extra_cap.split(","))
        items = [x for x in items if not any(a > b for a, b in
                                             zip(x["e"], cap))]
    groups = defaultdict(list)
    for x in items:
        groups[(x["r"], x["f"])].append(x)
    kept = []
    stats = {}
    for key, arr in groups.items():
        seen = {}
        for x in arr:
            k = (x["d"], x["e"], x["mr"], x["mp"])
            if k not in seen or x["depth"] < seen[k]["depth"]:
                seen[k] = x
        uniq = list(seen.values())
        front = pareto_group(uniq)
        kept.extend(front)
        stats[str(key)] = {"raw": len(arr), "unique": len(uniq),
                           "kept": len(front)}
    final = kept
    if args.cross:
        kept.sort(key=lambda x: (sum(x["r"]), x["f"], sum(x["d"]) +
                                 sum(x["e"]), -bin(x["mr"]).count("1")))
        final = []
        for it in kept:
            if any(dominates(f, it) for f in final[-4000:]):
                continue
            final.append(it)
    out = {"meta": {"source": args.profiles, "mode": src["meta"]["mode"],
                    "conditions": src["meta"]["conditions"],
                    "spec": src["meta"]["spec"],
                    "n_raw": len(src["templates"]), "n_kept": len(final),
                    "n_groups": len(groups)},
           "group_stats": stats, "templates": final}
    meta = P.write_json_compact(args.out, out)
    print(json.dumps({"out": meta, "kept": len(final),
                      "raw": len(src["templates"])}, ensure_ascii=False))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--profiles", default="route_profiles_strict.json")
    ap.add_argument("--out", default="route_pruned_strict.json")
    ap.add_argument("--extra-cap", default="1,1,1,2")
    ap.add_argument("--cross", type=int, default=0)
    args = ap.parse_args(argv)
    run(args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
