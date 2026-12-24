"""Four virtual starters x eight environments: incomparability experiment."""
import json
import time

from . import paths
from . import role_v2 as R
from . import starter_env as SE
from . import starter_metrics as SM


def _comparable(v):
    return isinstance(v, (bool, int, float))


def _cmp_vec(a, b):
    da, db = a["dimensions"], b["dimensions"]
    ge = le = gt = lt = 0
    for k in SM.DIMS:
        va, vb = da.get(k), db.get(k)
        if not (_comparable(va) and _comparable(vb)):
            continue
        va2, vb2 = int(va), int(vb)
        ge += va2 >= vb2
        le += va2 <= vb2
        gt += va2 > vb2
        lt += va2 < vb2
    if gt and not lt:
        return "a_dominates_b"
    if lt and not gt:
        return "b_dominates_a"
    if not gt and not lt:
        return "equal"
    return "incomparable"


def _pair_table(rows):
    out = {}
    keys = list(rows)
    for i, a in enumerate(keys):
        for b in keys[i + 1:]:
            out["%s_vs_%s" % (a, b)] = _cmp_vec(rows[a], rows[b])
    return out


def run():
    t0 = time.perf_counter()
    SE.register_all()
    try:
        matrix = {}
        pairs = {}
        changes = {}
        for env in SE.DECKS:
            rows = {}
            for key in "ABCD":
                cid = SE.SVIDS[key]
                deck = SE.deck_for(env, key)
                a = R.analyze_card(cid, deck, depth=3, budget=150)
                rows[key] = SM.vector(cid, deck, env, analysis=a)
                rows[key]["cid"] = cid
                rows[key]["deck"] = deck["name"]
            matrix[env] = rows
            pairs[env] = _pair_table(rows)
        for key in "ABCD":
            diffs = {}
            for env in SE.DECKS:
                dims = matrix[env][key]["dimensions"]
                for k, v in dims.items():
                    if not _comparable(v):
                        continue
                    diffs.setdefault(k, {})[env] = v
            changes[key] = {k: v for k, v in diffs.items()
                            if len(set(v.values())) > 1}
        out = {
            "schema": "r231_starter_quality_v1",
            "dimensions": list(SM.DIMS),
            "matrix": matrix,
            "pairwise_env": pairs,
            "dimensions_changing_with_env": changes,
            "no_weighted_sum": True,
            "elapsed_s": round(time.perf_counter() - t0, 3),
            "note": "维度向量不做归一化或加权求和；缺失项保留为 null。",
        }
    finally:
        SE.cleanup()
    paths.write_json(paths.OUT / "starter_quality_r231.json", out)
    return out


if __name__ == "__main__":
    d = run()
    print(json.dumps({"envs": len(d["matrix"]),
                      "elapsed_s": d["elapsed_s"]}, ensure_ascii=False))
