"""Exact full grids over candidate copy vectors and support counts."""
import itertools
import time

from . import common as CM
from . import deck as D
from . import paths as P

FIELDS = ["x0", "x1", "x2", "x3", "x4", "x5", "s_eq", "s_m", "slots",
          "numerator", "denominator", "probability", "pattern_numerator",
          "pattern_probability", "deck_missing_weight", "hand_miss_weight",
          "overlap_weight"]


def build_grid(db, with_addon=False, limit=3, sup_limit=3, save=None):
    classes = CM.CLASS6 if with_addon else CM.CLASS5
    sw = CM.get_sweep(db["tactics"], classes, db["version"])
    n_x = 6 if with_addon else 5
    rows = []
    t0 = time.time()
    for x in itertools.product(range(limit + 1), repeat=n_x):
        for se in range(sup_limit + 1):
            for sm in range(sup_limit + 1):
                r = CM.row_of(x, se, sm, classes, sw)
                row = {f"x{i}": r["x"][i] for i in range(n_x)}
                for k in FIELDS:
                    if not (k.startswith("x") and k[1:].isdigit()):
                        row[k] = r[k]
                rows.append(row)
    meta = {
        "schema": "r253_grid_v1", "with_addon": with_addon,
        "limit": limit, "sup_limit": sup_limit,
        "class_cids": classes, "db_version": db["version"],
        "n_rows": len(rows), "wall_s": round(time.time() - t0, 2),
    }
    if save:
        P.write_csv(save + ".csv", rows, FIELDS)
        P.write_json(save + ".json", {"meta": meta, "rows": rows})
    return {"meta": meta, "rows": rows}


def load_grid(name):
    return P.read_json(name)
