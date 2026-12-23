"""Run counterfactual component study on the program deck."""
import csv
import json
import time
from pathlib import Path

from . import counterfactual, library

OUT = Path(__file__).resolve().parent.parent / "r9_results" / "counterfactual"


def run(out_dir=None):
    out_dir = Path(out_dir or OUT)
    out_dir.mkdir(parents=True, exist_ok=True)
    opt = json.loads((Path(__file__).resolve().parent.parent / "r9_results" /
                      "deck_optimization" / "optimization.json")
                     .read_text(encoding="utf-8"))
    deck = {int(k): int(v) for k, v in opt["program_deck_counts"].items()}
    rb, _, _ = library.routes_from_matrix()
    routes = rb["full"]
    cards = [c for c in opt["program_variable_counts"]
             if int(opt["program_variable_counts"][c]) > 0]
    cards = [int(c) for c in cards]
    t0 = time.perf_counter()
    result = counterfactual.study(deck, routes, cards=cards)
    result["deck_counts"] = {str(k): v for k, v in deck.items()}
    result["studied_cards"] = cards
    result["elapsed_sec"] = round(time.perf_counter() - t0, 4)
    path = out_dir / "counterfactual.json"
    path.write_text(json.dumps(result, ensure_ascii=False, indent=1),
                    encoding="utf-8")
    with open(out_dir / "counterfactual.csv", "w", newline="",
              encoding="utf-8") as f:
        w = csv.writer(f)
        cols = ["card", "copies", "natural_draw_prob", "duplicate_draw_prob",
                "generic_route_count", "hand_route_count", "deck_route_count",
                "consumed_as_cost_prob", "fixed_route_failure_but_alternative_prob",
                "dead_with_card_prob", "base_coverage_percent",
                "marginal_1_to_0", "marginal_2_to_1", "marginal_3_to_2"]
        w.writerow(cols)
        for c, rec in sorted(result["cards"].items(), key=lambda x: int(x[0])):
            m = rec.get("marginal_coverage") or {}
            w.writerow([c, rec["copies"], rec["natural_draw_prob"],
                        rec["duplicate_draw_prob"], rec["generic_route_count"],
                        rec["hand_route_count"], rec["deck_route_count"],
                        rec["consumed_as_cost_prob"],
                        rec["fixed_route_failure_but_alternative_prob"],
                        rec["dead_with_card_prob"], rec["base_coverage_percent"],
                        m.get("0->1", ""), m.get("1->2", ""),
                        m.get("2->3", "")])
    return result, path


if __name__ == "__main__":
    res, p = run()
    print(json.dumps({"path": str(p), "cards": res["studied_cards"],
                      "sec": res["elapsed_sec"]}))
