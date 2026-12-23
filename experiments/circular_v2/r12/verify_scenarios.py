"""Directed-state verification scenarios entry point."""
import json

from . import common
from .verify_engine import run_scenario
from .verify_cases_a import s1_shenzhi, s2_force_swap_ice
from .verify_cases_b import s3_darklord_counterexample, s4_own_negator_no_witch
from .verify_cases_c import s5_temple_same_turn, s5b_no_temple_counterfactual


ALL = [s1_shenzhi, s2_force_swap_ice, s3_darklord_counterexample,
       s4_own_negator_no_witch, s5_temple_same_turn,
       s5b_no_temple_counterfactual]


def run_all(ids=None):
    out = []
    for fn in ALL:
        if ids and fn.__name__ not in ids:
            continue
        out.append(run_scenario(fn))
    return out


def main(argv=None):
    import sys
    ids = sys.argv[1:] or None
    recs = run_all(ids)
    path = common.OUT / "engine_verification.json"
    common.write_json(path, recs)
    print("wrote", path)
    for r in recs:
        print(r["id"], r["stage"], "checks=",
              sum(1 for v in r["checks"].values() if v), "/",
              len(r["checks"]), "gain=", r["expected_gain"])
        if not all(r["checks"].values()):
            print("  FAILED", [k for k, v in r["checks"].items() if not v])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
