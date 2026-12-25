"""V0-V5 real-engine verification levels and R23.1 probe re-audit."""
import time

from . import engine_drive as ED
from . import paths
from . import probe_data as PD
from .engine_grade import grade


def run_negative(ctrl, max_steps=6):
    run = ED.run_steps(ctrl, max_steps=max_steps)
    pat = ctrl["must_not_contain"]
    hits = []
    for s in run.get("steps") or ():
        if pat in (s.get("chosen") or "") or any(
                pat in l for l in s.get("labels") or ()):
            hits.append({"step": s.get("i"), "prompt": s.get("prompt"),
                         "chosen": s.get("chosen")})
    return {"label": ctrl["label"], "card": ctrl["card"], "basis": ctrl["basis"],
            "forbidden_label": pat, "passed": not hits, "hits": hits,
            "steps": [{"i": s.get("i"), "prompt": s.get("prompt"),
                       "labels": (s.get("labels") or [])[:10],
                       "chosen": s.get("chosen")}
                      for s in run.get("steps") or ()],
            "error": run.get("error")}


def _old_map():
    old = paths.read_json(paths.R231_OUT / "engine_validation_r231.json")
    if not old:
        return {}
    out = {}
    for p in old.get("probes") or ():
        v = p.get("verification") or {}
        out[p.get("label")] = {"old_verified": v.get("verified"),
                               "old_hits": v.get("hits"),
                               "old_labels": (p.get("labels") or [])[:8]}
    return out


def run():
    t0 = time.perf_counter()
    old = _old_map()
    rows = []
    for probe in PD.PROBES:
        run = ED.run_steps(probe)
        g = grade(probe, run)
        g["r231"] = old.get(probe["label"])
        g["trace"] = [{"i": s.get("i"), "prompt": s.get("prompt"),
                       "player": s.get("player"),
                       "chosen": s.get("chosen"),
                       "label_count": len(s.get("labels") or ()),
                       "events": s.get("events")}
                      for s in run.get("steps") or ()]
        rows.append(g)
    negs = [run_negative(c) for c in PD.NEGATIVE_CONTROLS]
    dist = {}
    for r in rows:
        dist[r["levels"]["level"]] = dist.get(r["levels"]["level"], 0) + 1
    out = {
        "schema": "r24_engine_validation_v2",
        "levels_definition": {
            "V0": "static semantic plan (no engine)",
            "V1": "real engine prompt contains a legal action bound to the "
                  "probed card/entity",
            "V2": "the action was executed (activation + cost / summon)",
            "V3": "the effect/chain resolved (chain_solved / disabled)",
            "V4": "expected resource actually reached the expected zone / "
                  "target disabled",
            "V5": "resource reused by a later executed legal action",
        },
        "probes": rows, "negative_controls": negs,
        "stats": {"probes": len(rows), "level_distribution": dist,
                  "targets_met": sum(1 for r in rows if not r["divergence"]),
                  "negative_controls": len(negs),
                  "negative_controls_passed": sum(1 for n in negs
                                                  if n["passed"]),
                  "r231_verified": sum(
                      1 for r in rows
                      if (r.get("r231") or {}).get("old_verified")),
                  "r231_unverified": sum(
                      1 for r in rows
                      if (r.get("r231") or {}).get("old_verified") is False)},
        "elapsed_s": round(time.perf_counter() - t0, 3),
        "note": "read-only real ocgcore replay; MDPro3 install untouched.",
    }
    paths.write_json(paths.OUT / "engine_validation_r24.json", out)
    return out


if __name__ == "__main__":
    d = run()
    for r in d["probes"]:
        print(r["label"], r["levels"]["level"], "target",
              r["target_level"], "V4", r["zone_checks"]["items"],
              "v5", r["levels"]["v5_hits"], r["divergence"] or "")
    for n in d["negative_controls"]:
        print("NEG", n["label"], n["passed"], n["hits"])
    print(d["stats"], d["elapsed_s"])
