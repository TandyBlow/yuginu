"""Full R24 reproducible pipeline runner."""
import json
import sys
import time

from . import (corrections, engine_lab_v2, engine_replay, frozen, interference,
               paths, perf, probability, prune_validate, real_hands, user_hands,
               virtual_experiments)

STEPS = [
    ("engine_validation", engine_lab_v2.run),
    ("prune_validate", prune_validate.validate),
    ("virtual_experiments", virtual_experiments.run),
    ("user_hands", user_hands.run),
    ("probability", probability.run),
    ("interference", interference.run),
    ("real_hands", real_hands.run),
    ("engine_replay", engine_replay.run),
    ("perf", perf.run),
    ("corrections", corrections.run),
    ("frozen", frozen.run),
]


def _stats(name, out):
    if not isinstance(out, dict):
        return {}
    keys = {
        "engine_validation": ("stats",),
        "prune_validate": ("passed", "pairs_dominated"),
        "virtual_experiments": ("stats",),
        "probability": ("elapsed_s",),
        "interference": ("elapsed_s",),
        "real_hands": ("elapsed_s",),
        "engine_replay": ("stats",),
        "perf": ("elapsed_s", "estimate_40card"),
        "corrections": ("elapsed_s",),
        "frozen": ("spec_sha256", "n_scenarios", "n_probes"),
    }.get(name, ())
    return {k: out.get(k) for k in keys if k in out}


def run_all(skip=()):
    t0 = time.perf_counter()
    summary = {"schema": "r24_summary_v1", "steps": {}}
    for name, fn in STEPS:
        if name in skip:
            continue
        t = time.perf_counter()
        try:
            out = fn()
            summary["steps"][name] = {
                "ok": True, "s": round(time.perf_counter() - t, 3),
                "stats": _stats(name, out)}
        except Exception as exc:
            summary["steps"][name] = {
                "ok": False, "s": round(time.perf_counter() - t, 3),
                "error": repr(exc)}
        print(name, summary["steps"][name]["ok"],
              summary["steps"][name]["s"], flush=True)
    summary["elapsed_s"] = round(time.perf_counter() - t0, 2)
    paths.write_json(paths.OUT / "r24_summary.json", summary)
    return summary


if __name__ == "__main__":
    skip = set(sys.argv[1:])
    d = run_all(skip=skip)
    print(json.dumps(d["steps"], ensure_ascii=False, default=str)[:2000])
    print("elapsed", d["elapsed_s"])
