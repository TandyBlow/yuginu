"""Run all R25.7 real-engine case modules and store summary."""
from experiments.circular_v2.r257 import cases_d1_d2 as A, cases_d3_d4 as B
from experiments.circular_v2.r257 import cases_d5 as E, cases_d6 as F
from experiments.circular_v2.r257 import cases_d6_extra as FX
from experiments.circular_v2.r257 import cases_d7 as G, paths as P


def run_all():
    res = {"d1_d2": A.run_all(), "d3_d4": B.run_all(), "d5": E.run_all(),
           "d6": F.run_all(), "d6_extra": FX.run_all(), "d7": G.run_all()}
    ok = all(v for grp in res.values() for v in (grp.values()
                                                if isinstance(grp, dict) else [grp]))
    res["all_verified"] = bool(ok)
    P.write_json(P.OUT / "cases" / "summary.json", res)
    return res


if __name__ == "__main__":
    print(run_all())
