"""P0 audit of R25.2 two-card routes on the real base deck."""
from collections import Counter
from math import comb

from . import common as CM
from . import deck as D
from . import paths as P
from . import sweep as SW
from .audit_engine import FILL, PAIRS, engine_checks, r252_runs


def _weights(h, counts):
    w = 1
    for i, hi in enumerate(h):
        if hi:
            w *= comb(counts[i], hi)
    return w


def _pair_total(counts, a, b):
    n = sum(counts.values())
    ca, cb = counts[a], counts[b]
    return (comb(n, 5) - comb(n - ca, 5) - comb(n - cb, 5) +
            comb(n - ca - cb, 5))


def enumerate_pairs(db, bd=None, limit_examples=8):
    bd = bd or D.load_base_deck()
    cnt = Counter(int(c) for c in bd["main"])
    classes = sorted(cnt)
    counts = [cnt[c] for c in classes]
    idx = {c: i for i, c in enumerate(classes)}
    sw = SW.Sweep(db["tactics"], classes, extra_c={D.TARGET: 1})
    res = {p["name"]: {
        "pair": list(p["pair"]), "deck_req": {str(k): v for k, v in
                                              p["deck_req"].items()},
        "total": 0, "orig_ok": 0, "fail_alt": 0, "fail_uncovered": 0,
        "missing_reasons": Counter(), "alt_tactics": Counter(),
        "dup_total": 0, "dup_orig_ok": 0, "dup_fail_alt": 0,
        "dup_fail_uncovered": 0, "examples": []} for p in PAIRS}
    denom = sum(_weights(h, counts) for h, _ in sw.hands)
    for h, hm in sw.hands:
        w = _weights(h, counts)
        if not w:
            continue
        rem = [counts[i] - h[i] for i in range(len(classes))]
        for p in PAIRS:
            a, b = p["pair"]
            if h[idx[a]] < 1 or h[idx[b]] < 1:
                continue
            r = res[p["name"]]
            r["total"] += w
            rel = set(p["pair"]) | set(p["deck_req"])
            is_dup = any(h[idx[c]] >= 2 for c in rel)
            if is_dup:
                r["dup_total"] += w
            orig = all(rem[idx[c]] >= n for c, n in p["deck_req"].items())
            if orig:
                r["orig_ok"] += w
                if is_dup:
                    r["dup_orig_ok"] += w
                continue
            missing = ",".join(
                f"{c}:{n - rem[idx[c]]}" for c, n in
                sorted(p["deck_req"].items()) if rem[idx[c]] < n)
            r["missing_reasons"][missing] += w
            hits = []
            m = hm
            while m:
                low = m & -m
                k = low.bit_length() - 1
                if SW._alloc_idx(sw.pre[k]["D"], rem):
                    hits.append(sw.tactics[k]["id"])
                m ^= low
            if hits:
                r["fail_alt"] += w
                if is_dup:
                    r["dup_fail_alt"] += w
                for tid in hits:
                    r["alt_tactics"][tid] += w
            else:
                r["fail_uncovered"] += w
                if is_dup:
                    r["dup_fail_uncovered"] += w
            if len(r["examples"]) < limit_examples:
                r["examples"].append({
                    "hand": {str(classes[i]): h[i]
                             for i in range(len(classes)) if h[i]},
                    "weight": w, "missing": missing,
                    "alt_hits": hits[:4]})
    for p in PAIRS:
        r = res[p["name"]]
        r["formula_total"] = _pair_total(cnt, *p["pair"])
        r["total_ok"] = r["total"] == r["formula_total"]
        r["orig_rate"] = r["orig_ok"] / r["total"] if r["total"] else 0
        r["alt_rate_of_fail"] = (r["fail_alt"] / (r["fail_alt"] +
                                                   r["fail_uncovered"])
                                 if (r["fail_alt"] + r["fail_uncovered"])
                                 else 0)
        r["missing_reasons"] = dict(r["missing_reasons"])
        r["alt_tactics"] = dict(r["alt_tactics"])
    return {"db_version": db.get("version"), "denominator": denom,
            "denominator_ok": denom == comb(40, 5), "pairs": res}


def run(save=True):
    db = CM.load_db()
    bd = D.load_base_deck()
    out = {"schema": "r253_audit_v1", "r252": r252_runs(),
           "enumeration": enumerate_pairs(db, bd),
           "engine": engine_checks(db, bd),
           "known_r252_limits": {
               "duplicate_material": "apply_xyz rejects duplicate cids; "
                                     "2x圆武 route absent from k2",
               "intermediate_extra_deck": "none in R25.2; DB E slots only "
                                          "88021907",
               "locks": "not propagated in R25.2 abstract state; extracted "
                        "here from raw Lua and engine verified",
               "generic_hand_cost": "R25.2 used concrete cards; DB has "
                                    "generic discard H slots",
               "truncation": "k3/k4/k5 exhaustive=False in results_l5"}}
    if save:
        P.write_json("results_audit.json", out)
    return out


def main():
    out = run()
    for name, r in out["enumeration"]["pairs"].items():
        print(name, "total", r["total"], "orig_ok", r["orig_ok"],
              "fail_alt", r["fail_alt"], "uncov", r["fail_uncovered"],
              "rate", round(r["orig_rate"], 4),
              "total_ok", r["total_ok"])
    print("engine controls", [(x["pair"], x["ok"]) for x in
                              out["engine"]["control_pair_plans"]])
    print("engine counterexamples", [(x["pair"], x["alt_tactic"][:8] if
                                      x["alt_tactic"] else None, x["ok"])
                                     for x in out["engine"]["counterexamples"]])
    print("reordered", out["engine"]["reordered"])


if __name__ == "__main__":
    main()
