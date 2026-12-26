"""P11 freeze manifest, paired natural-start acceptance, route library."""
import json
import math
import random
from collections import Counter

from experiments.circular_v2.r2512 import constants as K
from experiments.circular_v2.r2512 import paths as P
from experiments.circular_v2.r2512 import runtime as RT
from experiments.circular_v2.r2512.acceptance_manifest import (
    N_PAIRS, P0_CACHE, SEED, freeze_manifest)
from experiments.circular_v2.r2512.acceptance_util import (
    _ci_diff, _route_library, _sample_pair)


def _assess(vkey, hkey):
    p = P0_CACHE / vkey / (hkey + ".json")
    if not p.exists():
        return {"missing": True}
    d = json.loads(p.read_text(encoding="utf-8"))
    model = "effective_terminal_any" in (d.get("model_caps") or [])
    routes = d.get("routes") or {}
    plan = any("effective_terminal_any" in (r.get("caps") or [])
               for r in routes.values())
    eng_ok = any(e.get("ok") and "effective_terminal_any" in
                 (e.get("route_caps") or [])
                 for e in (d.get("engine") or {}).values())
    eng_rej = model and not eng_ok and any(
        not e.get("ok") and "effective_terminal_any" in
        (e.get("route_caps") or [])
        for e in (d.get("engine") or {}).values())
    zones_ok = any(e.get("ok") and e.get("zones_match_model") and
                   "effective_terminal_any" in (e.get("route_caps") or [])
                   for e in (d.get("engine") or {}).values())
    status = d.get("status")
    if not model and status == "EXHAUSTED_COMPLETE":
        unknown = "proved_unreachable"
    elif not model and status in ("BUDGET_EXHAUSTED", "DEPTH_BOUNDED"):
        unknown = "search_budget_unknown"
    elif model and eng_ok:
        unknown = "terminal_realized"
    elif model and not eng_ok:
        unknown = "engine_rejected_or_unverified"
    else:
        unknown = "other"
    return {"model": model, "plan": plan, "engine_ok": eng_ok,
            "terminal_realized": zones_ok, "engine_rejected": eng_rej,
            "post_interruption": "untested_in_this_sample",
            "rule_unsupported": False,
            "budget_exhausted": status == "BUDGET_EXHAUSTED",
            "status": status, "unknown": unknown}


def run():
    P.utf8_stdio()
    P.ensure()
    manifest = freeze_manifest()
    P.write_json("freeze_manifest.json", manifest)
    rng = random.Random(SEED)
    pairs = {}
    for name, va, vb in (
            ("1111_vs_1112", (1, 1, 1, 1), (1, 1, 1, 2)),
            ("3110_vs_3311", (3, 1, 1, 0), (3, 3, 1, 1))):
        rows = []
        for row in _sample_pair(va, vb, N_PAIRS, rng):
            ra = _assess(row["va"], row["ha"])
            rb = _assess(row["vb"], row["hb"])
            rows.append({"i": row["i"], "ha": row["ha"], "hb": row["hb"],
                         "a": ra, "b": rb})
        pairs[name] = {
            "n_pairs": len(rows),
            "a_math": _ci_diff([r["a"].get("model", False) for r in rows],
                               [r["b"].get("model", False) for r in rows]),
            "a_engine": _ci_diff([r["a"].get("engine_ok", False)
                                  for r in rows],
                                 [r["b"].get("engine_ok", False)
                                  for r in rows]),
            "status_a": Counter(r["a"].get("unknown") for r in rows),
            "status_b": Counter(r["b"].get("unknown") for r in rows),
            "samples": rows,
        }
    route_lib = _route_library()
    doc = {"manifest": manifest, "pairs": pairs,
           "route_library": "route_library.json",
           "notes": "same shared slot permutation per pair; paid resources and "
                    "normal summon are not restored; search failure is not "
                    "proof of unreachability"}
    P.write_json("acceptance_samples.json", doc)
    return doc


