"""Pairwise interaction computations for Experiment C."""
from itertools import combinations


def interactions(tbl, names, den):
    out = []
    mid = (2, 2, 2, 2, 2, 1, 1)
    for i, j in combinations(range(7), 2):
        c = {"pp": list(mid), "pm": list(mid), "mp": list(mid),
             "mm": list(mid)}
        c["pp"][i] += 1
        c["pp"][j] += 1
        c["pm"][i] += 1
        c["pm"][j] -= 1
        c["mp"][i] -= 1
        c["mp"][j] += 1
        c["mm"][i] -= 1
        c["mm"][j] -= 1
        vals = {k: tbl.get(tuple(v)) for k, v in c.items()}
        if any(v is None for v in vals.values()):
            out.append({"mode": "local_mid",
                        "pair": [names[i], names[j]],
                        "feasible": False,
                        "missing": [k for k, v in vals.items()
                                    if v is None]})
            continue
        I = (vals["pp"]["num"] - vals["pm"]["num"] -
             vals["mp"]["num"] + vals["mm"]["num"])
        out.append({
            "mode": "local_mid", "pair": [names[i], names[j]],
            "feasible": True, "base": list(mid),
            "Fpp": vals["pp"]["num"], "Fpm": vals["pm"]["num"],
            "Fmp": vals["mp"]["num"], "Fmm": vals["mm"]["num"],
            "slots": {k: vals[k]["slots"] for k in vals},
            "I_num": I, "I_prob": I / den})
    for B in (12, 15):
        for i, j in combinations(range(7), 2):
            def best_for(vi, vj, B=B, i=i, j=j):
                best = None
                for key, row in tbl.items():
                    if key[i] != vi or key[j] != vj or row["slots"] > B:
                        continue
                    if best is None or row["num"] > best:
                        best = row["num"]
                return best
            corners = {"pp": (3, 3), "pm": (3, 1), "mp": (1, 3),
                       "mm": (1, 1)}
            vals = {k: best_for(*v) for k, v in corners.items()}
            if any(v is None for v in vals.values()):
                out.append({"mode": f"budget_{B}",
                            "pair": [names[i], names[j]],
                            "feasible": False, "corners": corners,
                            "vals": vals})
                continue
            I = vals["pp"] - vals["pm"] - vals["mp"] + vals["mm"]
            out.append({
                "mode": f"budget_{B}", "pair": [names[i], names[j]],
                "feasible": True, "corners": corners, "vals": vals,
                "I_num": I, "I_prob": I / den})
    return out
