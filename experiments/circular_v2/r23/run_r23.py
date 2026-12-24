"""R23 CLI entry: model pipeline, outputs, acceptance and reports data."""
import argparse
import json
import time

from . import acceptance as AC
from . import counterfactual as CF
from . import deck_analysis as DA
from . import decks as DK
from . import engine_validation as EV
from . import identity as ID
from . import paths
from . import roles as RL


def _brief(r):
    return {
        "card": r.get("card"), "name": r.get("name"), "deck": r.get("deck"),
        "roles": {k: {"status": v.get("status"),
                      "conditions": v.get("conditions")}
                  for k, v in (r.get("roles") or {}).items()},
        "overall_status": r.get("overall_status"),
        "semantic_status": r.get("semantic_status"),
        "starter": r.get("starter"), "extender": r.get("extender"),
        "contexts_effective": {k: v.get("effective")
                               for k, v in (r.get("contexts") or {}).items()},
        "counterexamples": r.get("counterexamples"),
        "unmodeled": r.get("unmodeled"),
        "unknown_triggers": r.get("unknown_triggers"),
    }


def _model_outputs(cases, depth=5, budget=350, choice_cap=4):
    out = {}
    for c in cases:
        cid = c["cid"] if isinstance(c, dict) else c
        deck = c.get("deck") if isinstance(c, dict) else None
        if str(cid) in out:
            continue
        out[str(cid)] = RL.analyze_card(cid, deck, depth=depth, budget=budget,
                                       choice_cap=choice_cap)
    return out


def save_acceptance(depth=5, budget=350, choice_cap=4):
    paths.ensure(paths.OUT)
    acc_dir = paths.ensure(paths.OUT / "acceptance")
    user_flat = [c for case in AC.USER_CASES for c in case["cards"]]
    mo_u = _model_outputs(user_flat, depth=depth, budget=budget,
                          choice_cap=choice_cap)
    rows_u = AC.run_acceptance(depth=depth, budget=budget,
                               choice_cap=choice_cap, model_outputs=mo_u)
    mo_h = _model_outputs(AC.HELDOUT_CASES, depth=4, budget=260,
                          choice_cap=choice_cap)
    rows_h = AC.run_heldout(depth=4, budget=260, choice_cap=choice_cap,
                            model_outputs=mo_h)
    expected = {"user_cases": AC.USER_CASES,
                "heldout_cases": AC.HELDOUT_CASES}
    paths.write_json(acc_dir / "user_cases.json",
                     {"user_cases": AC.USER_CASES})
    paths.write_json(acc_dir / "heldout_cases.json",
                     {"heldout_cases": AC.HELDOUT_CASES})
    paths.write_json(acc_dir / "expected_frozen.json", expected)
    paths.write_json(acc_dir / "model_output.json",
                     {"user": {k: _brief(v) for k, v in mo_u.items()},
                      "heldout": {k: _brief(v) for k, v in mo_h.items()}})
    rep = {"user": {"summary": AC.summary(rows_u), "rows": rows_u},
           "heldout": {"summary": AC.summary(rows_h), "rows": rows_h},
           "isolation": "expected 文件由独立数据定义；analyzer 不读取 acceptance 模块。"}
    paths.write_json(acc_dir / "acceptance_report.json", rep)
    return rep


def save_counterfactual(depth=4, budget=260, choice_cap=4):
    boundaries = CF.run_boundaries(depth=depth, budget=budget,
                                   choice_cap=choice_cap)
    matrix = CF.run_identity_matrix(depth=max(3, depth - 1),
                                    budget=max(180, budget - 80),
                                    choice_cap=choice_cap)
    data = {"boundaries": boundaries, "identity_matrix": matrix,
            "overlay_policy": "内存 overlay；不修改 cards.cdb / MDPro3；"
                              "虚拟卡号 990000001+ 独立编号。"}
    paths.write_json(paths.OUT / "counterfactual.json", data)
    return data


def run_decks(names=None, depth=4, budget=260, choice_cap=4):
    names = names or list(paths.DECK_PATHS)
    results = {}
    for name in names:
        results[name] = DA.analyze_deck(name, depth=depth, budget=budget,
                                        choice_cap=choice_cap, save=True)
    return results


def main(argv=None):
    ap = argparse.ArgumentParser(prog="run_r23")
    sub = ap.add_subparsers(dest="cmd")
    p_all = sub.add_parser("all")
    p_all.add_argument("--depth", type=int, default=4)
    p_all.add_argument("--budget", type=int, default=260)
    p_all.add_argument("--choice-cap", type=int, default=4)
    p_acc = sub.add_parser("acceptance")
    p_acc.add_argument("--depth", type=int, default=5)
    p_acc.add_argument("--budget", type=int, default=350)
    p_cf = sub.add_parser("counterfactual")
    p_deck = sub.add_parser("decks")
    p_deck.add_argument("--names", nargs="*", default=None)
    p_deck.add_argument("--depth", type=int, default=4)
    p_deck.add_argument("--budget", type=int, default=260)
    sub.add_parser("engine")
    p_vis = sub.add_parser("visualize")
    p_vis.add_argument("--decks", nargs="*", default=["zhanji", "yaosheng",
                                                      "hero"])
    args = ap.parse_args(argv)
    t0 = time.time()
    if args.cmd == "acceptance":
        rep = save_acceptance(depth=args.depth, budget=args.budget)
        print(json.dumps({"user": rep["user"]["summary"],
                          "heldout": rep["heldout"]["summary"]},
                         ensure_ascii=False, indent=1))
    elif args.cmd == "counterfactual":
        d = save_counterfactual()
        print(json.dumps({"boundaries": len(d["boundaries"]),
                          "matrix": len(d["identity_matrix"])},
                         ensure_ascii=False))
    elif args.cmd == "decks":
        r = run_decks(args.names, depth=args.depth, budget=args.budget)
        for k, v in r.items():
            print(k, v["timing_sec"], len(v["cards"]))
    elif args.cmd == "engine":
        d = EV.save_engine_validation()
        print(json.dumps({"probes": len(d["probes"]),
                          "sequences": len(d["sequences"])}, ensure_ascii=False))
    elif args.cmd == "visualize":
        from . import visualize as VIS
        p = VIS.build_html(decks=args.decks)
        print(str(p))
    else:
        rep = save_acceptance()
        cf = save_counterfactual()
        eng = EV.save_engine_validation()
        decks = run_decks(names=None, depth=getattr(args, "depth", 4),
                          budget=getattr(args, "budget", 260),
                          choice_cap=getattr(args, "choice_cap", 4))
        from . import visualize as VIS
        html = VIS.build_html(decks=["zhanji", "yaosheng", "hero"])
        perf = {"total_sec": round(time.time() - t0, 2),
                "deck_timings": {k: v["timing_sec"] for k, v in decks.items()},
                "cards_analyzed": sum(len(v["cards"]) for v in decks.values()),
                "engine_probes": len(eng["probes"]),
                "acceptance_user_match": rep["user"]["summary"]["matched"],
                "acceptance_user_total": rep["user"]["summary"]["total"],
                "acceptance_heldout_match": rep["heldout"]["summary"]["matched"],
                "acceptance_heldout_total": rep["heldout"]["summary"]["total"]}
        paths.write_json(paths.OUT / "performance_metrics.json", perf)
        print(json.dumps(perf, ensure_ascii=False, indent=1))
        print("html", html)


if __name__ == "__main__":
    main()
