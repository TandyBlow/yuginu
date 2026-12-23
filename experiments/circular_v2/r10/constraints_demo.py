"""Small exhaustive verification of DeckConstraints inclusion monotonicity."""
import json
import time
from pathlib import Path

from ..r9 import deck_config
from . import deck_constraints as DC, optimizer_r10

OUT = Path(__file__).resolve().parent.parent / "r10_results" / "constraints"
ROUTES = [
    {"hand_min": {1: 1, 2: 1, 3: 1}, "deck_min": {}, "generic": []},
    {"hand_min": {1: 1, 2: 1, 3: 1, 4: 1}, "deck_min": {}, "generic": []},
]


def run(out_dir=None):
    out_dir = Path(out_dir or OUT)
    out_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    res = {"schema": "r10_constraints_monotonicity_v1", "levels": {}}
    prev_set = None
    prev_val = -1
    for m in (1, 2, 3):
        dc = DC.DeckConstraints(main_size=6, max_copies=m,
                                allowed_pool=[1, 2, 3, 4, 5, 6, 7])
        decks = dc.feasible_decks()
        dset = {tuple(sorted(d.items())) for d in decks}
        opt = optimizer_r10.optimize_exhaustive(ROUTES, dc, top_k=1)
        val = opt["best"]["primary"]
        if prev_set is not None:
            assert prev_set <= dset
        assert prev_val <= val
        res["levels"][str(m)] = {
            "deck_count": len(decks), "best_numerator": val,
            "best_percent": opt["best"]["score"]["percent"],
            "best_variable_counts": opt["best"]["variable_counts"],
            "subset_of_previous": True,
        }
        prev_set, prev_val = dset, val
    part = deck_config.partition()
    distinct_pool = sorted(set(part["fixed_counts"]) |
                           set(part["variable_codes"]))
    one = DC.DeckConstraints(main_size=40, max_copies=1,
                             allowed_pool=distinct_pool)
    res["real_pool_1copy"] = {
        "distinct_codes": len(distinct_pool),
        "feasible": one.feasible,
        "reason": "40 distinct required; pool has fewer than 40 codes",
    }
    res["elapsed_sec"] = round(time.perf_counter() - t0, 3)
    path = out_dir / "monotonicity.json"
    path.write_text(json.dumps(res, ensure_ascii=False, indent=1),
                    encoding="utf-8")
    return res, path


if __name__ == "__main__":
    r, p = run()
    print(json.dumps({"path": str(p), "levels": r["levels"],
                      "real_1copy": r["real_pool_1copy"]}))
