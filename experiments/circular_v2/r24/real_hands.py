"""Real-deck five-card hand experiments: natural samples + specified hands."""
import time

from experiments.circular_v2.r23 import identity as ID
from experiments.circular_v2.r231 import decks as DK

from . import conflicts as CF
from . import counterfactual as CFT
from . import model as MD
from . import paths
from . import predicates as PR
from . import probability as PB
from . import solver as SV
from . import usage as US
from .real_hands_util import _aggregate, _specified_hands

FOCUS = ("zhanji", "yaosheng")
OTHER = ("hero", "icebarrier_built", "fiendsmith", "labrynth",
         "floowandereeze_built", "dogmatika", "vs")
SAMPLES = {"zhanji": 100, "yaosheng": 100}
SEED = 20261225


def _eval_hand(deck, hand, depth=2, budget=60, solver=None, conflicts=True,
               usage=True, cf=None):
    st = MD.build_state(deck, hand)
    sv = solver or SV.Solver(choice_cap=1)
    res = sv.dfs(st, depth=depth, budget=budget)
    recs = [r for r in res.get("records") or ()
            if not r.get("path_stochastic")]
    row = {
        "hand": list(hand), "names": [ID.name(c) for c in hand],
        "effective": any(r["capability"]["effective"] for r in recs),
        "cap_count": max((r["capability"]["cap_count"] for r in recs),
                         default=0),
        "terminal": any(PR.terminal_interaction(r["state"]) for r in recs),
        "max_field": max((sum(1 for x in r["state"].mzone + r["state"].emz
                              if not x.get("token") and x["cid"] > 0)
                          for r in recs), default=0),
        "nodes": res["nodes"], "truncated": res["truncated"]}
    if conflicts:
        row["conflict_types"] = sorted(CF.analyze(st, solver=sv)["by_type"])
    if usage:
        u = US.analyze_usage(res, st, max_records=4)
        ents = list(u["entities"].values())
        row["unused_count"] = sum(1 for e in ents if not e["used"])
        row["usage_brief"] = [
            {"cid": e["cid"], "name": e["name"], "uses": e["uses"]}
            for e in ents]
    if cf is not None:
        row["counterfactual"] = cf
    return row


def run():
    t0 = time.perf_counter()
    out = {"schema": "r24_real_hands_v1", "seed": SEED,
           "natural": {}, "specified": {}, "aggregate": {}}
    sv = SV.Solver(choice_cap=1)
    for name in FOCUS + OTHER:
        deck = DK.load_deck(name)
        n = SAMPLES.get(name, 20)
        hands = PB.sample_hands(deck["main"], n,
                                seed=SEED + sum(ord(ch) for ch in name))
        rows = []
        for h in hands:
            try:
                rows.append(_eval_hand(deck, h, solver=sv))
            except Exception as exc:
                rows.append({"hand": h, "error": repr(exc),
                             "effective": False, "terminal": False,
                             "cap_count": 0, "max_field": 0})
        out["natural"][name] = rows
        out["aggregate"][name] = _aggregate(rows)
        if name in FOCUS:
            roles = PB.static_roles_for_deck(deck)
            srows = {}
            for sname, hand in _specified_hands(deck, roles).items():
                row = _eval_hand(deck, hand, solver=sv)
                if sname in ("deterministic_starter",
                             "multiple_starters",
                             "duplicate_starters", "no_starter_but_combo"):
                    try:
                        cf = CFT.analyze_hand(deck, hand, depth=2, budget=40,
                                              choice_cap=1)
                        row["counterfactual"] = {
                            "minimal_winning": cf["minimal_winning"],
                            "shapley_cap": cf["shapley"]["cap_count"],
                            "negative_deltas": cf["negative_deltas"],
                            "all_32_computed": cf["all_32_computed"]}
                    except Exception as exc:
                        row["counterfactual_error"] = repr(exc)
                srows[sname] = row
            out["specified"][name] = srows
    out["elapsed_s"] = round(time.perf_counter() - t0, 3)
    paths.write_json(paths.OUT / "real_hands_r24.json", out)
    return out


if __name__ == "__main__":
    d = run()
    for k, v in d["aggregate"].items():
        print(k, v["n"], "eff", v["p_effective"], v["ci_effective"],
              "term", v["p_terminal"], "conf", v["p_any_conflict"],
              "cap", v["mean_cap_count"])
    for name, srows in d["specified"].items():
        print("==", name)
        for sname, r in srows.items():
            print("  ", sname, r.get("names"), "eff", r["effective"],
                  "cap", r["cap_count"], "term", r["terminal"],
                  "conf", r.get("conflict_types"))
    print("elapsed", d["elapsed_s"])
