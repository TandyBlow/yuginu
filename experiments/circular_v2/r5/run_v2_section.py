"""Optional Lua vs V2 differential replay on representative real-deck routes."""
from ..diff_test import differential
from ..r4.search import run_search
from . import defaults, specs
from .criteria import best_terminal
from .io_utils import save_json


def section_v2(root, corpus, names, results_dir):
    cfg = defaults.make_cfg(node_budget=40, time_budget=7.0)
    decks = specs.load_all(root)
    out = {}
    for deck_name, code in (("原神.ydk", 36521307), ("耀圣.ydk", 13597785)):
        spec = specs.single_card_spec(decks[deck_name], code, seed=7)
        res = run_search(spec, cfg, root=root, corpus=corpus)["result"]
        best = best_terminal(res["terminals"])
        row = {"deck": deck_name, "code": code, "prefix_len":
               len(best["prefix"]) if best else 0}
        if best is None:
            row["status"] = "no_route"
            out[deck_name] = row
            continue
        try:
            diff = differential(spec, best["prefix"], root=root)
            row.update({
                "status": "compared", "equal": diff["equal"],
                "steps_compared": diff["steps_compared"],
                "first_diff": diff["first_diff"],
                "lua_fallbacks": diff["lua"]["fallbacks"],
                "v2_fallbacks": diff["v2"]["fallbacks"],
            })
        except Exception as exc:
            row.update({"status": "unsupported",
                        "error": f"{type(exc).__name__}: {exc}"})
        out[deck_name] = row
    save_json(results_dir / "v2_diff.json", out)
    return out
