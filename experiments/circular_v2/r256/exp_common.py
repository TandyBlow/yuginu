"""Shared experiment record helpers."""
from . import paths as P, search as SR


def _save(name, obj):
    P.ensure(P.OUT / "experiments")
    P.write_json(P.OUT / "experiments" / ("%s.json" % name), obj)
    return obj


def _brief(rec):
    if not rec or not rec.get("ok"):
        return rec
    m = rec["metrics"]
    return {"ok": True, "name": rec["name"], "outputs": rec["outputs"],
            "main_counts": rec["main_counts"],
            "extra_counts": rec["extra_counts"],
            "groups": rec["groups"],
            "vec": SR.metric_vec(m),
            "A": {k: v for k, v in m["A"].items()
                  if isinstance(v, (int, float))},
            "C": {"duplicates": m["C"]["duplicates"],
                  "bricks": m["C"]["bricks"],
                  "deck_target_in_hand": m["C"]["deck_target_in_hand"],
                  "normal_summon": m["C"]["normal_summon"]},
            "D": {k: v for k, v in m["D"].items()
                  if isinstance(v, (int, float))},
            "E": m["E"], "F": m["F"],
            "n_evaluated": rec["n_evaluated"],
            "elapsed_s": rec["elapsed_s"],
            "unexplained_main_cids": rec["unexplained_main_cids"],
            "unexplained_extra_cids": rec["unexplained_extra_cids"]}
